import hashlib
import re
from sqlglot import exp, parse_one


class PIIMasker:
    @staticmethod
    def _fallback_regex_mask(raw_sql: str) -> str:
        """AST ayrıştırması başarısız olsa bile ham PII sızıntısını önleyen güvenlik katmanı."""
        masked = re.sub(r"'[^']*'", "'?'", raw_sql)
        masked = re.sub(r'"[^"]*"', '"?"', masked)
        masked = re.sub(r"\b\d+(?:\.\d+)?\b", "?", masked)
        return masked

    @staticmethod
    def mask_and_fingerprint(raw_sql: str, dialect: str = "bigquery") -> tuple[str, str]:
        """
        SQL AST üzerindeki tüm sabitleri (string, sayı, IN listeleri) maskeler
        ve deterministik SHA-256 parmak izi (fingerprint) üretir.
        """
        try:
            parsed = parse_one(raw_sql, read=dialect)
        except Exception:
            safe_masked = PIIMasker._fallback_regex_mask(raw_sql)
            return safe_masked, hashlib.sha256(safe_masked.encode("utf-8")).hexdigest()

        def mask_literals(node: exp.Expr) -> exp.Expr:
            # IN ('a', 'b', 'c') listelerini tek bir ('?') kalıbına indirge
            if isinstance(node, exp.In) and node.expressions:
                node.set("expressions", [exp.Literal.string("?")])
                return node
            if isinstance(node, exp.Literal):
                return exp.Literal.string("?")
            return node

        masked_ast = parsed.transform(mask_literals)
        masked_sql = masked_ast.sql(dialect=dialect)

        # Boşluk ve büyük/küçük harf farklarından bağımsız deterministik hash
        normalized_for_hash = " ".join(masked_sql.lower().split())
        fingerprint = hashlib.sha256(normalized_for_hash.encode("utf-8")).hexdigest()

        return masked_sql, fingerprint
