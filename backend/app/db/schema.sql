-- Gerekli eklentiler
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- 1. Kiracılar (Müşteri Şirketler)
CREATE TABLE tenants (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_name VARCHAR(255) NOT NULL,
    slug VARCHAR(100) UNIQUE NOT NULL,
    plan_tier VARCHAR(50) NOT NULL DEFAULT 'starter' CHECK (plan_tier IN ('starter', 'growth', 'enterprise')),
    preferred_language VARCHAR(5) NOT NULL DEFAULT 'tr' CHECK (preferred_language IN ('tr', 'en')),
    currency VARCHAR(3) NOT NULL DEFAULT 'USD',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. Bağlı Veri Kaynakları ve AI Sağlayıcı Projeleri
CREATE TABLE cloud_projects (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    project_name VARCHAR(255) NOT NULL,
    provider_type VARCHAR(50) NOT NULL CHECK (provider_type IN ('bigquery', 'postgresql', 'vertex_ai', 'openai')),
    external_project_id VARCHAR(255) NOT NULL,
    region VARCHAR(100) DEFAULT 'europe-west1',
    unit_cost_per_tb NUMERIC(10, 4) NOT NULL DEFAULT 6.2500,
    credentials_secret_ref VARCHAR(255),
    last_synced_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_tenant_provider_project UNIQUE (tenant_id, provider_type, external_project_id)
);

CREATE INDEX idx_cloud_projects_tenant_id ON cloud_projects (tenant_id);

-- 3. Ham Sorgu ve LLM Maliyet Logları (FOCUS & Zero-Trust Uyumlu)
CREATE TABLE workload_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    project_id UUID NOT NULL REFERENCES cloud_projects(id) ON DELETE CASCADE,
    workload_type VARCHAR(20) NOT NULL CHECK (workload_type IN ('sql_query', 'llm_call')),
    external_job_id VARCHAR(255) NOT NULL,
    department_tag VARCHAR(100),
    user_or_agent_email VARCHAR(255),
    execution_duration_ms BIGINT,
    executed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    -- Güvenlik ve Pareto 80/20 Önceliklendirme
    pii_masked BOOLEAN NOT NULL DEFAULT TRUE,
    is_pareto_priority BOOLEAN NOT NULL DEFAULT FALSE,

    -- SQL Metrikleri (64-bit BIGINT)
    raw_sql TEXT,
    sql_fingerprint VARCHAR(64),
    total_bytes_processed BIGINT NOT NULL DEFAULT 0,
    total_bytes_billed BIGINT NOT NULL DEFAULT 0,
    total_slot_ms BIGINT NOT NULL DEFAULT 0,

    -- LLM ve Model Router Metrikleri
    model_name VARCHAR(100),
    prompt_tokens INT NOT NULL DEFAULT 0,
    completion_tokens INT NOT NULL DEFAULT 0,
    task_complexity_score NUMERIC(3, 2),
    cache_hit BOOLEAN NOT NULL DEFAULT FALSE,
    fallback_triggered BOOLEAN NOT NULL DEFAULT FALSE,

    -- Maliyet
    estimated_cost_usd NUMERIC(12, 6) NOT NULL DEFAULT 0.000000,
    is_analyzed BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT uq_project_external_job UNIQUE (project_id, external_job_id)
);

CREATE INDEX idx_workload_logs_tenant_id ON workload_logs (tenant_id);
CREATE INDEX idx_workload_logs_tenant_date ON workload_logs (tenant_id, executed_at DESC);
CREATE INDEX idx_workload_logs_fingerprint ON workload_logs (tenant_id, sql_fingerprint);
CREATE INDEX idx_workload_logs_pareto ON workload_logs (tenant_id, is_pareto_priority) WHERE is_pareto_priority = TRUE;

-- 4. Optimizasyon Önerileri ve Finansal Kanıt Tablosu
CREATE TABLE optimization_recommendations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    workload_log_id UUID NOT NULL REFERENCES workload_logs(id) ON DELETE CASCADE,

    rule_code VARCHAR(100) NOT NULL,
    rule_params JSONB NOT NULL DEFAULT '{}'::jsonb,
    anti_patterns JSONB NOT NULL DEFAULT '[]'::jsonb,

    optimized_sql TEXT,
    recommended_model VARCHAR(100),
    github_pr_url TEXT,

    original_cost_usd NUMERIC(12, 6) NOT NULL,
    projected_cost_usd NUMERIC(12, 6) NOT NULL,
    estimated_savings_usd NUMERIC(12, 6) GENERATED ALWAYS AS (original_cost_usd - projected_cost_usd) STORED,
    verified_realized_savings_usd NUMERIC(12, 6) NOT NULL DEFAULT 0.000000,
    savings_percentage NUMERIC(5, 2),

    status VARCHAR(30) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'applied', 'dismissed', 'verified')),
    ast_equivalence_verified BOOLEAN NOT NULL DEFAULT FALSE,
    applied_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_recommendations_tenant_id ON optimization_recommendations (tenant_id);
CREATE INDEX idx_recommendations_tenant_status ON optimization_recommendations (tenant_id, status);

-- 5. Aylık Özet FinOps Raporlama Tablosu
CREATE TABLE monthly_finops_summaries (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    summary_month DATE NOT NULL,
    total_sql_spend_usd NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    total_llm_spend_usd NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    realized_savings_usd NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    potential_savings_usd NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    optimized_query_count INT NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_tenant_summary_month UNIQUE (tenant_id, summary_month)
);

CREATE INDEX idx_monthly_summaries_tenant_id ON monthly_finops_summaries (tenant_id);

-- Multi-Tenant İzolasyonu için Row-Level Security (RLS)
ALTER TABLE cloud_projects ENABLE ROW LEVEL SECURITY;
ALTER TABLE workload_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE optimization_recommendations ENABLE ROW LEVEL SECURITY;
ALTER TABLE monthly_finops_summaries ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation_projects ON cloud_projects
    USING (tenant_id = current_setting('app.current_tenant_id', TRUE)::UUID);

CREATE POLICY tenant_isolation_logs ON workload_logs
    USING (tenant_id = current_setting('app.current_tenant_id', TRUE)::UUID);

CREATE POLICY tenant_isolation_recommendations ON optimization_recommendations
    USING (tenant_id = current_setting('app.current_tenant_id', TRUE)::UUID);

CREATE POLICY tenant_isolation_summaries ON monthly_finops_summaries
    USING (tenant_id = current_setting('app.current_tenant_id', TRUE)::UUID);
