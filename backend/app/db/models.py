import uuid
from datetime import datetime, date
from decimal import Decimal
from typing import Optional, List
from sqlalchemy import (
    String, UUID, ForeignKey, DateTime, Boolean, Numeric, 
    Text, Date, BigInteger, Integer, Computed, Index, UniqueConstraint, func
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncAttrs
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(AsyncAttrs, DeclarativeBase):
    pass


class Tenant(Base):
    __tablename__ = "tenants"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    company_name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    plan_tier: Mapped[str] = mapped_column(String(50), default="starter", nullable=False)
    preferred_language: Mapped[str] = mapped_column(String(5), default="tr", nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    projects: Mapped[List["CloudProject"]] = relationship(back_populates="tenant", cascade="all, delete-orphan")


class CloudProject(Base):
    __tablename__ = "cloud_projects"
    __table_args__ = (
        UniqueConstraint("tenant_id", "provider_type", "external_project_id", name="uq_tenant_provider_project"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    project_name: Mapped[str] = mapped_column(String(255), nullable=False)
    provider_type: Mapped[str] = mapped_column(String(50), nullable=False)
    external_project_id: Mapped[str] = mapped_column(String(255), nullable=False)
    region: Mapped[Optional[str]] = mapped_column(String(100), default="europe-west1")
    unit_cost_per_tb: Mapped[Decimal] = mapped_column(Numeric(10, 4), default=Decimal("6.2500"))
    credentials_secret_ref: Mapped[Optional[str]] = mapped_column(String(255))
    last_synced_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    tenant: Mapped["Tenant"] = relationship(back_populates="projects")
    workload_logs: Mapped[List["WorkloadLog"]] = relationship(back_populates="project", cascade="all, delete-orphan")


class WorkloadLog(Base):
    __tablename__ = "workload_logs"
    __table_args__ = (
        UniqueConstraint("project_id", "external_job_id", name="uq_project_external_job"),
        Index("idx_workload_logs_tenant_date", "tenant_id", "executed_at"),
        Index("idx_workload_logs_fingerprint", "tenant_id", "sql_fingerprint"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cloud_projects.id", ondelete="CASCADE"), nullable=False)
    workload_type: Mapped[str] = mapped_column(String(20), nullable=False)  # 'sql_query', 'llm_call'
    external_job_id: Mapped[str] = mapped_column(String(255), nullable=False)
    department_tag: Mapped[Optional[str]] = mapped_column(String(100))
    user_or_agent_email: Mapped[Optional[str]] = mapped_column(String(255))
    execution_duration_ms: Mapped[Optional[int]] = mapped_column(BigInteger)
    executed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Güvenlik ve Önceliklendirme
    pii_masked: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_pareto_priority: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # SQL Metrikleri (64-bit BigInteger zorunlu)
    raw_sql: Mapped[Optional[str]] = mapped_column(Text)
    sql_fingerprint: Mapped[Optional[str]] = mapped_column(String(64))
    total_bytes_processed: Mapped[int] = mapped_column(BigInteger, default=0)
    total_bytes_billed: Mapped[int] = mapped_column(BigInteger, default=0)
    total_slot_ms: Mapped[int] = mapped_column(BigInteger, default=0)

    # LLM ve Router Metrikleri
    model_name: Mapped[Optional[str]] = mapped_column(String(100))
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0)
    task_complexity_score: Mapped[Optional[Decimal]] = mapped_column(Numeric(3, 2))
    cache_hit: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    fallback_triggered: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Maliyet
    estimated_cost_usd: Mapped[Decimal] = mapped_column(Numeric(12, 6), default=Decimal("0.000000"), nullable=False)
    is_analyzed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    project: Mapped["CloudProject"] = relationship(back_populates="workload_logs")
    recommendations: Mapped[List["OptimizationRecommendation"]] = relationship(back_populates="workload_log", cascade="all, delete-orphan")


class OptimizationRecommendation(Base):
    __tablename__ = "optimization_recommendations"
    __table_args__ = (
        Index("idx_recommendations_tenant_status", "tenant_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    workload_log_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workload_logs.id", ondelete="CASCADE"), nullable=False)
    
    rule_code: Mapped[str] = mapped_column(String(100), nullable=False)
    rule_params: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    anti_patterns: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    
    optimized_sql: Mapped[Optional[str]] = mapped_column(Text)
    recommended_model: Mapped[Optional[str]] = mapped_column(String(100))
    github_pr_url: Mapped[Optional[str]] = mapped_column(Text)

    original_cost_usd: Mapped[Decimal] = mapped_column(Numeric(12, 6), nullable=False)
    projected_cost_usd: Mapped[Decimal] = mapped_column(Numeric(12, 6), nullable=False)
    estimated_savings_usd: Mapped[Decimal] = mapped_column(
        Numeric(12, 6),
        Computed("original_cost_usd - projected_cost_usd", persisted=True)
    )
    verified_realized_savings_usd: Mapped[Decimal] = mapped_column(Numeric(12, 6), default=Decimal("0.000000"), nullable=False)
    savings_percentage: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2))

    status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False)
    ast_equivalence_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    applied_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    workload_log: Mapped["WorkloadLog"] = relationship(back_populates="recommendations")


class MonthlyFinopsSummary(Base):
    __tablename__ = "monthly_finops_summaries"
    __table_args__ = (
        UniqueConstraint("tenant_id", "summary_month", name="uq_tenant_summary_month"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    summary_month: Mapped[date] = mapped_column(Date, nullable=False)
    total_sql_spend_usd: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"), nullable=False)
    total_llm_spend_usd: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"), nullable=False)
    realized_savings_usd: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"), nullable=False)
    potential_savings_usd: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"), nullable=False)
    optimized_query_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
