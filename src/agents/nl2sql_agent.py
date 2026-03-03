import json
import logging
import uuid
import time
from typing import Any, AsyncGenerator, Dict, List, Optional

from langchain_core.messages import AIMessage

from src.graph.state import ExecutionResult, NL2SQLResult, NL2SQLState, Usage
from src.agents.graph_streaming import GraphStreaming
from src.graph.builder import build_nl2sql_graph_with_memory
from src.utils.data_formatter import format_data_preview
from src.utils.usage_utils import get_usage_from_state
from src.service.chat_session_service import ChatSessionService
from src.service.chat_message_service import ChatMessageService
from src.models.dto.request import ChatSessionCreate, ChatMessageCreate


def _collect_streamed_content(event: str, out: List[str]) -> None:
    """从流式事件中解析并收集 message_chunk 的 content，追加到 out。"""
    if not event.startswith("data: ") or event.strip() == "data: [DONE]":
        return
    try:
        payload = event.strip().removeprefix("data: ")
        if payload == "[DONE]":
            return
        data = json.loads(payload)
        delta = (data.get("choices") or [{}])[0].get("delta") or {}
        content = delta.get("content")
        if isinstance(content, str) and content:
            out.append(content)
    except (json.JSONDecodeError, KeyError, IndexError):
        pass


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
        datasource_id: int,
        domain_knowledge: str,
        *,
        user_id: Optional[int] = None,
        return_state_only: bool = False,
        enable_clarification: bool = True,
    ):
        workflow_input = {
            "messages": [
                {
                    "role": "human",
                    "content": user_query,
                }
            ],
            "query": user_query,
            "domain_knowledge": domain_knowledge,
            "enable_clarification": enable_clarification,
        }

        workflow_config = {
            "configurable": {
                "thread_id": thread_id,
                "datasource_id": datasource_id,
            },
        }

        state = await self.graph.ainvoke(workflow_input, workflow_config)
        self.logger.debug("run completed, state keys: %s", list(state.keys()) if isinstance(state, dict) else type(state).__name__)

        if return_state_only:
            return self._state_to_serializable(state)
            
        return state

    async def stream(
        self,
        user_query: str,
        domain_knowledge: str,
        thread_id: str,
        datasource_id: int,
        *,
        user_id: Optional[int] = None,
        enable_clarification: bool = True,
    ):
        workflow_input = {
            "messages": [
                {
                    "role": "human",
                    "content": user_query,
                }
            ],
            "query": user_query,
            "domain_knowledge": domain_knowledge,
            "enable_clarification": enable_clarification,
        }

        workflow_config = {
            "configurable": {
                "thread_id": thread_id,
                "datasource_id": datasource_id,
            },
        }
        
        async for event in self._stream_graph_events(
            workflow_input, workflow_config, thread_id, user_id=user_id
        ):
            yield event

    async def _stream_graph_events(
        self, workflow_input, workflow_config, thread_id, *, user_id: Optional[int] = None
    ) -> AsyncGenerator[str, None]:

        self.logger.debug("[%s] Starting graph event stream", thread_id)
        user_query = workflow_input.get("query") or (workflow_input.get("messages") or [{}])[0].get("content") or ""
        streamed_content_parts: List[str] = []
        reasoning_steps: List[dict] = []
        try:
            step_index = 0
            chunk_id_base = uuid.uuid4().hex
            final_state: Optional[dict] = None

            async for event in self.graph.astream(
                workflow_input,
                config=workflow_config,
                stream_mode=["messages", "custom", "values"],
                subgraphs=True,
            ):
                _, mode, data = event

                if mode == "messages":
                    msg, metadata = data
                    current_node = metadata.get("langgraph_node")
                    if current_node in ("coordinator", "planner", "answer"):
                        metadata["step_index"] = step_index
                        metadata["chunk_id_base"] = chunk_id_base
                        async for ev in self._process_message_chunk(
                            msg, metadata, thread_id
                        ):
                            _collect_streamed_content(ev, streamed_content_parts)
                            yield ev
                        step_index += 1
                elif mode == "custom":
                    if data.get("type") == "reasoning_step":
                        reasoning_steps.append(data)
                        rs_json = json.dumps(data, ensure_ascii=False, default=str)
                        yield f"event: reasoning_step\ndata: {rs_json}\n\n"
                    else:
                        metadata = {
                            "chunk_id_base": chunk_id_base,
                            "step_index": step_index,
                            "created": int(time.time()),
                        }
                        msg = AIMessage(content=data["content"], role=data["role"])
                        async for ev in self._process_message_chunk(
                            msg, metadata, thread_id
                        ):
                            _collect_streamed_content(ev, streamed_content_parts)
                            yield ev
                        step_index += 1
                elif mode == "values":
                    final_state = data
            if final_state:
                raw_usage = final_state.get(
                    "usage",
                    {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
                )
                # 兼容 state 中 usage 为 dict 或 Usage 模型
                if hasattr(raw_usage, "model_dump"):
                    usage_payload = raw_usage.model_dump()
                elif isinstance(raw_usage, dict):
                    usage_payload = get_usage_from_state({"usage": raw_usage})
                else:
                    usage_payload = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
                meta = {
                    "chunk_id_base": chunk_id_base,
                    "step_index": step_index,
                    "created": int(time.time()),
                }
                self.logger.debug(f"[{thread_id}] Final Usage: {usage_payload}")
                async for ev in self._process_message_chunk(
                    Usage(**usage_payload), meta, thread_id
                ):
                    yield ev
                streamed_content = "".join(streamed_content_parts)
                datasource_id = (workflow_config.get("configurable") or {}).get("datasource_id")
                self._save_stream_conversation(
                    thread_id, user_query, streamed_content, final_state,
                    datasource_id=datasource_id, user_id=user_id,
                    reasoning_steps=reasoning_steps,
                )
            yield "data: [DONE]\n\n"

        except Exception as e:
            self.logger.exception(f"[{thread_id}] Error during graph execution")
            streamed_content = "".join(streamed_content_parts)
            datasource_id = (workflow_config.get("configurable") or {}).get("datasource_id")
            self._save_stream_conversation(
                thread_id, user_query, streamed_content, None, error_message=str(e),
                datasource_id=datasource_id, user_id=user_id
            )
            yield self._make_event("error", {
                "thread_id": thread_id,
                "error": str(e),
            })

    def _state_to_serializable(self, state: Optional[dict]) -> Optional[Dict[str, Any]]:
        """将 final_state 转为可 JSON 序列化的 dict，供 message_metadata 存储。"""
        if not state:
            return None
        out: Dict[str, Any] = {}
        for k, v in state.items():
            try:
                if v is None:
                    out[k] = None
                elif hasattr(v, "model_dump"):
                    out[k] = v.model_dump()
                elif isinstance(v, list):
                    out[k] = [
                        x.model_dump() if hasattr(x, "model_dump") else x
                        for x in v
                    ]
                elif isinstance(v, dict):
                    out[k] = self._state_to_serializable(v) or v
                elif isinstance(v, (str, int, float, bool)):
                    out[k] = v
                else:
                    out[k] = v
            except Exception:
                pass
        return out

    def _save_stream_conversation(
        self,
        thread_id: str,
        user_query: str,
        streamed_content: str,
        final_state: Optional[dict],
        *,
        error_message: Optional[str] = None,
        datasource_id: Optional[int] = None,
        user_id: Optional[int] = None,
        reasoning_steps: Optional[List[dict]] = None,
    ) -> None:
        """
        仅用于流式对话：将用户问题与助手回复保存到 chat_session 和 chat_message。
        streamed_content: 流式输出的完整文本，作为 assistant 的 content。
        final_state: 流结束时的 state，序列化后作为 assistant 的 message_metadata。
        datasource_id: 若传入则新建/绑定会话到该数据源。
        user_id: 若传入则新建会话时绑定该用户。
        """
        try:
            session = ChatSessionService.get_by_id(thread_id)
            if not session:
                title = (user_query[:252] + "...") if len(user_query) > 255 else user_query or "新对话"
                create_payload: Dict[str, Any] = {"id": thread_id, "title": title or "新对话"}
                if user_id is not None:
                    create_payload["user_id"] = user_id
                if datasource_id is not None:
                    create_payload["datasource_id"] = datasource_id
                ChatSessionService.create(ChatSessionCreate(**create_payload))
            ChatMessageService.create(
                ChatMessageCreate(
                    session_id=thread_id,
                    role="user",
                    content=user_query,
                    message_type="text",
                )
            )
            if error_message:
                assistant_content = streamed_content or f"**执行出错**：{error_message}"
                message_type = "error"
                message_metadata: Optional[Dict[str, Any]] = {
                    "error": error_message,
                    "final_state": None,
                }
            else:
                assistant_content = streamed_content or "(无回复内容)"
                message_type = "text"
                message_metadata = {
                    "final_state": self._state_to_serializable(final_state),
                    "reasoning_steps": reasoning_steps or [],
                }
            ChatMessageService.create(
                ChatMessageCreate(
                    session_id=thread_id,
                    role="assistant",
                    content=assistant_content,
                    message_type=message_type,
                    message_metadata=message_metadata,
                )
            )
            self.logger.debug("[%s] Stream conversation saved to chat_session and chat_message", thread_id)
        except Exception as e:
            self.logger.exception("[%s] Failed to save stream conversation: %s", thread_id, e)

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

    
