"""Read-only BigQuery client with strict SQL safety validation and living-person privacy guardrails."""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any

from google.cloud import bigquery

MAX_BYTES_BILLED = 250_000_000  # ~238 MiB cap (safely above BQ's 10 MiB/table minimum across joined views)
DEFAULT_MAX_ROWS = 200

# Forbidden SQL statements/keywords outside string literals and comments
FORBIDDEN_KEYWORDS_RE = re.compile(
    r"\b("
    r"DROP|DELETE|UPDATE|INSERT|CREATE|MERGE|ALTER|TRUNCATE|"
    r"GRANT|REVOKE|EXECUTE|EXEC|CALL|EXPORT|LOAD|COPY|"
    r"DECLARE|BEGIN|COMMIT|ROLLBACK|SCRIPT|RAISE|ASSERT|SET"
    r")\b",
    re.IGNORECASE,
)

# SQL clause keywords that cannot serve as a table alias after FROM/JOIN <table>
SQL_CLAUSE_KEYWORDS = {
    "WHERE", "JOIN", "INNER", "LEFT", "RIGHT", "FULL", "CROSS", "OUTER", "NATURAL",
    "ON", "USING", "GROUP", "ORDER", "HAVING", "LIMIT", "OFFSET", "UNION", "EXCEPT",
    "INTERSECT", "QUALIFY", "WINDOW", "SET", "VALUES", "INTO", "SELECT", "FROM", "AS",
    "AND", "OR", "END", "WHEN", "THEN", "ELSE",
}

# Tables/views containing living/private flags (longest names first to prevent prefix collisions)
PRIVACY_GUARDED_TABLES: list[tuple[str, str]] = [
    ("v_direct_ancestors_distinct", "NOT COALESCE(is_living, TRUE)"),
    ("v_direct_ancestors_merged", "NOT COALESCE(is_living, TRUE)"),
    ("v_direct_ancestors", "NOT COALESCE(is_living, TRUE)"),
    ("v_people_enriched", "NOT COALESCE(is_living, TRUE) AND NOT COALESCE(is_private, FALSE)"),
    ("v_person_media", "NOT COALESCE(is_living, TRUE) AND NOT COALESCE(is_private, FALSE)"),
    ("people", "NOT COALESCE(is_living, TRUE) AND NOT COALESCE(is_private, FALSE)"),
]


class UnsafeSQLError(ValueError):
    """Raised when a SQL statement violates read-only or single-statement rules."""


@dataclass
class QueryResult:
    columns: list[str]
    rows: list[dict[str, Any]]
    row_count: int
    truncated: bool
    executed_sql: str


def _strip_comments_and_literals(sql: str) -> str:
    """Remove SQL comments and string literals so keyword/semicolon checks cannot be bypassed."""
    out: list[str] = []
    i = 0
    n = len(sql)
    while i < n:
        ch = sql[i]
        # Line comment: -- ...
        if ch == "-" and i + 1 < n and sql[i + 1] == "-":
            i += 2
            while i < n and sql[i] != "\n":
                i += 1
            out.append(" ")
            continue
        # Hash line comment (BigQuery supports # comments)
        if ch == "#":
            i += 1
            while i < n and sql[i] != "\n":
                i += 1
            out.append(" ")
            continue
        # Block comment: /* ... */
        if ch == "/" and i + 1 < n and sql[i + 1] == "*":
            i += 2
            while i + 1 < n and not (sql[i] == "*" and sql[i + 1] == "/"):
                i += 1
            i += 2
            out.append(" ")
            continue
        # Triple-quoted string literals '''...''' or """..."""
        if ch in ("'", '"') and i + 2 < n and sql[i + 1] == ch and sql[i + 2] == ch:
            quote = ch * 3
            i += 3
            while i < n:
                if sql[i] == "\\" and i + 1 < n:
                    i += 2
                    continue
                if sql[i : i + 3] == quote:
                    i += 3
                    break
                i += 1
            out.append(" '' ")
            continue
        # Single or double quoted string literal
        if ch in ("'", '"'):
            quote = ch
            i += 1
            while i < n:
                if sql[i] == "\\" and i + 1 < n:
                    i += 2
                    continue
                if sql[i] == quote:
                    i += 1
                    break
                i += 1
            out.append(" '' ")
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def validate_read_only_sql(sql: str) -> str:
    """Validate that `sql` is a single read-only SELECT or WITH query. Returns cleaned SQL."""
    if not sql or not sql.strip():
        raise UnsafeSQLError("SQL query is empty.")

    cleaned = sql.strip()
    if cleaned.endswith(";"):
        cleaned = cleaned[:-1].strip()

    stripped = _strip_comments_and_literals(cleaned).strip()
    if not stripped:
        raise UnsafeSQLError("SQL query contains only comments.")

    if ";" in stripped:
        raise UnsafeSQLError("Multiple SQL statements (semicolon-chained queries) are not allowed.")

    first_word_match = re.match(r"^\s*\(?\s*([A-Za-z]+)\b", stripped)
    if not first_word_match or first_word_match.group(1).upper() not in ("SELECT", "WITH"):
        raise UnsafeSQLError("Only read-only SELECT or WITH queries are permitted.")

    forbidden = FORBIDDEN_KEYWORDS_RE.search(stripped)
    if forbidden:
        raise UnsafeSQLError(f"Forbidden SQL keyword detected: {forbidden.group(1).upper()}")

    return cleaned


