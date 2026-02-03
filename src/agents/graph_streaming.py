import logging
import json
from uuid import uuid4

from langchain_core.messages import AIMessageChunk, ToolMessage
from src.utils.log_sanitizer import sanitize_agent_name, sanitize_log_input, sanitize_thread_id, sanitize_tool_name
from src.utils.json_utils import sanitize_args

class GraphStreaming:

    def __init__(self):
        self.logger = logging.getLogger(__name__)

    def _process_tool_call_chunks(self, tool_call_chunks):
        """
            处理 tool call 分片，并按 index 合并为一条完整的tool call。
        """
        if not tool_call_chunks:
            return []
        
        chunks = []
        chunk_by_index = {}  # Group chunks by index to handle streaming accumulation
        
        for chunk in tool_call_chunks:
            index = chunk.get("index")
            chunk_id = chunk.get("id")
            
            if index is not None:
                # Create or update entry for this index
                if index not in chunk_by_index:
                    chunk_by_index[index] = {
                        "name": "",
                        "args": "",
                        "id": chunk_id or "",
                        "index": index,
                        "type": chunk.get("type", ""),
                    }
                
                # Validate and accumulate tool name
                chunk_name = chunk.get("name", "")
                if chunk_name:
                    stored_name = chunk_by_index[index]["name"]
                    
                    # Check for index collision with different tool names
                    if stored_name and stored_name != chunk_name:
                        self.logger.warning(
                            f"Tool name mismatch detected at index {index}: "
                            f"'{stored_name}' != '{chunk_name}'. "
                            f"This may indicate a streaming artifact or consecutive tool calls "
                            f"with the same index assignment."
                        )
                        # Keep the first name to prevent concatenation
                    else:
                        chunk_by_index[index]["name"] = chunk_name
                
                # Update ID if new one provided
                if chunk_id and not chunk_by_index[index]["id"]:
                    chunk_by_index[index]["id"] = chunk_id
                
                # Accumulate arguments
                if chunk.get("args"):
                    chunk_by_index[index]["args"] += chunk.get("args", "")
            else:
                # Handle chunks without explicit index (edge case)
                self.logger.debug(f"Chunk without index encountered: {chunk}")
                chunks.append({
                    "name": chunk.get("name", ""),
                    "args": sanitize_args(chunk.get("args", "")),
                    "id": chunk.get("id", ""),
                    "index": 0,
                    "type": chunk.get("type", ""),
                })
        
        # Convert indexed chunks to list, sorted by index for proper order
        for index in sorted(chunk_by_index.keys()):
            chunk_data = chunk_by_index[index]
            chunk_data["args"] = sanitize_args(chunk_data["args"])
            chunks.append(chunk_data)
            self.logger.debug(
                f"Processed tool call: index={index}, name={chunk_data['name']}, "
                f"id={chunk_data['id']}"
            )
        
        return chunks


    def _create_event_stream_message(
        self, message_chunk, message_metadata, thread_id
    ):
        """Create base event stream message."""
        content = message_chunk.content
        if not isinstance(content, str):
            content = json.dumps(content, ensure_ascii=False)

        event_stream_message = {
            "thread_id": thread_id,
            "id": message_chunk.id,
            "role": "assistant",
            "checkpoint_ns": message_metadata.get("checkpoint_ns", ""),
            "langgraph_node": message_metadata.get("langgraph_node", ""),
            "langgraph_path": message_metadata.get("langgraph_path", ""),
            "langgraph_step": message_metadata.get("langgraph_step", ""),
            "content": content,
        }

        # Add optional fields
        if message_chunk.additional_kwargs.get("reasoning_content"):
            event_stream_message["reasoning_content"] = message_chunk.additional_kwargs[
                "reasoning_content"
            ]

        if message_chunk.response_metadata.get("finish_reason"):
            event_stream_message["finish_reason"] = message_chunk.response_metadata.get(
                "finish_reason"
            )

        return event_stream_message


    def _create_interrupt_event(self, thread_id, event_data):
        """Create interrupt event."""
        return self._make_event(
            "interrupt",
            {
                "thread_id": thread_id,
                "id": event_data["__interrupt__"][0].ns[0],
                "role": "assistant",
                "content": event_data["__interrupt__"][0].value,
                "finish_reason": "interrupt",
                "options": [
                    {"text": "Edit plan", "value": "edit_plan"},
                    {"text": "Start research", "value": "accepted"},
                ],
            },
        )


    def _process_initial_messages(self, message, thread_id):
        """Process initial messages and yield formatted events."""
        json_data = json.dumps(
            {
                "thread_id": thread_id,
                "id": "run--" + message.get("id", uuid4().hex),
                "role": "user",
                "content": message.get("content", ""),
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )
        # chat_stream_message(
        #     thread_id, f"event: message_chunk\ndata: {json_data}\n\n", "none"
        # )


    async def _process_message_chunk(self, message_chunk, message_metadata, thread_id):
        """Process a single message chunk and yield appropriate events."""
        
        event_stream_message = self._create_event_stream_message(
            message_chunk, message_metadata, thread_id
        )

        if isinstance(message_chunk, ToolMessage):
            # Tool Message - Return the result of the tool call
            self.logger.debug(f"[{thread_id}] Processing ToolMessage")
            tool_call_id = message_chunk.tool_call_id
            event_stream_message["tool_call_id"] = tool_call_id
            
            # Validate tool_call_id for debugging
            if tool_call_id:
                safe_tool_id = sanitize_log_input(tool_call_id, max_length=100)
                self.logger.debug(f"[{thread_id}] ToolMessage with tool_call_id: {safe_tool_id}")
            else:
                self.logger.warning(f"[{thread_id}] ToolMessage received without tool_call_id")
            
            self.logger.debug(f"[{thread_id}] Yielding tool_call_result event")
            yield self._make_event("tool_call_result", event_stream_message)
        elif isinstance(message_chunk, AIMessageChunk):
            # AI Message - Raw message tokens
            has_tool_calls = bool(message_chunk.tool_calls)
            has_chunks = bool(message_chunk.tool_call_chunks)
            self.logger.debug(f"[{thread_id}] Processing AIMessageChunk, tool_calls={has_tool_calls}, tool_call_chunks={has_chunks}")
            
            if message_chunk.tool_calls:
                # AI Message - Tool Call (complete tool calls)
                safe_tool_names = [sanitize_tool_name(tc.get('name', 'unknown')) for tc in message_chunk.tool_calls]
                self.logger.debug(f"[{thread_id}] AIMessageChunk has complete tool_calls: {safe_tool_names}")
                event_stream_message["tool_calls"] = message_chunk.tool_calls
                
                # Process tool_call_chunks with proper index-based grouping
                processed_chunks = self._process_tool_call_chunks(
                    message_chunk.tool_call_chunks
                )
                if processed_chunks:
                    event_stream_message["tool_call_chunks"] = processed_chunks
                    safe_chunk_names = [sanitize_tool_name(c.get('name')) for c in processed_chunks]
                    self.logger.debug(
                        f"[{thread_id}] Tool calls: {safe_tool_names}, "
                        f"Processed chunks: {len(processed_chunks)}"
                    )
                
                self.logger.debug(f"[{thread_id}] Yielding tool_calls event")
                yield self._make_event("tool_calls", event_stream_message)
            elif message_chunk.tool_call_chunks:
                # AI Message - Tool Call Chunks (streaming)
                chunks_count = len(message_chunk.tool_call_chunks)
                self.logger.debug(f"[{thread_id}] AIMessageChunk has streaming tool_call_chunks: {chunks_count} chunks")
                processed_chunks = self._process_tool_call_chunks(
                    message_chunk.tool_call_chunks
                )
                
                # Emit separate events for chunks with different indices (tool call boundaries)
                if processed_chunks:
                    prev_chunk = None
                    for chunk in processed_chunks:
                        current_index = chunk.get("index")
                        
                        # Log index transitions to detect tool call boundaries
                        if prev_chunk is not None and current_index != prev_chunk.get("index"):
                            prev_name = sanitize_tool_name(prev_chunk.get('name'))
                            curr_name = sanitize_tool_name(chunk.get('name'))
                            self.logger.debug(
                                f"[{thread_id}] Tool call boundary detected: "
                                f"index {prev_chunk.get('index')} ({prev_name}) -> "
                                f"{current_index} ({curr_name})"
                            )
                        
                        prev_chunk = chunk
                    
                    # Include all processed chunks in the event
                    event_stream_message["tool_call_chunks"] = processed_chunks
                    safe_chunk_names = [sanitize_tool_name(c.get('name')) for c in processed_chunks]
                    self.logger.debug(
                        f"[{thread_id}] Streamed {len(processed_chunks)} tool call chunk(s): "
                        f"{safe_chunk_names}"
                    )
                
                self.logger.debug(f"[{thread_id}] Yielding tool_call_chunks event")
                yield self._make_event("tool_call_chunks", event_stream_message)
            else:
                # AI Message - Raw message tokens
                content_len = len(message_chunk.content) if isinstance(message_chunk.content, str) else 0
                self.logger.debug(f"[{thread_id}] AIMessageChunk is raw message tokens, content_len={content_len}")
                yield self._make_event("message_chunk", event_stream_message)


    def _make_event(self, event_type: str, data: dict[str, any]):
        if data.get("content") == "":
            data.pop("content")
        # Ensure JSON serialization with proper encoding
        try:
            json_data = json.dumps(data, ensure_ascii=False)

            finish_reason = data.get("finish_reason", "")
            # chat_stream_message(
            #     data.get("thread_id", ""),
            #     f"event: {event_type}\ndata: {json_data}\n\n",
            #     finish_reason,
            # )

            return f"event: {event_type}\ndata: {json_data}\n\n"
        except (TypeError, ValueError) as e:
            self.logger.error(f"Error serializing event data: {e}")
            # Return a safe error event
            error_data = json.dumps({"error": "Serialization failed"}, ensure_ascii=False)
            return f"event: error\ndata: {error_data}\n\n"

