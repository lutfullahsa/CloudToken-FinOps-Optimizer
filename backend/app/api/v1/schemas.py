from pydantic import BaseModel

from backend.app.services.model_router import RoutingDecision


class SQLAnalyzeRequest(BaseModel):
    raw_sql: str
    dialect: str = "bigquery"
    unit_cost_per_tb: float = 6.25
    bytes_scanned: int = 0
    table_schemas: dict[str, list[str]] | None = None
    partition_columns: dict[str, str] | None = None
    language: str = "tr"


class LocalizedIssue(BaseModel):
    rule_code: str
    severity: str
    title: str
    description: str


class SQLAnalyzeResponse(BaseModel):
    original_sql: str
    optimized_sql: str
    masked_sql: str
    fingerprint: str
    ast_equivalence_verified: bool
    estimated_byte_reduction_ratio: float
    original_cost_usd: float
    projected_cost_usd: float
    estimated_savings_usd: float
    issues: list[LocalizedIssue]


class LLMRouteRequest(BaseModel):
    prompt: str
    current_model: str
    prompt_tokens: int
    completion_tokens: int
    pin_model: bool = False
    similarity_score: float = 0.0
    language: str = "tr"


class LLMRouteResponse(BaseModel):
    decision: RoutingDecision
    localized_message: dict[str, str] | None