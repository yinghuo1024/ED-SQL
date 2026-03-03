"""
    NL2SQL Graph State
"""
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field

from langgraph.graph import MessagesState

from src.core.enums import TokenRole

class Usage(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0

class Token(BaseModel):
    text: str = Field(description="分词文本")
    role: TokenRole = Field(description="分词角色")
    weight: float = Field(description="分词权重")

class SimpleToken(BaseModel):
    text: str = Field(description="分词文本", alias="token")
    role: str = Field(description="分词角色：key | condition | auxiliary")

class Tokens(BaseModel):
    """
    分词列表
    """
    tokens: List[Token] = Field(description="分词列表")

class RewriteAndTokeizeResult(BaseModel):
    rewritten_query: str = Field(..., description="重写后的查询")
    tokens: List[SimpleToken] = Field(default_factory=list, description="分词结果")

class ValidationResult(BaseModel):
    """
    验证结果
    """
    is_sql_valid: bool = Field(description="SQL查询是否有效且可以安全执行")
    issues: List[str] = Field(default_factory=list, description="SQL查询已识别问题列表")
    suggested_fix: str = Field(default="", description="如果发现问题，建议修复 SQL 查询")


class ExecutionResult(BaseModel):
    """
    sql执行结果
    """
    success: bool
    data: Optional[List[Dict[str, Any]]] = None  # 执行结果
    error: Optional[str] = None


class ValueVerificationResult(BaseModel):
    """
    列值验证结果
    """
    table_name: str = Field(description="表名")
    column_name: str = Field(description="列名")
    search_values: List[str] = Field(description="待验证的值列表")
    found_values: List[str] = Field(default_factory=list, description="在列中找到的值")
    missing_values: List[str] = Field(default_factory=list, description="在列中未找到的值")
    similar_values: Dict[str, List[str]] = Field(
        default_factory=dict, 
        description="未找到的值的相似值映射，如 {'北京': ['北京市', '北京区']}"
    )
    sample_values: List[str] = Field(default_factory=list, description="该列的样本值（用于参考）")


class ClarificationResult(BaseModel):
    """查询澄清分析结果"""
    action: str = Field(description="proceed: 查询足够明确，可以进行SQL生成; clarify: 查询需要澄清")
    clarified_query: str = Field(default="", description="改写后的查询（action=proceed 时使用）")
    clarification_message: str = Field(default="", description="需要向用户提出的澄清问题（action=clarify 时使用）")


class NL2SQLResult(BaseModel):
    """
        nl2sql结果
    """
    success: bool = Field(description="nl2sql是否成功")
    sql: List[str] = Field(default_factory=list, description="nl2sql生成的SQL列表（多轮修订时按顺序）")
    tool_call_history: Optional[List[Dict[str, Any]]] = Field(default=None, description="工具调用历史")
    tool_call_count: Dict[str, int] = Field(default_factory=dict, description="工具调用次数")
    usage: Usage = Field(default_factory=Usage)
    execution_result: Optional[ExecutionResult] = Field(default=None, description="nl2sql执行结果")
    error: Optional[str] = Field(default=None, description="nl2sql错误信息")


class NL2SQLState(MessagesState):
    """
        NL2SQL 工作流状态定义
    """
    # 用户问题
    query: str  
    enable_clarification: bool = Field(default=True, description="是否启用澄清")
    clarified_query: str  # 澄清后的用户问题

    # 领域知识
    domain_knowledge: str = Field(default="", description="与问题相关的领域知识")

    # 模式链接相关
    retrieve_query: List[str]  # 模式链接检索问题列表
    tokens: List[List[Token]]  # 问题的分词结果
    pruned_tokens: List[List[Token]]  # 修剪后的分词结果
    schema_candidates: List[Dict[str, Any]]  # 模式链接候选
    M_schema_str: str  # 构建提示词
    schema_update_message: str  # 模式链接更新消息

    # SQL 相关
    revision_plan: List[str]  # 修订计划
    generated_sql: Optional[List[str]]  # 生成的 SQL
    sql_validation_result: Optional[List[ValidationResult]]  # sql 验证结果
    sql_execution_result: Optional[List[ExecutionResult]]  # sql 执行结果
    sql_summary: str  # sql 摘要

    # 列值验证
    value_verification_results: Optional[List["ValueVerificationResult"]]  # 列值验证结果列表
    pending_value_verifications: Optional[List[Dict[str, Any]]]  # 待验证的列值请求

    # 流程控制
    retry_count: Optional[int]  # 重试计数器
    success: Optional[bool]  # 流程是否成功完成
    error: Optional[str]  # 错误信息
    
    # 工具调用统计
    tool_call_history: Optional[List[Dict[str, Any]]] # 工具调用历史
    tool_call_count: Dict[str, int] = Field(default_factory=dict, description="工具调用次数")

    # 轮次追踪
    current_round: int = Field(default=0, description="当前执行轮次")

    usage: Usage = Field(default_factory=Usage)