def apply_living_privacy_filter(sql: str, project_id: str, dataset_id: str) -> str:
    """Rewrite references to person/media tables into privacy-filtered subqueries.

    Ensures living (`is_living = TRUE`) and private (`is_private = TRUE`) records
    are excluded at the SQL layer even if the caller omitted a WHERE filter.
    """
    rewritten = sql
    proj_esc = re.escape(project_id)
    ds_esc = re.escape(dataset_id)

    for table_name, predicate in PRIVACY_GUARDED_TABLES:
        tbl_esc = re.escape(table_name)
        # Match FROM/JOIN followed by qualified or unqualified table reference
        pattern = re.compile(
            rf"(?P<kw>\b(?:FROM|JOIN)\s+)"
            rf"(?P<ref>"
            rf"`(?:{proj_esc}\.)?{ds_esc}\.{tbl_esc}`"
            rf"|(?:{proj_esc}\.)?{ds_esc}\.{tbl_esc}\b"
            rf"|`{tbl_esc}`"
            rf"|\b{tbl_esc}\b"
            rf")"
            rf"(?P<after>\s*(?:(?P<next_tok>[A-Za-z_][A-Za-z0-9_]*))?)",
            re.IGNORECASE,
        )

        fqn = f"`{project_id}.{dataset_id}.{table_name}`"

        def _replace(match: re.Match[str], _fqn: str = fqn, _pred: str = predicate, _tbl: str = table_name) -> str:
            kw = match.group("kw")
            after = match.group("after") or ""
            next_tok = match.group("next_tok")
            subquery = f"(SELECT * FROM {_fqn} WHERE {_pred})"
            # Add implicit alias only when no alias (or AS) follows
            if not next_tok or next_tok.upper() in SQL_CLAUSE_KEYWORDS:
                if next_tok and next_tok.upper() == "AS":
                    return f"{kw}{subquery}{after}"
                return f"{kw}{subquery} AS {_tbl}{after}"
            return f"{kw}{subquery}{after}"

        rewritten = pattern.sub(_replace, rewritten)

    return rewritten


def filter_living_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Defense-in-depth post-filter removing any returned row marked living or private."""
    safe_rows: list[dict[str, Any]] = []
    for row in rows:
        if row.get("is_living") is True or row.get("is_private") is True:
            continue
        safe_rows.append(row)
    return safe_rows


class ReadOnlyBigQueryClient:
    """Thin wrapper enforcing read-only validation, byte caps, row caps, and privacy filters."""

    def __init__(
        self,
        project_id: str,
        dataset_id: str = "genealogy",
        client: bigquery.Client | None = None,
        max_bytes_billed: int = MAX_BYTES_BILLED,
    ) -> None:
        self.project_id = project_id
        self.dataset_id = dataset_id
        self.max_bytes_billed = max_bytes_billed
        self._client = client

    @property
    def client(self) -> bigquery.Client:
        if self._client is None:
            self._client = bigquery.Client(project=self.project_id)
        return self._client

    def run_query(
        self,
        sql: str,
        *,
        include_living: bool = False,
        max_rows: int = DEFAULT_MAX_ROWS,
        query_parameters: list[bigquery.ScalarQueryParameter | bigquery.ArrayQueryParameter] | None = None,
    ) -> QueryResult:
        cleaned = validate_read_only_sql(sql)
        executed = cleaned if include_living else apply_living_privacy_filter(cleaned, self.project_id, self.dataset_id)

        job_config = bigquery.QueryJobConfig(
            maximum_bytes_billed=self.max_bytes_billed,
            default_dataset=f"{self.project_id}.{self.dataset_id}",
            use_query_cache=True,
        )
        if query_parameters:
            job_config.query_parameters = query_parameters

        job = self.client.query(executed, job_config=job_config)
        row_iter = job.result(max_results=max_rows + 1)

        raw_rows: list[dict[str, Any]] = []
        columns = [field.name for field in row_iter.schema] if row_iter.schema else []
        for idx, row in enumerate(row_iter):
            if idx >= max_rows:
                break
            raw_rows.append(dict(row))

        truncated = (row_iter.total_rows or len(raw_rows)) > max_rows
        if not include_living:
            raw_rows = filter_living_rows(raw_rows)

        return QueryResult(
            columns=columns,
            rows=raw_rows,
            row_count=len(raw_rows),
            truncated=truncated,
            executed_sql=executed,
        )
