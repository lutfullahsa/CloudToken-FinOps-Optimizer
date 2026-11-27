from fastapi import APIRouter

from backend.app.api.v1.schemas import (
    LLMRouteRequest,
    LLMRouteResponse,
    LocalizedIssue,
    SQLAnalyzeRequest,
    SQLAnalyzeResponse,
)
from backend.app.core.i18n import render_rule_message
from backend.app.services.ast_optimizer import SQLASTOptimizer
from backend.app.services.model_router import SmartModelRouter


router = APIRouter(prefix="/api/v1", tags=["FinOps Optimizer"])


@router.post("/analyze/sql", response_model=SQLAnalyzeResponse)
def analyze_sql(request: SQLAnalyzeRequest) -> SQLAnalyzeResponse:
    optimizer = SQLASTOptimizer(dialect=request.dialect)
    result = optimizer.analyze_and_optimize(
        raw_sql=request.raw_sql,
        table_schemas=request.table_schemas,
        partition_columns=request.partition_columns,
    )

    original_cost = request.bytes_scanned / (1024**4) * request.unit_cost_per_tb
    projected_cost = original_cost * (1 - result.estimated_byte_reduction_ratio)
    localized_issues = []
    for issue in result.issues:
        message = render_rule_message(
            issue.rule_code, issue.params, lang=request.language
        )
        localized_issues.append(
            LocalizedIssue(
                rule_code=issue.rule_code,
                severity=issue.severity,
                title=message["title"],
                description=message["description"],
            )
        )

    return SQLAnalyzeResponse(
        original_sql=result.original_sql,
        optimized_sql=result.optimized_sql,
        masked_sql=result.masked_sql,
        fingerprint=result.fingerprint,
        ast_equivalence_verified=result.ast_equivalence_verified,
        estimated_byte_reduction_ratio=result.estimated_byte_reduction_ratio,
        original_cost_usd=original_cost,
        projected_cost_usd=projected_cost,
        estimated_savings_usd=original_cost - projected_cost,
        issues=localized_issues,
    )


@router.post("/route/llm", response_model=LLMRouteResponse)
def route_llm(request: LLMRouteRequest) -> LLMRouteResponse:
    decision = SmartModelRouter().evaluate_and_route(
        prompt=request.prompt,
        current_model=request.current_model,
        prompt_tokens=request.prompt_tokens,
        completion_tokens=request.completion_tokens,
        pin_model=request.pin_model,
        similarity_score=request.similarity_score,
    )
    localized_message = (
        render_rule_message(
            decision.rule_code, decision.rule_params, lang=request.language
        )
        if decision.rule_code
        else None
    )
    return LLMRouteResponse(
        decision=decision,
        localized_message=localized_message,
    )