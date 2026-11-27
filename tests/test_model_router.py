import pytest

from backend.app.core.i18n import render_rule_message
from backend.app.services.model_router import SmartModelRouter


@pytest.mark.parametrize(
    ("current_model", "expected_model"),
    [
        ("gpt-4o", "gpt-4o-mini"),
        ("gemini-2.5-pro", "gemini-2.5-flash"),
    ],
)
def test_simple_prompt_routes_to_economical_model_with_savings(
    current_model: str, expected_model: str
) -> None:
    decision = SmartModelRouter().evaluate_and_route(
        prompt="Summarize this short text in three bullet points.",
        current_model=current_model,
        prompt_tokens=30,
        completion_tokens=40,
    )

    assert decision.recommended_model == expected_model
    assert decision.estimated_savings_usd > 0
    assert decision.original_cost_usd > decision.projected_cost_usd
    assert decision.rule_code == "OVERKILL_LLM_MODEL"


def test_complex_prompt_keeps_flagship_model() -> None:
    decision = SmartModelRouter().evaluate_and_route(
        prompt=(
            "Design a distributed system architecture. Analyze concurrency, "
            "security, scalability, and performance trade-offs."
        ),
        current_model="gpt-4o",
        prompt_tokens=120,
        completion_tokens=300,
    )

    assert decision.complexity_score > 0.60
    assert decision.recommended_model == "gpt-4o"
    assert decision.estimated_savings_usd == 0.0
    assert decision.rule_code is None


def test_pinned_model_is_not_changed() -> None:
    decision = SmartModelRouter().evaluate_and_route(
        prompt="Summarize this text.",
        current_model="gpt-4o",
        prompt_tokens=20,
        completion_tokens=30,
        pin_model=True,
    )

    assert decision.pinned is True
    assert decision.recommended_model == "gpt-4o"
    assert decision.estimated_savings_usd == 0.0
    assert decision.original_cost_usd == decision.projected_cost_usd


def test_semantic_cache_hit_captures_full_saved_cost() -> None:
    decision = SmartModelRouter().evaluate_and_route(
        prompt="Summarize this text.",
        current_model="gemini-2.5-pro",
        prompt_tokens=1000,
        completion_tokens=500,
        similarity_score=0.95,
    )

    assert decision.cache_hit is True
    assert decision.rule_code == "SEMANTIC_CACHE_HIT"
    assert decision.original_cost_usd > 0.0
    assert decision.projected_cost_usd == 0.0
    assert decision.estimated_savings_usd == decision.original_cost_usd
    assert decision.rule_params["saved_usd"] == round(decision.original_cost_usd, 6)


def test_unknown_model_uses_fallback_pricing_without_crashing() -> None:
    decision = SmartModelRouter().evaluate_and_route(
        prompt="Classify this ticket as urgent or normal.",
        current_model="custom-fine-tuned-v9",
        prompt_tokens=1000,
        completion_tokens=500,
    )

    assert decision.recommended_model == "custom-fine-tuned-v9"
    assert decision.original_cost_usd > 0.0
    assert decision.estimated_savings_usd == 0.0


@pytest.mark.parametrize(
    ("rule_code", "params", "expected_fragments"),
    [
        (
            "OVERKILL_LLM_MODEL",
            {
                "old_model": "gpt-4o",
                "new_model": "gpt-4o-mini",
                "saved_usd": 0.0123,
            },
            ("gpt-4o", "gpt-4o-mini", "0.0123"),
        ),
        ("SEMANTIC_CACHE_HIT", {"saved_usd": 0.00625}, ()),
    ],
)
@pytest.mark.parametrize("language", ["tr", "en"])
def test_router_rules_render_in_turkish_and_english(
    rule_code: str,
    params: dict[str, object],
    expected_fragments: tuple[str, ...],
    language: str,
) -> None:
    message = render_rule_message(rule_code, params, language)
    rendered = f"{message['title']} {message['description']}"

    assert rendered.strip()
    assert "{" not in rendered
    assert all(fragment in rendered for fragment in expected_fragments)
