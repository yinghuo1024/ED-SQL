"""
    SQL 生成与执行工具
    
    此工具作为子图的触发器，由 execute_tools_node 解析并调用 sql_generator_graph。
"""
from langchain_core.tools import tool


@tool
def sql_generator_tool(instruction: str = "") -> str:
    """
    根据已有模式信息生成 SQL 并执行。
    
    使用场景：
    - 模式链接完成后，需要生成 SQL
    - SQL 执行失败或返回空结果，需要根据反馈修正 SQL
    - 列值验证后发现值不匹配，需要修正 WHERE 条件
    
    Args:
        instruction: 可选的修正指示。用于指导 SQL 生成器如何修正 SQL。
                    例如：
                    - "" (空字符串，首次生成)
                    - "将 WHERE 条件中的 '北京' 改为 '北京市'"
                    - "添加 GROUP BY 子句"
                    - "检查日期格式是否正确"
    
    Returns:
        str: SQL 执行结果描述（由 execute_tools_node 填充实际结果）
    """
    # 此函数体不会被执行，仅用于工具定义
    # 实际执行由 execute_tools_node 调用 sql_generator_graph 完成
    return "由 execute_tools_node 执行"