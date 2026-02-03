"""
    SQL 检查和修复类
"""
import logging
import re
from typing import Dict, List

import sqlparse

from src.graph.state import ValidationResult

logger = logging.getLogger(__name__)


class SQLCheckAndRepair:
    """
    SQL 检查和修复类
    
    基于 sqlparse 库提供以下功能：
    1. SQL 语法检查
    2. 常见错误检测（未闭合引号、括号等）
    3. 自动修复常见问题
    4. SQL 格式化
    5. 结构完整性验证
    """

    def __init__(self):
        """初始化 SQL 检查和修复器"""
        self.errors: List[str] = []
        self.warnings: List[str] = []
        self.fixes_applied: List[str] = []

    def check_sql(self, sql_str: str) -> Dict[str, any]:
        """
        检查 SQL 语句，返回检查结果
        
        Args:
            sql_str: 要检查的 SQL 语句
            
        Returns:
            检查结果字典，包含：
            - valid: 是否有效
            - errors: 错误列表
            - warnings: 警告列表
            - parsed: 解析后的 SQL 对象
            - structure: SQL 结构信息
        """
        self.errors = []
        self.warnings = []
        
        if not sql_str or not sql_str.strip():
            return {
                "valid": False,
                "errors": ["SQL 语句为空"],
                "warnings": [],
                "parsed": None,
                "structure": None,
            }
        
        try:
            # 使用 sqlparse 解析 SQL
            parsed_statements = sqlparse.parse(sql_str)
            
            if not parsed_statements:
                return {
                    "valid": False,
                    "errors": ["无法解析 SQL 语句"],
                    "warnings": [],
                    "parsed": None,
                    "structure": None,
                }
            
            # 检查基本语法问题
            self._check_basic_syntax(sql_str)
            
            # 检查引号闭合
            self._check_quotes(sql_str)
            
            # 检查括号闭合
            self._check_parentheses(sql_str)
            
            # 检查 SQL 结构
            structure_info = self._analyze_structure(parsed_statements[0])
            
            # 检查关键字完整性
            self._check_keywords(parsed_statements[0])
            
            return {
                "valid": len(self.errors) == 0,
                "errors": self.errors,
                "warnings": self.warnings,
                "parsed": parsed_statements[0],
                "structure": structure_info,
            }
            
        except Exception as e:
            logger.error(f"SQL 检查过程中发生错误: {e}", exc_info=True)
            return {
                "valid": False,
                "errors": [f"SQL 检查过程中发生错误: {str(e)}"],
                "warnings": self.warnings,
                "parsed": None,
                "structure": None,
            }

    def repair_sql(self, sql_str: str, auto_fix: bool = True) -> Dict[str, any]:
        """
        修复 SQL 语句中的常见问题
        
        Args:
            sql_str: 要修复的 SQL 语句
            auto_fix: 是否自动修复问题
            
        Returns:
            修复结果字典，包含：
            - repaired: 修复后的 SQL
            - original: 原始 SQL
            - fixes_applied: 应用的修复列表
            - check_result: 修复后的检查结果
        """
        self.fixes_applied = []
        original_sql = sql_str
        
        if not sql_str or not sql_str.strip():
            return {
                "repaired": sql_str,
                "original": sql_str,
                "fixes_applied": [],
                "check_result": None,
            }
        
        repaired_sql = sql_str
        
        # 先检查问题
        check_result = self.check_sql(sql_str)
        
        if not auto_fix:
            return {
                "repaired": repaired_sql,
                "original": original_sql,
                "fixes_applied": [],
                "check_result": check_result,
            }
        
        # 修复未闭合的引号
        repaired_sql = self._fix_quotes(repaired_sql)
        
        # 修复未闭合的括号
        repaired_sql = self._fix_parentheses(repaired_sql)
        
        # 修复多余的空格
        repaired_sql = self._fix_whitespace(repaired_sql)
        
        # 修复缺少分号
        repaired_sql = self._fix_semicolon(repaired_sql)
        
        # 格式化 SQL
        repaired_sql = self.format_sql(repaired_sql)
        
        # 再次检查修复后的 SQL
        final_check = self.check_sql(repaired_sql)
        
        return {
            "repaired": repaired_sql,
            "original": original_sql,
            "fixes_applied": self.fixes_applied,
            "check_result": final_check,
        }

    def format_sql(self, sql_str: str, keyword_case: str = "upper") -> str:
        """
        格式化 SQL 语句
        
        Args:
            sql_str: 要格式化的 SQL 语句
            keyword_case: 关键字大小写 ("upper", "lower", "capitalize")
            
        Returns:
            格式化后的 SQL 语句
        """
        if not sql_str or not sql_str.strip():
            return sql_str
        
        try:
            formatted = sqlparse.format(
                sql_str,
                reindent=True,
                keyword_case=keyword_case,
                strip_comments=False,
                indent_width=2,
            )
            return formatted.strip()
        except Exception as e:
            logger.warning(f"SQL 格式化失败: {e}")
            return sql_str

    def _check_basic_syntax(self, sql_str: str):
        """检查基本语法问题"""
        sql_upper = sql_str.upper().strip()
        
        # 检查是否有主要 SQL 关键字
        main_keywords = ["SELECT", "INSERT", "UPDATE", "DELETE", "CREATE", "ALTER", "DROP"]
        has_main_keyword = any(keyword in sql_upper for keyword in main_keywords)
        
        if not has_main_keyword:
            self.warnings.append("SQL 语句可能缺少主要操作关键字（SELECT/INSERT/UPDATE/DELETE等）")
        
        # 检查是否有 SQL 注入风险的关键字
        dangerous_keywords = ["DROP", "TRUNCATE", "DELETE FROM"]
        for keyword in dangerous_keywords:
            if keyword in sql_upper:
                self.warnings.append(f"检测到危险关键字: {keyword}")

    def _check_quotes(self, sql_str: str):
        """检查引号闭合"""
        # 检查单引号
        # 排除转义的单引号
        single_quotes = 0
        i = 0
        while i < len(sql_str):
            if sql_str[i] == "'":
                # 检查是否是转义的引号
                if i > 0 and sql_str[i-1] == "\\":
                    i += 1
                    continue
                single_quotes += 1
            i += 1
        
        if single_quotes % 2 != 0:
            self.errors.append("SQL 语句中存在未闭合的单引号")
        
        # 检查双引号
        double_quotes = 0
        i = 0
        while i < len(sql_str):
            if sql_str[i] == '"':
                if i > 0 and sql_str[i-1] == "\\":
                    i += 1
                    continue
                double_quotes += 1
            i += 1
        
        if double_quotes % 2 != 0:
            self.errors.append("SQL 语句中存在未闭合的双引号")

    def _check_parentheses(self, sql_str: str):
        """检查括号闭合"""
        stack = []
        parentheses_map = {"(": ")", "[": "]", "{": "}"}
        
        i = 0
        while i < len(sql_str):
            char = sql_str[i]
            
            # 跳过字符串内的括号
            if char in ("'", '"'):
                quote_char = char
                i += 1
                while i < len(sql_str):
                    if sql_str[i] == quote_char and (i == 0 or sql_str[i-1] != "\\"):
                        break
                    i += 1
            
            if char in parentheses_map:
                stack.append((char, i))
            elif char in parentheses_map.values():
                if not stack:
                    self.errors.append(f"在位置 {i} 发现未匹配的右括号: {char}")
                else:
                    left_char, left_pos = stack.pop()
                    if parentheses_map[left_char] != char:
                        self.errors.append(f"在位置 {left_pos} 和 {i} 发现不匹配的括号")
            
            i += 1
        
        if stack:
            for left_char, pos in stack:
                self.errors.append(f"在位置 {pos} 发现未闭合的左括号: {left_char}")

    def _check_keywords(self, parsed_statement):
        """检查关键字完整性"""
        # 检查 SELECT 语句的完整性
        sql_str = str(parsed_statement).upper()
        
        if "SELECT" in sql_str:
            if "FROM" not in sql_str:
                self.errors.append("SELECT 语句缺少 FROM 子句")
            
            # 检查是否有 WHERE 但没有条件
            if "WHERE" in sql_str:
                where_pos = sql_str.find("WHERE")
                after_where = sql_str[where_pos + 5:].strip()
                if not after_where or after_where.startswith(("ORDER", "GROUP", "HAVING", "LIMIT")):
                    self.warnings.append("WHERE 子句可能缺少条件")

    def _analyze_structure(self, parsed_statement) -> Dict[str, any]:
        """分析 SQL 结构"""
        structure = {
            "statement_type": None,
            "tables": [],
            "columns": [],
            "has_where": False,
            "has_order_by": False,
            "has_group_by": False,
            "has_limit": False,
        }
        
        sql_str = str(parsed_statement).upper()
        
        # 确定语句类型
        if sql_str.startswith("SELECT"):
            structure["statement_type"] = "SELECT"
        elif sql_str.startswith("INSERT"):
            structure["statement_type"] = "INSERT"
        elif sql_str.startswith("UPDATE"):
            structure["statement_type"] = "UPDATE"
        elif sql_str.startswith("DELETE"):
            structure["statement_type"] = "DELETE"
        else:
            structure["statement_type"] = "UNKNOWN"
        
        # 提取表名（简单实现）
        from_match = re.search(r"FROM\s+(\w+)", sql_str, re.IGNORECASE)
        if from_match:
            structure["tables"].append(from_match.group(1))
        
        # 检查子句
        structure["has_where"] = "WHERE" in sql_str
        structure["has_order_by"] = "ORDER BY" in sql_str
        structure["has_group_by"] = "GROUP BY" in sql_str
        structure["has_limit"] = "LIMIT" in sql_str
        
        return structure

    def _fix_quotes(self, sql_str: str) -> str:
        """修复未闭合的引号"""
        result = sql_str
        
        # 修复单引号
        single_quotes = 0
        i = 0
        while i < len(result):
            if result[i] == "'" and (i == 0 or result[i-1] != "\\"):
                single_quotes += 1
            i += 1
        
        if single_quotes % 2 != 0:
            result += "'"
            self.fixes_applied.append("修复未闭合的单引号")
        
        # 修复双引号
        double_quotes = 0
        i = 0
        while i < len(result):
            if result[i] == '"' and (i == 0 or result[i-1] != "\\"):
                double_quotes += 1
            i += 1
        
        if double_quotes % 2 != 0:
            result += '"'
            self.fixes_applied.append("修复未闭合的双引号")
        
        return result

    def _fix_parentheses(self, sql_str: str) -> str:
        """修复未闭合的括号"""
        stack = []
        parentheses_map = {"(": ")", "[": "]", "{": "}"}
        
        result = list(sql_str)
        i = 0
        
        while i < len(result):
            char = result[i]
            
            # 跳过字符串内的括号
            if char in ("'", '"'):
                quote_char = char
                i += 1
                while i < len(result):
                    if result[i] == quote_char and (i == 0 or result[i-1] != "\\"):
                        break
                    i += 1
            
            if char in parentheses_map:
                stack.append(char)
            elif char in parentheses_map.values():
                if stack:
                    stack.pop()
            
            i += 1
        
        # 添加缺失的右括号
        for left_char in reversed(stack):
            result.append(parentheses_map[left_char])
            self.fixes_applied.append(f"修复未闭合的 {left_char}")
        
        return "".join(result)

    def _fix_whitespace(self, sql_str: str) -> str:
        """修复多余的空格"""
        # 移除多余的空格，但保留必要的空格
        result = re.sub(r"\s+", " ", sql_str)
        result = result.strip()
        
        if result != sql_str:
            self.fixes_applied.append("修复多余的空格")
        
        return result

    def _fix_semicolon(self, sql_str: str) -> str:
        """修复缺少的分号"""
        result = sql_str.strip()
        
        # 如果 SQL 不以分号结尾，且不是空语句，添加分号
        if result and not result.endswith(";"):
            # 检查是否是多语句（已包含分号）
            if ";" not in result:
                result += ";"
                self.fixes_applied.append("添加缺失的分号")
        
        return result

    def validate_and_repair(self, sql_str: str) -> ValidationResult:
        """
        验证并修复 SQL 语句（一站式方法）
        
        Args:
            sql_str: 要验证和修复的 SQL 语句
            
        Returns:
            ValidationResult 对象，包含：
            - is_sql_valid: SQL 查询是否有效且可以安全执行
            - issues: SQL 查询已识别问题列表（包含错误和警告）
            - suggested_fix: 如果发现问题，建议修复 SQL 查询（修复后的 SQL）
        """
        # 先检查
        check_result = self.check_sql(sql_str)
        
        # 收集所有问题（错误和警告）
        issues = []
        if check_result.get("errors"):
            issues.extend(check_result["errors"])
        if check_result.get("warnings"):
            issues.extend(check_result["warnings"])
        
        # 如果需要修复
        if not check_result["valid"]:
            repair_result = self.repair_sql(sql_str, auto_fix=True)
            # 修复后的 SQL 是否有效，需要查看修复后的检查结果
            final_valid = repair_result["check_result"]["valid"] if repair_result["check_result"] else False
            
            # 如果修复后仍然有问题，添加修复后的检查结果中的问题
            if repair_result["check_result"]:
                if repair_result["check_result"].get("errors"):
                    issues.extend(repair_result["check_result"]["errors"])
                if repair_result["check_result"].get("warnings"):
                    issues.extend(repair_result["check_result"]["warnings"])
            
            # 修复后的 SQL 作为建议的修复
            suggested_fix = repair_result["repaired"]
            
            return ValidationResult(
                is_sql_valid=final_valid,
                issues=issues,
                suggested_fix=suggested_fix,
            )
        else:
            # 原始 SQL 就有效，不需要修复
            return ValidationResult(
                is_sql_valid=True,
                issues=issues,
                suggested_fix=sql_str,  # 原始 SQL 就是有效的，所以建议使用原始 SQL
            )

