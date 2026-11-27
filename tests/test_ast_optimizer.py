import pytest
from backend.app.services.pii_masker import PIIMasker
from backend.app.services.ast_optimizer import SQLASTOptimizer


def test_pii_masker_and_fingerprint():
    sql1 = "SELECT * FROM users WHERE email = 'test@example.com' AND age = 30;"
    sql2 = "SELECT * FROM users WHERE email = 'other@example.com' AND age = 25;"
    
    masked1, fp1 = PIIMasker.mask_and_fingerprint(sql1)
    masked2, fp2 = PIIMasker.mask_and_fingerprint(sql2)
    
    assert fp1 == fp2
    assert "test@example.com" not in masked1
    assert "30" not in masked1
    assert "?" in masked1


def test_select_star_detection_and_expansion():
    optimizer = SQLASTOptimizer(dialect="bigquery")
    sql = "SELECT * FROM my_table WHERE id = 5;"
    schemas = {"my_table": ["id", "name", "created_at"]}
    
    result = optimizer.analyze_and_optimize(sql, table_schemas=schemas)
    
    rule_codes = [i.rule_code for i in result.issues]
    assert "SELECT_STAR" in rule_codes
    assert "id" in result.optimized_sql
    assert "name" in result.optimized_sql
    assert result.ast_equivalence_verified is True


def test_missing_partition_filter():
    optimizer = SQLASTOptimizer(dialect="bigquery")
    sql_without_filter = "SELECT name FROM sales WHERE amount > 100;"
    sql_with_filter = "SELECT name FROM sales WHERE transaction_date = '2026-01-01' AND amount > 100;"
    partition_cols = {"sales": "transaction_date"}
    
    res1 = optimizer.analyze_and_optimize(sql_without_filter, partition_columns=partition_cols)
    assert any(i.rule_code == "MISSING_PARTITION_FILTER" for i in res1.issues)
    
    res2 = optimizer.analyze_and_optimize(sql_with_filter, partition_columns=partition_cols)
    assert not any(i.rule_code == "MISSING_PARTITION_FILTER" for i in res2.issues)


def test_unnecessary_cross_join_and_redundant_cte():
    optimizer = SQLASTOptimizer(dialect="bigquery")
    sql = """
        WITH unused_cte AS (
            SELECT temp_col FROM temp_table
        )
        SELECT a.id, b.name FROM table1 AS a CROSS JOIN table2 AS b;
    """
    result = optimizer.analyze_and_optimize(sql)
    
    rule_codes = {i.rule_code for i in result.issues}
    assert "UNNECESSARY_CROSS_JOIN" in rule_codes
    assert "REDUNDANT_CTE" in rule_codes


def test_where_simplification_and_equivalence():
    optimizer = SQLASTOptimizer(dialect="bigquery")
    sql = "SELECT id, name FROM users WHERE 1 = 1 AND status = 'active';"
    result = optimizer.analyze_and_optimize(sql)
    
    assert result.ast_equivalence_verified is True
    assert result.estimated_byte_reduction_ratio >= 0.0

