"""
    模式链接工具
    
    此工具作为子图的触发器，由 execute_tools_node 解析并调用 schema_linker_graph。
    底层采用混合检索，原理以语义相似度为主，支持用不同表述/同义词检索到相关表列。
"""
from langchain_core.tools import tool


@tool
def schema_linker_tool(query: str) -> str:
    """
    根据问题检索相关的数据库表和列（模式链接）。采用混合检索，以语义相似度为主。
    
    使用场景：
    - 初始状态，尚未进行模式链接
    - SQL 执行失败，提示表或列不存在
    - 需要补充更多相关的模式信息
    
    Args:
        query: 用于检索模式的问题或关键词。
               可以是原始用户问题，也可以是根据分析生成的检索问题。
               例如：
               - "查询北京的销售数据" (原始问题)
               - "销售表 地区字段" (补充检索)
    
    Returns:
        str: 模式链接结果描述（由 execute_tools_node 填充实际结果）
    """
    # 此函数体不会被执行，仅用于工具定义
    # 实际执行由 execute_tools_node 调用 schema_linker_graph 完成
    return "由 execute_tools_node 执行"