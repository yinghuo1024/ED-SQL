import logging
from typing import List, Dict, Any, Optional

from src.core.llms import get_llm_by_type
from src.prompts.template import apply_system_prompt_template
from src.core.database import get_sql_executor, SQLCheckAndRepair

from ..graph.state import ValidationResult, ExecutionResult
from ..utils import ainvoke_llm_with_usage

logger = logging.getLogger(__name__)


class ExecutionDrivenNL2SQL:
    """
    ED-SQL, Execution Driven NL2SQL
    """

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
        # 构建额外上下文
        extra_context_parts = []
        if revision_plan:
            extra_context_parts.append(f"修正指示: {revision_plan}")
            extra_context_parts.append("若修正涉及表名替换，请以上方【Schema】中目标表的列名为准，将原表对应的列名全部改为目标表实际存在的列名（例如表 clients 的 client_id 对应表 counterparties 的 counterparty_id）。")
        if previous_sql:
            extra_context_parts.append(f"之前生成的 SQL: {previous_sql}")
        
        extra_context = "\n".join(extra_context_parts) if extra_context_parts else ""
        
        try:
            # 加载 prompt 模板（传入 domain_knowledge 供 sql_generation.md 渲染）
            template_vars = {"domain_knowledge": domain_knowledge or ""}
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

    