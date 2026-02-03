class BaseNL2SQL:
    """
        nl2sql 基类，提供nl2sql方法的基类，包括：
        1. 输入：问题、上下文、表结构
        2. 输出：sql语句
        3. 方法：
            - 问题分析：分析问题，提取问题中的关键信息
            - 表结构分析：分析表结构，提取表结构中的关键信息
            - 生成sql语句：根据问题和表结构，生成sql语句
            - 执行sql语句：执行sql语句，获取结果
            - 返回结果：返回结果
    """

    def __init__(self, question: str, context: str, table_structure: str):
        pass