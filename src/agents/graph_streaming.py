import json
import logging
import time
from typing import Any

from langchain_core.messages import AIMessageChunk, AIMessage, ToolMessage

from src.graph.state import Usage

class GraphStreaming:

    """Graph流式处理，提供通用的Graph流式事件处理方法。"""
    
    def __init__(self, *args, **kwargs):
        """初始化，确保 logger 和 model_id 属性存在。"""
        super().__init__(*args, **kwargs)
        if not hasattr(self, 'logger'):
            self.logger = logging.getLogger(self.__class__.__name__)
        if not hasattr(self, 'model_id'):
            self.model_id = getattr(self, 'model_id', 'default-model')
        # 跟踪每个 thread_id 的 reasoning_content 状态
        if not hasattr(self, '_reasoning_state'):
            self._reasoning_state = {}  # {thread_id: {'in_reasoning': bool, 'has_reasoning': bool}}
    
    def _validate_tool_call_chunks(self, tool_call_chunks):
        """
            验证和记录工具调用块结构以进行调试。

            Args:
                tool_call_chunks: 工具调用块列表

            Returns:
                None
        """
        if not tool_call_chunks:
            return
        
        self.logger.debug(f"Validating tool_call_chunks: count={len(tool_call_chunks)}")
        
        indices_seen = set()   # 索引
        tool_ids_seen = set()   # 工具ID
        
        for i, chunk in enumerate(tool_call_chunks):  # 遍历工具调用块
            index = chunk.get("index")
            tool_id = chunk.get("id")
            name = chunk.get("name", "")
            has_args = "args" in chunk  # 是否包含args
            
            self.logger.debug(
                f"Chunk {i}: index={index}, id={tool_id}, name={name}, "
                f"has_args={has_args}, type={chunk.get('type')}"
            )
            
            if index is not None:
                indices_seen.add(index)
            if tool_id:
                tool_ids_seen.add(tool_id)
        
        if len(indices_seen) > 1:
            self.logger.debug(
                f"Multiple indices detected: {sorted(indices_seen)} - "
                f"This may indicate consecutive tool calls"
            )

    def _process_tool_call_chunks(self, tool_call_chunks):
        """
            处理工具调用块，并进行正确的索引分组。

            在流式处理中，LangChain的ToolCallChunk会合并字符串属性（name, args）当块具有相同的索引时。我们需要：
            1. 按索引分组
            2. 检测索引冲突与不同的工具名称
            3. 累积相同索引的参数
            4. 返回正确的分隔工具调用
        """
        if not tool_call_chunks:
            return []
        
        self._validate_tool_call_chunks(tool_call_chunks)
        
        chunks = []
        chunk_by_index = {}  # Group chunks by index to handle streaming accumulation
        
        for chunk in tool_call_chunks:
            index = chunk.get("index")
            chunk_id = chunk.get("id")
            
            if index is not None:
                # 创建或更新索引的条目
                if index not in chunk_by_index:
                    chunk_by_index[index] = {
                        "name": "",
                        "args": "",
                        "id": chunk_id or "",
                        "index": index,
                        "type": chunk.get("type", ""),
                    }
                
                # 验证和累积工具名称
                chunk_name = chunk.get("name", "")
                if chunk_name:
                    stored_name = chunk_by_index[index]["name"]
                    
                    # 检查索引冲突与不同的工具名称
                    if stored_name and stored_name != chunk_name:
                        self.logger.warning(
                            f"Tool name mismatch detected at index {index}: "
                            f"'{stored_name}' != '{chunk_name}'. "
                            f"This may indicate a streaming artifact or consecutive tool calls "
                            f"with the same index assignment."
                        )
                        # 保持第一个名称以防止拼接
                    else:
                        chunk_by_index[index]["name"] = chunk_name
                
                # 更新ID如果提供了新的ID
                if chunk_id and not chunk_by_index[index]["id"]:
                    chunk_by_index[index]["id"] = chunk_id
                
                # 累积参数
                if chunk.get("args"):
                    chunk_by_index[index]["args"] += chunk.get("args", "")
            else:
                # 处理没有显式索引的块（边缘情况）
                self.logger.debug(f"Chunk without index encountered: {chunk}")
                chunks.append({
                    "name": chunk.get("name", ""),
                    "args": chunk.get("args", ""),
                    "id": chunk.get("id", ""),
                    "index": 0,
                    "type": chunk.get("type", ""),
                })
        
        # 将索引化的块转换为列表，按索引排序以获得正确的顺序
        for index in sorted(chunk_by_index.keys()):
            chunk_data = chunk_by_index[index]
            chunk_data["args"] = chunk_data["args"]
            chunks.append(chunk_data)
            self.logger.debug(
                f"Processed tool call: index={index}, name={chunk_data['name']}, "
                f"id={chunk_data['id']}"
            )
        
        return chunks

    def _create_interrupt_event(self, thread_id, event_data):
        """创建中断事件"""
        interrupt_obj = event_data["__interrupt__"][0]
        # 获取中断ID：优先使用id属性，如果没有则尝试从ns生成（向后兼容）
        interrupt_id = getattr(interrupt_obj, 'id', None)
        if interrupt_id is None:
            # 向后兼容：尝试从ns获取
            ns = getattr(interrupt_obj, 'ns', None)
            if ns and isinstance(ns, (list, tuple)) and len(ns) > 0:
                interrupt_id = ns[0]
            else:
                interrupt_id = "unknown"
        
        return self._make_event(
            "interrupt",
            {
                "thread_id": thread_id,
                "id": interrupt_id,
                "role": "assistant",
                "content": interrupt_obj.value,
                "finish_reason": "interrupt"
            }
        )

    def _make_event(self, event_type: str, data: dict[str, Any]):
        """
            创建流式事件字符串。

            Args:
                event_type: 事件类型
                data: 事件数据

            Returns:
                event: 事件字符串
        """
        if data.get("content") == "":
            data.pop("content")
        
        try:
            json_data = json.dumps(data, ensure_ascii=False)

            return f"data: {json_data}\n\n"

        except (TypeError, ValueError) as e:
            self.logger.error(f"Error serializing event data: {e}")
            # Return a safe error event
            error_data = json.dumps({"error": "Serialization failed"}, ensure_ascii=False)
            return f"event: error\ndata: {error_data}\n\n"

    def _create_usage_event_stream_message(self, usage, usage_metadata, thread_id):
        # 对话结束时重置 reasoning 状态，以便下一轮对话能正确添加标签
        if thread_id in self._reasoning_state:
            self._reasoning_state[thread_id]['in_reasoning'] = False
            self._reasoning_state[thread_id]['has_reasoning'] = False

        event_stream_message = {
            "id": f"chatcmpl-{usage_metadata.get('chunk_id_base', '')}-{usage_metadata.get('step_index', 0)}",
            "object": "chat.completion.chunk",
            "created": usage_metadata.get("created", int(time.time())),
            "conversation_id": thread_id,
            "model": self.model_id,
            "choices": [
                {
                    "index": 0,
                    "delta": {},
                    "finish_reason": "stop",
                }
            ],
            "usage": usage.model_dump(),
        }

        return event_stream_message

    def _create_event_stream_message(self, message_chunk, message_metadata, thread_id):
        """创建事件流消息对象。"""
        content = message_chunk.content

        if not isinstance(content, str):
            content = json.dumps(content, ensure_ascii=False)

        # 初始化该 thread_id 的状态
        if thread_id not in self._reasoning_state:
            self._reasoning_state[thread_id] = {'in_reasoning': False, 'has_reasoning': False}

        state = self._reasoning_state[thread_id]
        finish_reason = message_metadata.get("finish_reason")

        # 处理 reasoning_content：用标签包裹并添加到 content 中
        reasoning_content = ""
        if message_chunk.additional_kwargs.get("reasoning_content"):
            reasoning_content = message_chunk.additional_kwargs[
                "reasoning_content"
            ]
        if reasoning_content:
            # 如果是第一个 reasoning_content，添加开始标签
            if not state['has_reasoning']:
                reasoning_content = f"<think>{reasoning_content}"
                state['has_reasoning'] = True
                state['in_reasoning'] = True
            
            content = reasoning_content
        elif state['in_reasoning']:
            # 如果之前有 reasoning_content，但现在没有了，说明上一个 reasoning_content 是最后一个
            # 需要在上一个块添加结束标签，但我们已经处理过了
            # 所以在这个非 reasoning_content 的内容前添加结束标签
            if content:
                content = f"</think>{content}"
            else:
                content = "</think>"
            state['in_reasoning'] = False

        event_stream_message = {
            "id": f"chatcmpl-{message_metadata.get('chunk_id_base', '')}-{message_metadata.get('step_index', 0)}",
            "object": "chat.completion.chunk",
            "created": message_metadata.get("created", int(time.time())),
            "conversation_id": thread_id,
            "model": self.model_id,
            "choices": [
                {
                    "index": 0,
                    "delta": {"role": "assistant", "content": content},
                    "finish_reason": finish_reason,
                }
            ]
        }

        return event_stream_message

    async def _process_message_chunk(self, message_chunk, message_metadata, thread_id):
        """
            处理单个消息块，并生成适当的事件。

            Args:
                message_chunk: 消息块
                message_metadata: 消息元数据
                thread_id: 会话ID

            Returns:
                event: 事件
        """
        if isinstance(message_chunk, Usage):
            event_stream_message = self._create_usage_event_stream_message(
                message_chunk, message_metadata, thread_id
            )
        else:
            event_stream_message = self._create_event_stream_message(
                message_chunk, message_metadata, thread_id
            )

        if isinstance(message_chunk, ToolMessage):
            # Tool Message - Return the result of the tool call
            self.logger.debug(f"[{thread_id}] Processing ToolMessage")
            tool_call_id = message_chunk.tool_call_id
            event_stream_message["tool_call_id"] = tool_call_id
            yield self._make_event("tool_call_result", event_stream_message)
        elif isinstance(message_chunk, AIMessageChunk):
            # AI Message - Raw message tokens
            if message_chunk.tool_calls:
                # AI Message - Tool Call (complete tool calls)
                tool_names = [tc.get('name', 'unknown') for tc in message_chunk.tool_calls]
                self.logger.debug(f"[{thread_id}] AIMessageChunk has complete tool_calls: {tool_names}")
                event_stream_message["tool_calls"] = message_chunk.tool_calls
                
                # Process tool_call_chunks with proper index-based grouping
                processed_chunks = self._process_tool_call_chunks(
                    message_chunk.tool_call_chunks
                )
                if processed_chunks:
                    event_stream_message["tool_call_chunks"] = processed_chunks
                    
                self.logger.debug(f"[{thread_id}] Yielding tool_calls event")
                yield self._make_event("tool_calls", event_stream_message)
            elif message_chunk.tool_call_chunks:
                # AI Message - Tool Call Chunks (streaming)
                processed_chunks = self._process_tool_call_chunks(
                    message_chunk.tool_call_chunks
                )
                
                # Emit separate events for chunks with different indices (tool call boundaries)
                if processed_chunks:
                    # Include all processed chunks in the event
                    event_stream_message["tool_call_chunks"] = processed_chunks
                    
                self.logger.debug(f"[{thread_id}] Yielding tool_call_chunks event")
                yield self._make_event("tool_call_chunks", event_stream_message)
            else:
                # AI Message - Raw message tokens
                content_len = len(message_chunk.content) if isinstance(message_chunk.content, str) else 0
                self.logger.debug(f"[{thread_id}] AIMessageChunk is raw message tokens, content_len={content_len}")
                # 如果 content 为空且没有其他有意义的内容（如 finish_reason、reasoning_content），则跳过
                finish_reason = message_metadata.get("finish_reason")
                if content_len == 0 and not finish_reason and not message_chunk.additional_kwargs.get("reasoning_content"):
                    self.logger.debug(f"[{thread_id}] Skipping empty AIMessageChunk")
                    return
                yield self._make_event("message_chunk", event_stream_message)
        elif isinstance(message_chunk, AIMessage):
            # AI Message - Raw message tokens
            content_len = len(message_chunk.content) if isinstance(message_chunk.content, str) else 0
            self.logger.debug(f"[{thread_id}] AIMessage is raw message tokens, content_len={content_len}")
            # 如果 content 为空且没有其他有意义的内容（如 finish_reason、reasoning_content），则跳过
            finish_reason = message_metadata.get("finish_reason")
            if content_len == 0 and not finish_reason and not message_chunk.additional_kwargs.get("reasoning_content"):
                self.logger.debug(f"[{thread_id}] Skipping empty AIMessage")
                return
            yield self._make_event("message_chunk", event_stream_message)
        elif isinstance(message_chunk, Usage):
            self.logger.info(f"[{thread_id}] Usage: {message_chunk}")
            yield self._make_event("usage", event_stream_message)

