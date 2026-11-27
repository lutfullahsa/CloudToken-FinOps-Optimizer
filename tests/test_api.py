import pytest
from fastapi.testclient import TestClient

from backend.app.main import app


client = TestClient(app)


def test_health_endpoint() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.parametrize(
    ("language", "expected_title"),
    [
        ("tr", "Gereksiz SELECT * Kullanımı"),
        ("en", "SELECT_STAR"),
    ],
)
def test_sql_analysis_localizes_issues_and_calculates_costs(
    language: str, expected_title: str
) -> None:
    response = client.post(
        "/api/v1/analyze/sql",
        json={
            "raw_sql": "SELECT * FROM users",
            "table_schemas": {"users": ["id", "email"]},
            "bytes_scanned": 1024**4,
            "language": language,
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["original_cost_usd"] == pytest.approx(6.25)
    assert body["estimated_byte_reduction_ratio"] == pytest.approx(0.2)
    assert body["projected_cost_usd"] == pytest.approx(5.0)
    assert body["estimated_savings_usd"] == pytest.approx(1.25)
    assert "id" in body["optimized_sql"]
    assert "email" in body["optimized_sql"]
    issue = next(issue for issue in body["issues"] if issue["rule_code"] == "SELECT_STAR")
    assert issue["title"] == expected_title
    if language == "en":
        assert "Selecting only necessary columns" in issue["description"]
    else:
        assert "Gereksiz SELECT" in issue["title"]


def test_llm_route_endpoint_returns_decision_and_localized_message() -> None:
    response = client.post(
        "/api/v1/route/llm",
        json={
            "prompt": "Summarize this short text.",
            "current_model": "gpt-4o",
            "prompt_tokens": 30,
            "completion_tokens": 40,
            "language": "en",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["decision"]["recommended_model"] == "gpt-4o-mini"
    assert body["decision"]["rule_code"] == "OVERKILL_LLM_MODEL"
    assert body["localized_message"] is not None
    assert "gpt-4o-mini" in body["localized_message"]["description"]