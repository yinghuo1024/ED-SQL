from .state import NL2SQLState

# 工具调用总次数上限，达到后不再执行新工具，直接进入 answer
MAX_TOOL_CALLS = 10


def planner_condition(state: NL2SQLState):
    messages = state.get("messages", [])
    if not messages:
        return "answer"

    # 已达最大工具调用次数时，直接进入 answer，终止 planner 循环
    tool_call_count = state.get("tool_call_count") or {}
    total_calls = sum(tool_call_count.values())
    if total_calls >= MAX_TOOL_CALLS:
        return "answer"

    last_msg = messages[-1]
    tool_calls = getattr(last_msg, "tool_calls", None)
    if tool_calls:
        return "tools"
    return "answer"