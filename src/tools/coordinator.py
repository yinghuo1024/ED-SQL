from langchain_core.tools import tool


@tool
def handoff_to_planner(intent_summary: str) -> str:
    """将已明确的用户查询意图转交给规划器处理。当用户问题意图清晰、可以进行数据库查询时调用此工具。

    Args:
        intent_summary: 对用户查询意图的清晰描述，应包含查询目标、指标和条件等关键信息
    """
    return "已转交给规划器"


@tool
def handoff_after_clarification(intent_summary: str) -> str:
    """在完成澄清后，将明确的查询意图转交给规划器处理。当经过澄清对话后用户意图已明确时调用此工具。

    Args:
        intent_summary: 经过澄清后的用户查询意图摘要，应包含查询目标、指标和条件等关键信息
    """
    return "澄清完成，已转交给规划器"
