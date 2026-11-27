import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))
import json
import socket
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import streamlit as st

from backend.app.core.i18n import render_rule_message
from backend.app.services.ast_optimizer import SQLASTOptimizer
from backend.app.services.model_router import SmartModelRouter


API_BASE_URL = "http://localhost:8000/api/v1"
BYTES_PER_GB = 1024**3
BYTES_PER_TB = 1024**4

SQL_EXAMPLES = {
    "large": (
        "SELECT * FROM analytics.events "
        "WHERE event_type = 'purchase' AND user_id > 1000;"
    ),
    "cross": (
        "WITH unused_cte AS (SELECT temp_col FROM temp_table) "
        "SELECT a.id, b.name FROM table1 AS a CROSS JOIN table2 AS b;"
    ),
}
SQL_EXAMPLE_SCHEMAS = {
    "events": [
        "event_id",
        "event_type",
        "user_id",
        "event_date",
        "created_at",
    ]
}
SQL_EXAMPLE_PARTITIONS = {"events": "event_date"}

PROMPT_EXAMPLES = {
    "simple": "Summarize this short text in three bullet points.",
    "complex": (
        "Design a distributed system architecture. Analyze concurrency, "
        "security, scalability, and performance trade-offs."
    ),
}

TEXT = {
    "tr": {
        "page_title": "CloudToken FinOps Optimizer",
        "subtitle": "Bulut SQL ve LLM maliyetlerinizi akıllıca optimize edin.",
        "language": "Dil / Language",
        "api_url": "API bağlantı adresi",
        "api_help": "API kullanılamıyorsa yerel demo motorlarına otomatik geçilir.",
        "mode": "Çalışma modu",
        "mode_auto": "Otomatik: API → Yerel Demo",
        "monthly_savings": "Aylık Potansiyel Tasarruf ($)",
        "optimized_workloads": "Optimize Edilen İş Yükü",
        "average_reduction": "Ortalama Maliyet Düşüşü (%)",
        "kpi_help": "Bu oturumda analiz edilen iş yüklerinin toplamı.",
        "sql_tab": "SQL AST Maliyet Analizi ve Yeniden Yazım",
        "router_tab": "Akıllı LLM Model Yönlendirici",
        "scenario": "Hazır SQL senaryosu",
        "custom_sql": "Serbest SQL",
        "large_sql": "Büyük Veri SELECT * + Eksik Partition Filtresi",
        "cross_sql": "Gereksiz CROSS JOIN + Kullanılmayan CTE",
        "sql_label": "Analiz edilecek SQL",
        "sql_help": "SQL hassas verileri sonuçta maskelenir.",
        "dialect": "SQL diyalekti",
        "scan_size": "Taranan veri boyutu (GB)",
        "unit_cost": "TB başına maliyet ($)",
        "analyze_sql": "Analiz Et ve Optimize Et",
        "original_cost": "Orijinal Maliyet ($)",
        "new_cost": "Yeni Maliyet ($)",
        "net_savings": "Net Tasarruf ($)",
        "original_sql": "Orijinal SQL (PII Maskeli)",
        "optimized_sql": "Optimize Edilmiş SQL",
        "issues": "Tespit edilen anti-pattern'ler",
        "no_issues": "Bu sorguda bilinen bir anti-pattern tespit edilmedi.",
        "parse_warning": "SQL ayrıştırılamadı; özgün sorgu korundu ve optimizasyon uygulanmadı.",
        "equivalence": "AST eşdeğerliği doğrulandı.",
        "not_equivalent": "AST eşdeğerliği doğrulanamadı; sonucu gözden geçirin.",
        "scenario_prompt": "Hazır prompt örneği",
        "simple_prompt": "Basit Özetleme / JSON",
        "complex_prompt": "Karmaşık Dağıtık Sistem Mimarisi",
        "custom_prompt": "Serbest prompt",
        "prompt_label": "Modelin değerlendireceği prompt",
        "current_model": "Mevcut model",
        "input_tokens": "Giriş token sayısı",
        "output_tokens": "Çıkış token sayısı",
        "similarity": "Semantik Önbellek benzerlik skoru",
        "similarity_help": "0.92 ve üzeri skor semantik önbellek isabeti sayılır.",
        "pin": "Modeli Sabitle (pin_model)",
        "route": "Maliyet ve Yönlendirme Analizi",
        "recommended": "Önerilen model",
        "complexity": "Karmaşıklık skoru",
        "route_cost": "Tahmini maliyet karşılaştırması",
        "before": "Mevcut model maliyeti",
        "after": "Yönlendirme sonrası maliyet",
        "savings": "Tahmini tasarruf",
        "finops_advice": "FinOps önerisi",
        "pinned_message": "Model sabitlendi; yönlendirme yapılmadı.",
        "no_rule_message": "Mevcut model bu prompt için uygun görünüyor.",
        "api_fallback": "API sunucusuna ulaşılamadı. Yerel demo motorları kullanılıyor.",
        "api_success": "API sunucusu kullanılıyor.",
        "api_error": "API isteği başarısız oldu",
        "empty_sql": "Lütfen analiz etmek için bir SQL sorgusu girin.",
        "empty_prompt": "Lütfen analiz etmek için bir prompt girin.",
        "success_count": "Analiz edilen toplam iş yükü.",
    },
    "en": {
        "page_title": "CloudToken FinOps Optimizer",
        "subtitle": "Intelligently optimize your cloud SQL and LLM costs.",
        "language": "Language / Dil",
        "api_url": "API connection URL",
        "api_help": "Automatically switches to local demo engines when the API is unavailable.",
        "mode": "Runtime mode",
        "mode_auto": "Automatic: API → Standalone Demo",
        "monthly_savings": "Monthly Potential Savings ($)",
        "optimized_workloads": "Optimized Workloads",
        "average_reduction": "Average Cost Reduction (%)",
        "kpi_help": "Aggregate of workloads analyzed in this session.",
        "sql_tab": "SQL AST Cost Analysis & Rewrite",
        "router_tab": "Smart LLM Model Router",
        "scenario": "SQL example scenario",
        "custom_sql": "Custom SQL",
        "large_sql": "Large SELECT * + Missing Partition Filter",
        "cross_sql": "Unnecessary CROSS JOIN + Unused CTE",
        "sql_label": "SQL to analyze",
        "sql_help": "Sensitive SQL values are masked in the result.",
        "dialect": "SQL dialect",
        "scan_size": "Data scanned (GB)",
        "unit_cost": "Cost per TB ($)",
        "analyze_sql": "Analyze and Optimize",
        "original_cost": "Original Cost ($)",
        "new_cost": "New Cost ($)",
        "net_savings": "Net Savings ($)",
        "original_sql": "Original SQL (PII Masked)",
        "optimized_sql": "Optimized SQL",
        "issues": "Detected anti-patterns",
        "no_issues": "No known anti-patterns were detected in this query.",
        "parse_warning": "Could not parse SQL; the original query was preserved without optimization.",
        "equivalence": "AST equivalence verified.",
        "not_equivalent": "AST equivalence could not be verified; review the result.",
        "scenario_prompt": "Prompt example",
        "simple_prompt": "Simple Summarization / JSON",
        "complex_prompt": "Complex Distributed System Architecture",
        "custom_prompt": "Custom prompt",
        "prompt_label": "Prompt to evaluate",
        "current_model": "Current model",
        "input_tokens": "Input tokens",
        "output_tokens": "Output tokens",
        "similarity": "Semantic Cache Similarity Score",
        "similarity_help": "A score of 0.92 or higher counts as a semantic cache hit.",
        "pin": "Pin Model (pin_model)",
        "route": "Analyze Cost and Routing",
        "recommended": "Recommended model",
        "complexity": "Complexity score",
        "route_cost": "Estimated cost comparison",
        "before": "Current model cost",
        "after": "Cost after routing",
        "savings": "Estimated savings",
        "finops_advice": "FinOps recommendation",
        "pinned_message": "The model is pinned; no routing was performed.",
        "no_rule_message": "The current model appears suitable for this prompt.",
        "api_fallback": "Could not reach the API server. Local demo engines are being used.",
        "api_success": "Using the API server.",
        "api_error": "API request failed",
        "empty_sql": "Enter a SQL query to analyze.",
        "empty_prompt": "Enter a prompt to analyze.",
        "success_count": "Total workloads analyzed.",
    },
}

