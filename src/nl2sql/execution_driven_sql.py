import logging
import re
from typing import List, Dict, Any, Optional

from src.core.llms import get_llm_by_type
from src.prompts.template import apply_system_prompt_template
from src.core.database import get_sql_executor, SQLCheckAndRepair

from ..graph.state import ValidationResult, ExecutionResult
from ..utils import ainvoke_llm_with_usage

logger = logging.getLogger(__name__)

# MySQL → SQLite 常见函数映射（正则替换），用于后处理 LLM 输出中残余的 MySQL 语法
_MYSQL_TO_SQLITE_PATTERNS = [
    # NOW() → datetime('now')
    (re.compile(r"\bNOW\s*\(\s*\)", re.IGNORECASE), "datetime('now')"),
    # CURDATE() → date('now')
    (re.compile(r"\bCURDATE\s*\(\s*\)", re.IGNORECASE), "date('now')"),
    # YEAR(col) → CAST(strftime('%Y', col) AS INTEGER)
    (re.compile(r"\bYEAR\s*\(\s*([^)]+?)\s*\)", re.IGNORECASE), r"CAST(strftime('%Y', \1) AS INTEGER)"),
    # MONTH(col) → CAST(strftime('%m', col) AS INTEGER)
    (re.compile(r"\bMONTH\s*\(\s*([^)]+?)\s*\)", re.IGNORECASE), r"CAST(strftime('%m', \1) AS INTEGER)"),
    # DAY(col) → CAST(strftime('%d', col) AS INTEGER)
    (re.compile(r"\bDAY\s*\(\s*([^)]+?)\s*\)", re.IGNORECASE), r"CAST(strftime('%d', \1) AS INTEGER)"),
    # CONCAT(a, b, ...) → a || b || ...  (简单场景，最多 5 个参数)
    (re.compile(r"\bCONCAT\s*\(\s*([^,)]+?)\s*,\s*([^)]+?)\s*\)", re.IGNORECASE), r"\1 || \2"),
    # IF(cond, true_val, false_val) → IIF(cond, true_val, false_val)（SQLite 不支持 MySQL 的 IF）
    (re.compile(r"\bIF\s*\(\s*([^,]+?)\s*,\s*([^,]+?)\s*,\s*([^)]+?)\s*\)", re.IGNORECASE), r"IIF(\1, \2, \3)"),
]


