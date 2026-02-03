import json
import logging
import uuid
import time
from typing import AsyncGenerator, List, Optional, Tuple

from langchain_core.messages import AIMessage

from src.graph.state import ExecutionResult, NL2SQLResult, NL2SQLState, Usage
from src.agents.graph_streaming import GraphStreaming
from src.graph.builder import build_nl2sql_graph_with_memory
from src.utils.log_sanitizer import sanitize_thread_id
from src.utils.data_formatter import format_data_preview

class Nl2SqlAgent(GraphStreaming):
    """
        nl2sql agent
    """

    def __init__(self):
        super().__init__()
        self.graph = build_nl2sql_graph_with_memory()
        self.logger = logging.getLogger(__name__)
        self.model_id = "execution-driven-sql"

    async def run(
        self, 
        user_query: str, 
        thread_id: str, 
        datasource_id: int
    ):
        workflow_input = {
            "messages": [
                {
                    "role": "human",
                    "content": user_query,
                }
            ],
            "query": user_query,  # 使用正确的字段名，与 state 定义一致
        }

        workflow_config = {
            "configurable": {
                "thread_id": thread_id,
                "datasource_id": datasource_id,  # 放在 configurable 中
            },
        }

        state = await self.graph.ainvoke(workflow_input, workflow_config)
        self.logger.debug("run completed, state keys: %s", list(state.keys()) if isinstance(state, dict) else type(state).__name__)
        
        # 安全获取 generated_sql 的最后一个元素
        generated_sql_list = state.get("generated_sql") or []
        last_sql = generated_sql_list[-1] if generated_sql_list else None
        
        # 获取执行结果
        sql_execution_result_list = state.get("sql_execution_result") or []
        last_execution_result = sql_execution_result_list[-1] if sql_execution_result_list else None
        
        return NL2SQLResult(
            success=state.get("success", False),
            sql=last_sql,
            execution_result=last_execution_result,
            error=state.get("error", ""),
        )

    async def stream(
        self,
        user_query: str,
        thread_id: str,
        datasource_id: int,
    ):
        
        workflow_input = {
            "messages": [
                {
                    "role": "human",
                    "content": user_query,
                }
            ],
            "query": user_query,  # 使用正确的字段名
        }

        workflow_config = {
            "configurable": {
                "thread_id": thread_id,
                "datasource_id": datasource_id,
            },
        }
        
        async for event in self._stream_graph_events(
            workflow_input, workflow_config, thread_id
        ):
            yield event

    def _parse_sse_event(self, sse_str: str) -> Optional[Tuple[str, dict]]:
        """解析 SSE 字符串为 (event_type, data)。解析失败返回 None。"""
        lines = sse_str.strip().split("\n")
        event_type: Optional[str] = None
        data_str: Optional[str] = None
        for line in lines:
            if line.startswith("event:"):
                event_type = line[6:].strip()
            elif line.startswith("data:"):
                data_str = line[5:].strip()
        if event_type is None or data_str is None:
            return None
        try:
            data = json.loads(data_str)
            return (event_type, data)
        except (json.JSONDecodeError, TypeError):
            return None

    def _wrap_as_thinking(self, sse_str: str) -> str:
        """将一条 SSE 事件包装为 thinking 事件，便于前端用 <think></think> 展示。"""
        parsed = self._parse_sse_event(sse_str)
        if parsed is None:
            return sse_str
        event_type, data = parsed
        thinking_data = {"inner_event": event_type, **data}
        return self._make_event("thinking", thinking_data)

    async def _stream_graph_events(
        self, workflow_input, workflow_config, thread_id
    ) -> AsyncGenerator[str, None]:
        """
        Stream events from the graph and process them.

        messages 与 custom 来源的事件均包装为 thinking 事件（便于前端用 <think></think> 展示）；
        生成完成后从最终 state 取 sql 与执行结果，作为普通 message_chunk 下发。

        输出事件类型：
        - thinking: messages/custom 的包装事件，data 含 inner_event（原类型）及原 payload
        - message_chunk: 最终 SQL + 剪枝后的执行结果（流结束后从 state 取）
        - usage: token 用量
        - error: 错误信息
        """
        self.logger.debug("[%s] Starting graph event stream", thread_id)
        try:
            step_index = 0
            chunk_id_base = uuid.uuid4().hex
            final_state: Optional[NL2SQLState] = None

            async for event in self.graph.astream(
                workflow_input,
                config=workflow_config,
                stream_mode=["messages", "custom", "values"],
                subgraphs=True,
            ):
                self.logger.info(f"event: {event}")
                _, mode, data = event

                if mode == "messages":
                    msg, metadata = data
                    metadata["step_index"] = step_index
                    metadata["chunk_id_base"] = chunk_id_base
                    async for event in self._process_message_chunk(
                        msg, metadata, thread_id
                    ):
                        yield self._wrap_as_thinking(event)
                    step_index += 1
                elif mode == "custom":
                    metadata = {
                        "chunk_id_base": chunk_id_base,
                        "step_index": step_index,
                        "created": int(time.time()),
                    }

                    msg = AIMessage(content=data["content"], role=data["role"])
                    async for event in self._process_message_chunk(
                        msg, metadata, thread_id
                    ):
                        yield self._wrap_as_thinking(event)
                    step_index += 1
                elif mode == "values":
                    final_state = data

            if final_state:
                sql = final_state.get("generated_sql", [])[-1] if final_state.get("generated_sql") else None
                execution_result = final_state.get("sql_execution_result", [])[-1] if final_state.get("sql_execution_result") else None
                msg_str = self._process_result_message(sql, execution_result)
                msg = AIMessage(content=msg_str, role="assistant")

                metadata = {
                    "chunk_id_base": chunk_id_base,
                    "step_index": step_index,
                    "created": int(time.time()),
                }
                async for event in self._process_message_chunk(msg, metadata, thread_id):
                    yield event
                step_index += 1

                # Usage 不是消息类型，不能走 _process_message_chunk，需单独下发 usage 事件
                usage_payload = final_state.get(
                    "usage",
                    {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
                )
                if isinstance(usage_payload, dict):
                    usage_data = usage_payload
                elif hasattr(usage_payload, "model_dump"):
                    usage_data = usage_payload.model_dump()
                else:
                    usage_data = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
                yield self._make_event(
                    "usage",
                    {
                        "thread_id": thread_id,
                        "chunk_id_base": chunk_id_base,
                        "step_index": step_index,
                        **usage_data,
                    },
                )
            yield "data: [DONE]\n\n"
                
        except Exception as e:
            self.logger.exception(f"[{thread_id}] Error during graph execution")
            yield self._make_event("error", {
                "thread_id": thread_id,
                "error": str(e),
            })

    def _process_result_message(
        self,
        sql: Optional[str],
        execution_result: Optional[ExecutionResult],
        max_rows: int = 10,
        max_cols: int = 15,
        max_cell_len: int = 50,
    ) -> str:
        """
        将 SQL 与执行结果格式化为可展示的消息文本。

        - SQL 放入代码块；执行成功时用 format_data_preview 剪枝后转为 Markdown 表格，
          失败时展示错误信息；无数据时给出提示。
        """
        message_parts: List[str] = []
        if sql:
            message_parts.append(f"```sql\n{sql}\n```")
        if not execution_result:
            return "\n\n".join(message_parts) if message_parts else ""

        if not execution_result.success:
            message_parts.append(f"**执行失败**：{execution_result.error or '未知错误'}")
            return "\n\n".join(message_parts)

        data = execution_result.data
        if not data:
            message_parts.append("**执行成功**，无返回数据。")
            return "\n\n".join(message_parts)

        preview = format_data_preview(
            data,
            max_rows=max_rows,
            max_cols=max_cols,
            max_cell_len=max_cell_len,
        )
        columns = preview.get("columns", [])
        rows = preview.get("rows", [])
        total_rows = preview.get("total_rows", 0)

        if not columns:
            message_parts.append("**执行成功**，无返回列。")
            return "\n\n".join(message_parts)

        # 构建 Markdown 表格
        header = "| " + " | ".join(str(c) for c in columns) + " |"
        separator = "| " + " | ".join("---" for _ in columns) + " |"
        table_lines = [header, separator]
        for row in rows:
            cells = [
                str(row.get(c, "")).replace("|", "｜").replace("\n", " ")
                for c in columns
            ]
            table_lines.append("| " + " | ".join(cells) + " |")
        table_str = "\n".join(table_lines)
        if total_rows > max_rows:
            table_str += f"\n\n*（仅展示前 {max_rows} 行，共 {total_rows} 行）*"
        message_parts.append(table_str)
        return "\n\n".join(message_parts)

    
