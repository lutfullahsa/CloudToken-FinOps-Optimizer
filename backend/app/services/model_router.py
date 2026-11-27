import re
from typing import Any

from pydantic import BaseModel


MODEL_PRICING_PER_1M_TOKENS: dict[str, dict[str, float]] = {
    "gpt-4o": {"input": 2.50, "output": 10.00},
    "gpt-4o-mini": {"input": 0.15, "output": 0.60},
    "gemini-2.5-pro": {"input": 1.25, "output": 10.00},
    "gemini-2.5-flash": {"input": 0.30, "output": 2.50},
    "claude-3-5-sonnet": {"input": 3.00, "output": 15.00},
    "claude-3-haiku": {"input": 0.25, "output": 1.25},
}

DEFAULT_FALLBACK_PRICING: dict[str, float] = {"input": 1.00, "output": 3.00}

_ECONOMICAL_MODEL_BY_FLAGSHIP = {
    "gpt-4o": "gpt-4o-mini",
    "gemini-2.5-pro": "gemini-2.5-flash",
    "claude-3-5-sonnet": "claude-3-haiku",
}

_COMPLEXITY_PATTERNS = (
    r"\b(?:architecture|architect|distributed|microservices?)\b",
    r"\b(?:algorithm|optimi[sz]e|performance|scalab(?:le|ility))\b",
    r"\b(?:debug|refactor|implement|write code|code review)\b",
    r"\b(?:reason|analy[sz]e|trade-?offs?|step by step|prove)\b",
    r"\b(?:security|concurren(?:cy|t)|transaction|migration)\b",
    r"(?:mimari|dağıtık|algoritma|optimizasyon|hata ayıkla|yeniden düzenle)",
    r"(?:uygulama geliştir|kod yaz|analiz et|muhakeme|eşzamanlılık|güvenlik)",
)

_SIMPLE_PATTERNS = (
    r"\b(?:summari[sz]e|classif(?:y|ication)|categorize|format as json)\b",
    r"\b(?:extract|translate|rewrite|list|short answer|yes or no)\b",
    r"(?:özetle|sınıflandır|json(?: formatında)?|çevir|listele|kısa cevap)",
)


class RoutingDecision(BaseModel):
    original_model: str
    recommended_model: str
    complexity_score: float
    cache_hit: bool
    fallback_required: bool
    pinned: bool
    original_cost_usd: float
    projected_cost_usd: float
    estimated_savings_usd: float
    rule_code: str | None
    rule_params: dict[str, Any]


class SmartModelRouter:
    @staticmethod
    def _calculate_complexity(prompt: str, prompt_tokens: int) -> float:
        normalized_prompt = prompt.casefold()
        score = 0.28

        prompt_length = len(prompt)
        if prompt_length > 1200:
            score += 0.18
        elif prompt_length > 500:
            score += 0.12
        elif prompt_length > 200:
            score += 0.07
        elif prompt_length < 80:
            score -= 0.08

        if prompt_tokens > 600:
            score += 0.10
        elif prompt_tokens > 250:
            score += 0.05
        elif prompt_tokens < 20:
            score -= 0.04

        score += 0.12 * sum(
            bool(re.search(pattern, normalized_prompt))
            for pattern in _COMPLEXITY_PATTERNS
        )
        score -= 0.20 * sum(
            bool(re.search(pattern, normalized_prompt))
            for pattern in _SIMPLE_PATTERNS
        )
        return round(min(1.0, max(0.0, score)), 2)

    @staticmethod
    def _calculate_cost(model: str, prompt_tokens: int, completion_tokens: int) -> float:
        if prompt_tokens < 0 or completion_tokens < 0:
            raise ValueError("Token counts must be non-negative.")

        # Bilinmeyen / özel fine-tuned modellerde akışı kesmemek için muhafazakâr varsayılan tarife
        pricing = MODEL_PRICING_PER_1M_TOKENS.get(model, DEFAULT_FALLBACK_PRICING)
        return (
            prompt_tokens * pricing["input"]
            + completion_tokens * pricing["output"]
        ) / 1_000_000

    def evaluate_and_route(
        self,
        prompt: str,
        current_model: str,
        prompt_tokens: int,
        completion_tokens: int,
        pin_model: bool = False,
        similarity_score: float = 0.0,
    ) -> RoutingDecision:
        original_cost = self._calculate_cost(
            current_model, prompt_tokens, completion_tokens
        )

        if pin_model:
            complexity_score = self._calculate_complexity(prompt, prompt_tokens)
            return RoutingDecision(
                original_model=current_model,
                recommended_model=current_model,
                complexity_score=complexity_score,
                cache_hit=False,
                fallback_required=False,
                pinned=True,
                original_cost_usd=original_cost,
                projected_cost_usd=original_cost,
                estimated_savings_usd=0.0,
                rule_code=None,
                rule_params={},
            )

        if similarity_score >= 0.92:
            # Semantik önbellek isabeti: Çağrı yapılmadığı için yeni maliyet 0.0, kurtarılan tutar original_cost
            return RoutingDecision(
                original_model=current_model,
                recommended_model=current_model,
                complexity_score=0.0,
                cache_hit=True,
                fallback_required=False,
                pinned=False,
                original_cost_usd=original_cost,
                projected_cost_usd=0.0,
                estimated_savings_usd=original_cost,
                rule_code="SEMANTIC_CACHE_HIT",
                rule_params={"saved_usd": round(original_cost, 6)},
            )

        complexity_score = self._calculate_complexity(prompt, prompt_tokens)
        recommended_model = current_model
        rule_code: str | None = None
        rule_params: dict[str, Any] = {}
        fallback_required = 0.45 <= complexity_score <= 0.60

        if complexity_score < 0.45 and current_model in _ECONOMICAL_MODEL_BY_FLAGSHIP:
            recommended_model = _ECONOMICAL_MODEL_BY_FLAGSHIP[current_model]
            projected_cost = self._calculate_cost(
                recommended_model, prompt_tokens, completion_tokens
            )
            estimated_savings = original_cost - projected_cost
            rule_code = "OVERKILL_LLM_MODEL"
            rule_params = {
                "old_model": current_model,
                "new_model": recommended_model,
                "saved_usd": round(estimated_savings, 6),
            }
        else:
            projected_cost = original_cost
            estimated_savings = 0.0

        return RoutingDecision(
            original_model=current_model,
            recommended_model=recommended_model,
            complexity_score=complexity_score,
            cache_hit=False,
            fallback_required=fallback_required,
            pinned=False,
            original_cost_usd=original_cost,
            projected_cost_usd=projected_cost,
            estimated_savings_usd=estimated_savings,
            rule_code=rule_code,
            rule_params=rule_params,
        )