RULE_TITLES = {
    "tr": {
        "SELECT_STAR": "Gereksiz SELECT * Kullanımı",
        "MISSING_PARTITION_FILTER": "Eksik Partition Filtresi",
        "UNNECESSARY_CROSS_JOIN": "Gereksiz CROSS JOIN",
        "REDUNDANT_CTE": "Kullanılmayan CTE",
        "OVERKILL_LLM_MODEL": "Gereğinden Güçlü Model",
        "SEMANTIC_CACHE_HIT": "Semantik Önbellek İsabeti",
    },
    "en": {
        "SELECT_STAR": "Unnecessary SELECT *",
        "MISSING_PARTITION_FILTER": "Missing Partition Filter",
        "UNNECESSARY_CROSS_JOIN": "Unnecessary CROSS JOIN",
        "REDUNDANT_CTE": "Unused CTE",
        "OVERKILL_LLM_MODEL": "Overpowered Model",
        "SEMANTIC_CACHE_HIT": "Semantic Cache Hit",
    },
}


def _load_sql_example() -> None:
    scenario = st.session_state.get("sql_scenario", "large")
    st.session_state["sql_text"] = SQL_EXAMPLES.get(scenario, "")


def _load_prompt_example() -> None:
    example = st.session_state.get("prompt_example", "simple")
    st.session_state["prompt_text"] = PROMPT_EXAMPLES.get(example, "")