class ExecutionDrivenNL2SQL:
    """
    ED-SQL, Execution Driven NL2SQL
    """

    @staticmethod
    def _extract_db_type(m_schema_str: str) -> str:
        """从 M_schema_str 中提取数据库类型（sqlite/mysql/postgresql），默认 mysql。"""
        m = re.search(r'【DB_TYPE】\s*(\w+)', m_schema_str or "")
        return m.group(1).lower().strip() if m else "mysql"

    @staticmethod
    def _extract_column_names_from_schema(m_schema_str: str) -> set:
        """
        从 M_schema_str 中提取所有列名。
        列名是 Schema 区块中每行括号内的第一个逗号前的内容，如：
            (School Code, ..., ..., Examples: [...])
        """
        columns = set()
        for line in m_schema_str.split('\n'):
            stripped = line.strip()
            if stripped.startswith('(') and ',' in stripped:
                col_name = stripped[1:].split(',', 1)[0].strip()
                if col_name:
                    columns.add(col_name)
        return columns

    @staticmethod
    def _quote_multiword_columns(sql: str, m_schema_str: str) -> str:
        """
        后处理：自动为 SQL 中未加引号的含空格列名加上反引号。

        典型错误如 `f.School Code` 被 SQL 引擎解析为 `f.School` + `Code`（语法错误），
        修复为 `f.`School Code``。

        还处理含括号的列名，如 `Enrollment (K-12)` → ``Enrollment (K-12)``
        """
        all_columns = ExecutionDrivenNL2SQL._extract_column_names_from_schema(m_schema_str)
        # 只处理需要引用的列名（含空格或特殊字符）
        cols_need_quoting = {
            c for c in all_columns
            if ' ' in c or '(' in c or ')' in c or '-' in c
        }
        if not cols_need_quoting:
            return sql

        # 按长度降序排列，避免短名误匹配长名的子串
        for col in sorted(cols_need_quoting, key=len, reverse=True):
            escaped = re.escape(col)
            # 模式1: alias.Column Name（最常见）—— 只匹配未被引号包裹的
            # 例如 f.School Code → f.`School Code`
            pattern = re.compile(
                r'(\b\w+\.)(?![`"\'])(' + escaped + r')(?![`"\w])'
            )
            sql = pattern.sub(lambda m: m.group(1) + '`' + col + '`', sql)

            # 模式2: 在 SELECT / ON / WHERE / BY / , 之后直接出现的未引用列名
            # 例如 ORDER BY School Code → ORDER BY `School Code`
            pattern2 = re.compile(
                r'(?<=\s)(?![`"\'])(' + escaped + r')(?![`"\w])'
            )
            # 仅当该列名在 SQL 中出现且未被引用时才替换
            # 用回调避免替换已经被引号包裹的
            def _safe_replace(match, _col=col):
                start = match.start()
                # 检查前一个非空白字符是否是引号
                prefix = sql[:start].rstrip()
                if prefix and prefix[-1] in ('`', '"', "'"):
                    return match.group(0)
                return '`' + _col + '`'

            sql = pattern2.sub(_safe_replace, sql)

        return sql

    @staticmethod
    def _postprocess_sql_for_sqlite(sql: str) -> str:
        """后处理：将 LLM 输出中残留的 MySQL 函数自动转换为 SQLite 等价写法。"""
        for pattern, replacement in _MYSQL_TO_SQLITE_PATTERNS:
            sql = pattern.sub(replacement, sql)
        return sql

    @staticmethod
    async def generate_sql(
        query: str,
        M_schema_str: str,
        revision_plan: str,
        previous_sql: Optional[str],
        domain_knowledge: str = "",
    ) -> Optional[str]:
        """
        使用 LLM 生成 SQL
        
        Args:
            query: 用户问题
            M_schema_str: 数据库模式信息字符串
            revision_plan: 修订计划（如果需要修正之前的 SQL）
            previous_sql: 之前生成的 SQL（如果需要修正）
            domain_knowledge: 与问题相关的领域知识，用于 sql_generation 模板渲染
            
        Returns:
            生成的 SQL 字符串，失败返回 None
        """
        # 从 M_schema_str 中提取数据库类型，用于动态适配提示词
        db_type = ExecutionDrivenNL2SQL._extract_db_type(M_schema_str)

        # 构建额外上下文
        extra_context_parts = []
        if revision_plan:
            extra_context_parts.append(f"修正指示: {revision_plan}")
            extra_context_parts.append("若修正涉及表名替换，请以上方【Schema】中目标表的列名为准，将原表对应的列名全部改为目标表实际存在的列名（例如表 clients 的 client_id 对应表 counterparties 的 counterparty_id）。")
        if previous_sql:
            extra_context_parts.append(f"之前生成的 SQL: {previous_sql}")
        
        extra_context = "\n".join(extra_context_parts) if extra_context_parts else ""
        
        try:
            # 加载 prompt 模板，传入 db_type 和 domain_knowledge 供 Jinja2 渲染
            template_vars = {
                "domain_knowledge": domain_knowledge or "",
                "db_type": db_type,
            }
            system_prompt = apply_system_prompt_template("sql_generation", template_vars)
        
            user_prompt = f"""
                用户问题: {query}

                数据库模式信息:
                {M_schema_str}
            """
            if extra_context:
                user_prompt += f"\n\n额外上下文:\n{extra_context}"
            
            user_prompt += "\n\n请生成 SQL 查询语句:"
            
            llm = get_llm_by_type("basic")
            llm_messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ]

            response, usage = await ainvoke_llm_with_usage(llm, llm_messages)
            sql = response.content.strip()
            
            # 清理可能的 markdown 代码块标记
            sql = ExecutionDrivenNL2SQL._clean_sql_response(sql)

            # 后处理：自动为含空格/特殊字符的列名加反引号（防止语法错误）
            sql = ExecutionDrivenNL2SQL._quote_multiword_columns(sql, M_schema_str)

            # 针对 SQLite，后处理残留的 MySQL 函数调用
            if db_type == "sqlite":
                sql = ExecutionDrivenNL2SQL._postprocess_sql_for_sqlite(sql)
            
            return sql, usage
        except Exception as e:
            logger.error(f"SQL generation failed: {e}")
            return None, None

    @staticmethod
    def _clean_sql_response(sql: str) -> str:
        """清理 LLM 响应中可能的 markdown 代码块标记"""
        sql = sql.strip()
        if sql.startswith("```sql"):
            sql = sql[6:]
        elif sql.startswith("```"):
            sql = sql[3:]
        if sql.endswith("```"):
            sql = sql[:-3]
        return sql.strip()

    @staticmethod
    async def execute_sql(datasource_id: int, sql: str) -> ExecutionResult:
        """执行 SQL 并返回结果"""
        try:
            executor = get_sql_executor(datasource_id)
            result = executor.execute(sql)
            return ExecutionResult(
                success=result.success,
                data=result.data,
                error=result.error
            )
        except Exception as e:
            logger.info(f"SQL execution failed: {e}")
            return ExecutionResult(success=False, error=str(e), data=None)

    @staticmethod
    async def validate_sql(sql: str) -> ValidationResult:
        """验证 SQL"""
        # TODO: 检查是否真的会生成suggested_fix
        try:
            checker = SQLCheckAndRepair()
            result = checker.validate_and_repair(sql)
            return result
        except Exception as e:
            logger.info(f"SQL validation failed: {e}")
            return ValidationResult(is_sql_valid=False, issues=[str(e)], suggested_fix="")

    