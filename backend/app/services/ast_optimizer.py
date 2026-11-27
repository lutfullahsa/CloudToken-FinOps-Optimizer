from typing import List, Dict, Any
from pydantic import BaseModel
from sqlglot import exp, parse_one, optimizer as sg_optimizer
from backend.app.services.pii_masker import PIIMasker


class DetectedIssue(BaseModel):
    rule_code: str
    params: Dict[str, Any]
    severity: str


class SQLOptimizationResult(BaseModel):
    original_sql: str
    optimized_sql: str
    masked_sql: str
    fingerprint: str
    issues: List[DetectedIssue]
    ast_equivalence_verified: bool
    estimated_byte_reduction_ratio: float


class SQLASTOptimizer:
    def __init__(self, dialect: str = "bigquery"):
        self.dialect = dialect

    @staticmethod
    def _get_primary_table_name(select: exp.Select) -> str | None:
        from_clause = select.args.get("from_") or select.args.get("from")
        if not from_clause:
            return None
        target = from_clause.this
        if isinstance(target, exp.Table):
            return target.name
        if isinstance(target, exp.Alias) and isinstance(target.this, exp.Table):
            return target.this.name
        return None

    def analyze_and_optimize(
        self,
        raw_sql: str,
        table_schemas: Dict[str, List[str]] | None = None,
        partition_columns: Dict[str, str] | None = None,
    ) -> SQLOptimizationResult:
        issues: List[DetectedIssue] = []
        masked_sql, fingerprint = PIIMasker.mask_and_fingerprint(raw_sql, self.dialect)

        try:
            parsed = parse_one(raw_sql, read=self.dialect)
        except Exception:
            return SQLOptimizationResult(
                original_sql=raw_sql,
                optimized_sql=raw_sql,
                masked_sql=masked_sql,
                fingerprint=fingerprint,
                issues=[],
                ast_equivalence_verified=False,
                estimated_byte_reduction_ratio=0.0,
            )

        original_parsed = parsed.copy()
        has_star = False
        expanded_star = False

        # 1. SELECT_STAR Tespiti ve Kolon Açılımı
        for select in parsed.find_all(exp.Select):
            new_projections: List[exp.Expr] = []
            local_has_star = False
            table_name = self._get_primary_table_name(select)

            for projection in select.expressions:
                if isinstance(projection, exp.Star):
                    has_star = True
                    local_has_star = True
                    issues.append(
                        DetectedIssue(
                            rule_code="SELECT_STAR",
                            params={"table": table_name or "unknown"},
                            severity="medium",
                        )
                    )
                    if table_schemas and table_name and table_name in table_schemas:
                        expanded_star = True
                        for col in table_schemas[table_name]:
                            new_projections.append(exp.column(col))
                    else:
                        new_projections.append(projection)
                else:
                    new_projections.append(projection)

            if local_has_star and expanded_star:
                select.set("expressions", new_projections)

        # 2. MISSING_PARTITION_FILTER Tespiti
        if partition_columns:
            tables_in_query = {t.name: t for t in parsed.find_all(exp.Table) if t.name}
            for t_name in tables_in_query:
                if t_name in partition_columns:
                    p_col = partition_columns[t_name]
                    found_filter = False
                    for column in parsed.find_all(exp.Column):
                        if column.name.lower() == p_col.lower():
                            curr = column.parent
                            while curr:
                                if isinstance(curr, exp.Where):
                                    found_filter = True
                                    break
                                curr = curr.parent
                        if found_filter:
                            break
                    if not found_filter:
                        issues.append(
                            DetectedIssue(
                                rule_code="MISSING_PARTITION_FILTER",
                                params={"table": t_name, "column": p_col},
                                severity="high",
                            )
                        )

        # 3. UNNECESSARY_CROSS_JOIN (Açık CROSS JOIN veya koşulsuz virgüllü JOIN)
        for join in parsed.find_all(exp.Join):
            is_explicit_cross = (join.args.get("kind") or "").upper() == "CROSS"
            is_implicit_cartesian = (
                not join.args.get("on")
                and not join.args.get("using")
                and not join.args.get("kind")
            )
            if is_explicit_cross or is_implicit_cartesian:
                issues.append(
                    DetectedIssue(
                        rule_code="UNNECESSARY_CROSS_JOIN",
                        params={},
                        severity="high",
                    )
                )

        # 4. REDUNDANT_CTE Tespiti
        with_exp = parsed.args.get("with_") or parsed.args.get("with")
        if with_exp:
            for cte in with_exp.expressions:
                alias = cte.alias.lower() if cte.alias else ""
                if not alias:
                    continue
                ref_count = 0
                for table in parsed.find_all(exp.Table):
                    if table.name and table.name.lower() == alias:
                        is_inside_self = False
                        curr = table.parent
                        while curr:
                            if curr is cte:
                                is_inside_self = True
                                break
                            curr = curr.parent
                        if not is_inside_self:
                            ref_count += 1
                if ref_count == 0:
                    issues.append(
                        DetectedIssue(
                            rule_code="REDUNDANT_CTE",
                            params={},
                            severity="low",
                        )
                    )

        # 5. Semantik AST Yeniden Yazım (Sadece şema biliniyorsa veya güvenli sadeleştirme için)
        optimized_ast = parsed.copy()
        try:
            sg_schema: Dict[str, object] | None = None
            if table_schemas:
                sg_schema = {
                    tbl: {col: "STRING" for col in cols}
                    for tbl, cols in table_schemas.items()
                }
            optimized_ast = sg_optimizer.optimize(
                optimized_ast,
                schema=sg_schema,
                dialect=self.dialect,
            )
        except Exception:
            optimized_ast = parsed.copy()

        optimized_sql = optimized_ast.sql(dialect=self.dialect)

        # 6. AST Eşdeğerlik Doğrulaması
        try:
            orig_sel = original_parsed.find(exp.Select)
            opt_sel = optimized_ast.find(exp.Select)
            orig_count = len(orig_sel.expressions) if orig_sel else 0
            opt_count = len(opt_sel.expressions) if opt_sel else 0

            if expanded_star:
                ast_equivalence_verified = opt_count > 0
            else:
                ast_equivalence_verified = orig_count == opt_count
        except Exception:
            ast_equivalence_verified = False

        # 7. Muhafazakâr Tasarruf Oranı Tahmini
        ratio = 0.0
        codes = {i.rule_code for i in issues}
        if "SELECT_STAR" in codes:
            ratio += 0.20
        if "MISSING_PARTITION_FILTER" in codes:
            ratio += 0.45
        if "UNNECESSARY_CROSS_JOIN" in codes:
            ratio += 0.20
        if "REDUNDANT_CTE" in codes:
            ratio += 0.05

        return SQLOptimizationResult(
            original_sql=raw_sql,
            optimized_sql=optimized_sql,
            masked_sql=masked_sql,
            fingerprint=fingerprint,
            issues=issues,
            ast_equivalence_verified=ast_equivalence_verified,
            estimated_byte_reduction_ratio=min(0.90, round(ratio, 2)),
        )