class APIResponseError(Exception):
    pass


def _post_json(api_base_url: str, endpoint: str, payload: dict[str, Any]) -> dict[str, Any] | None:
    try:
        request = Request(
            f"{api_base_url.rstrip('/')}/{endpoint.lstrip('/')}",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=2.5) as response:
            result = json.loads(response.read().decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise APIResponseError("The API returned invalid JSON.") from exc
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise APIResponseError(f"HTTP {exc.code}: {detail or exc.reason}") from exc
    except ValueError as exc:
        raise APIResponseError(str(exc)) from exc
    except (URLError, TimeoutError, socket.timeout, ConnectionError, OSError):
        return None

    if not isinstance(result, dict):
        raise APIResponseError("The API returned an unexpected response.")
    return result


def _track_workload(savings: float, original_cost: float) -> None:
    st.session_state.workload_count += 1
    st.session_state.session_savings += savings
    reduction = savings / original_cost * 100 if original_cost > 0 else 0.0
    st.session_state.reductions.append(reduction)


def _localized_rule_title(rule_code: str, message: dict[str, str], language: str) -> str:
    if message["title"] == rule_code:
        return RULE_TITLES[language].get(rule_code, rule_code)
    return message["title"]


def _render_kpis(labels: dict[str, str], placeholders: list[Any]) -> None:
    average_reduction = (
        sum(st.session_state.reductions) / len(st.session_state.reductions)
        if st.session_state.reductions
        else 0.0
    )
    placeholders[0].metric(
        labels["monthly_savings"],
        f"${st.session_state.session_savings:,.2f}",
        help=labels["kpi_help"],
    )
    placeholders[1].metric(
        labels["optimized_workloads"],
        st.session_state.workload_count,
        help=labels["kpi_help"],
    )
    placeholders[2].metric(
        labels["average_reduction"], f"{average_reduction:.1f}%"
    )


def _display_sql_result(
    result: dict[str, Any], labels: dict[str, str], language: str
) -> None:
    cost_columns = st.columns(3)
    cost_columns[0].metric(labels["original_cost"], f"${result['original_cost_usd']:.4f}")
    cost_columns[1].metric(labels["new_cost"], f"${result['projected_cost_usd']:.4f}")
    cost_columns[2].metric(labels["net_savings"], f"${result['estimated_savings_usd']:.4f}")

    sql_columns = st.columns(2)
    sql_columns[0].markdown(f"**{labels['original_sql']}**")
    sql_columns[0].code(result["masked_sql"], language="sql")
    sql_columns[1].markdown(f"**{labels['optimized_sql']}**")
    sql_columns[1].code(result["optimized_sql"], language="sql")

    if not result["ast_equivalence_verified"]:
        st.warning(labels["not_equivalent"])
    else:
        st.success(labels["equivalence"])
    if result.get("issues"):
        st.markdown(f"#### {labels['issues']}")
        for issue in result["issues"]:
            if "title" in issue and "description" in issue:
                title = issue["title"]
                description = issue["description"]
            else:
                message = render_rule_message(
                    issue["rule_code"], issue.get("params", {}), language
                )
                title = _localized_rule_title(issue["rule_code"], message, language)
                description = message["description"]
            with st.container(border=True):
                st.markdown(f"**{title}** · `{issue['severity']}`")
                st.write(description)
    elif result["ast_equivalence_verified"]:
        st.success(labels["no_issues"])
    else:
        st.warning(labels["parse_warning"])


def _display_router_result(
    decision: dict[str, Any],
    labels: dict[str, str],
    language: str,
) -> None:
    summary_columns = st.columns(2)
    summary_columns[0].metric(
        labels["recommended"], decision["recommended_model"]
    )
    summary_columns[1].metric(
        labels["complexity"], f"{decision['complexity_score']:.2f}"
    )
    st.markdown(f"#### {labels['route_cost']}")
    cost_columns = st.columns(3)
    cost_columns[0].metric(
        labels["before"], f"${decision['original_cost_usd']:.6f}"
    )
    cost_columns[1].metric(
        labels["after"], f"${decision['projected_cost_usd']:.6f}"
    )
    cost_columns[2].metric(
        labels["savings"], f"${decision['estimated_savings_usd']:.6f}"
    )

    if decision["rule_code"]:
        localized_message = render_rule_message(
            decision["rule_code"], decision["rule_params"], language
        )
        title = _localized_rule_title(
            decision["rule_code"], localized_message, language
        )
        description = localized_message["description"]
    elif decision["pinned"]:
        title, description = labels["pinned_message"], ""
    else:
        title, description = labels["no_rule_message"], ""
    with st.container(border=True):
        st.markdown(f"**{labels['finops_advice']}**")
        st.markdown(f"**{title}**")
        if description:
            st.write(description)


st.set_page_config(page_title="CloudToken FinOps Optimizer", layout="wide")

if "workload_count" not in st.session_state:
    st.session_state.workload_count = 0
    st.session_state.session_savings = 0.0
    st.session_state.reductions = []

with st.sidebar:
    language_code = st.radio(
        "Dil / Language",
        options=["tr", "en"],
        format_func=lambda value: "Türkçe" if value == "tr" else "English",
        horizontal=True,
        key="language_code",
    )
    text = TEXT[language_code]
    st.text_input(
        text["api_url"],
        value=API_BASE_URL,
        key="api_base_url",
        help=text["api_help"],
    )
    st.caption(f"{text['mode']}: {text['mode_auto']}")

st.title(text["page_title"])
st.caption(text["subtitle"])

kpi_columns = st.columns(3)
kpi_placeholders = [column.empty() for column in kpi_columns]
tabs = st.tabs([text["sql_tab"], text["router_tab"]])

with tabs[0]:
    sql_scenarios = {
        "custom": text["custom_sql"],
        "large": text["large_sql"],
        "cross": text["cross_sql"],
    }
    st.selectbox(
        text["scenario"],
        options=list(sql_scenarios),
        index=1,
        format_func=lambda value: sql_scenarios[value],
        key="sql_scenario",
        on_change=_load_sql_example,
    )
    if "sql_text" not in st.session_state:
        st.session_state.sql_text = SQL_EXAMPLES["large"]
    sql_text = st.text_area(
        text["sql_label"],
        key="sql_text",
        height=160,
        help=text["sql_help"],
    )

    sql_options = st.columns(3)
    dialect = sql_options[0].selectbox(
        text["dialect"], options=["bigquery", "postgres"]
    )
    scan_size_gb = sql_options[1].slider(
        text["scan_size"], min_value=0, max_value=10000, value=500, step=10
    )
    unit_cost = sql_options[2].number_input(
        text["unit_cost"], min_value=0.0, value=6.25, step=0.25, format="%.2f"
    )

    if st.button(text["analyze_sql"], type="primary", key="analyze_sql"):
        if not sql_text.strip():
            st.warning(text["empty_sql"])
        else:
            payload = {
                "raw_sql": sql_text,
                "dialect": dialect,
                "unit_cost_per_tb": unit_cost,
                "bytes_scanned": int(scan_size_gb * BYTES_PER_GB),
                "table_schemas": SQL_EXAMPLE_SCHEMAS
                if st.session_state.sql_scenario == "large"
                else None,
                "partition_columns": SQL_EXAMPLE_PARTITIONS
                if st.session_state.sql_scenario == "large"
                else None,
                "language": language_code,
            }
            try:
                optimizer = SQLASTOptimizer(dialect=dialect)
                optimized = optimizer.analyze_and_optimize(
                    raw_sql=sql_text,
                    table_schemas=payload["table_schemas"],
                    partition_columns=payload["partition_columns"],
                )
                result = _post_json(
                    st.session_state.api_base_url, "analyze/sql", payload
                )
                if result is None:
                    original_cost = (
                        payload["bytes_scanned"] / BYTES_PER_TB * unit_cost
                    )
                    projected_cost = original_cost * (
                        1 - optimized.estimated_byte_reduction_ratio
                    )
                    result = {
                        "masked_sql": optimized.masked_sql,
                        "optimized_sql": optimized.optimized_sql,
                        "ast_equivalence_verified": optimized.ast_equivalence_verified,
                        "estimated_savings_usd": original_cost - projected_cost,
                        "original_cost_usd": original_cost,
                        "projected_cost_usd": projected_cost,
                    }
                    st.info(text["api_fallback"])
                else:
                    st.caption(text["api_success"])
                result["issues"] = [
                    {
                        "rule_code": issue.rule_code,
                        "severity": issue.severity,
                        "params": issue.params,
                    }
                    for issue in optimized.issues
                ]
                _track_workload(
                    result["estimated_savings_usd"], result["original_cost_usd"]
                )
                st.session_state.latest_sql_result = result
            except APIResponseError as exc:
                st.error(f"{text['api_error']}: {exc}")

    if "latest_sql_result" in st.session_state:
        _display_sql_result(
            st.session_state.latest_sql_result, text, language_code
        )

with tabs[1]:
    prompt_examples = {
        "simple": text["simple_prompt"],
        "complex": text["complex_prompt"],
        "custom": text["custom_prompt"],
    }
    st.selectbox(
        text["scenario_prompt"],
        options=list(prompt_examples),
        format_func=lambda value: prompt_examples[value],
        key="prompt_example",
        on_change=_load_prompt_example,
    )
    if "prompt_text" not in st.session_state:
        st.session_state.prompt_text = PROMPT_EXAMPLES["simple"]
    prompt = st.text_area(text["prompt_label"], key="prompt_text", height=130)

    router_options = st.columns(2)
    current_model = router_options[0].selectbox(
        text["current_model"],
        options=["gpt-4o", "gemini-2.5-pro", "claude-3-5-sonnet"],
    )
    pin_model = router_options[1].checkbox(text["pin"])
    token_columns = st.columns(2)
    prompt_tokens = token_columns[0].number_input(
        text["input_tokens"], min_value=0, value=1200, step=100
    )
    completion_tokens = token_columns[1].number_input(
        text["output_tokens"], min_value=0, value=400, step=50
    )
    similarity_score = st.slider(
        text["similarity"],
        min_value=0.0,
        max_value=1.0,
        value=0.0,
        step=0.01,
        help=text["similarity_help"],
    )

    if st.button(text["route"], type="primary", key="route_model"):
        if not prompt.strip():
            st.warning(text["empty_prompt"])
        else:
            payload = {
                "prompt": prompt,
                "current_model": current_model,
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "pin_model": pin_model,
                "similarity_score": similarity_score,
                "language": language_code,
            }
            try:
                result = _post_json(
                    st.session_state.api_base_url, "route/llm", payload
                )
                if result is None:
                    decision_model = SmartModelRouter().evaluate_and_route(
                        prompt=prompt,
                        current_model=current_model,
                        prompt_tokens=prompt_tokens,
                        completion_tokens=completion_tokens,
                        pin_model=pin_model,
                        similarity_score=similarity_score,
                    )
                    decision = {
                        "original_model": decision_model.original_model,
                        "recommended_model": decision_model.recommended_model,
                        "complexity_score": decision_model.complexity_score,
                        "cache_hit": decision_model.cache_hit,
                        "fallback_required": decision_model.fallback_required,
                        "pinned": decision_model.pinned,
                        "original_cost_usd": decision_model.original_cost_usd,
                        "projected_cost_usd": decision_model.projected_cost_usd,
                        "estimated_savings_usd": decision_model.estimated_savings_usd,
                        "rule_code": decision_model.rule_code,
                        "rule_params": decision_model.rule_params,
                    }
                    st.info(text["api_fallback"])
                else:
                    decision = result["decision"]
                    st.caption(text["api_success"])
                _track_workload(
                    decision["estimated_savings_usd"],
                    decision["original_cost_usd"],
                )
                st.session_state.latest_router_result = decision
            except APIResponseError as exc:
                st.error(f"{text['api_error']}: {exc}")

    if "latest_router_result" in st.session_state:
        _display_router_result(
            st.session_state.latest_router_result,
            text,
            language_code,
        )

with st.container():
    _render_kpis(text, kpi_placeholders)