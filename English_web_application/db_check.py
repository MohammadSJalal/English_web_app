import sqlite3
from pathlib import Path
from typing import Any

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "db.sqlite3"


def run_sql(
    query: str,
    params: tuple[Any, ...] | list[Any] | dict[str, Any] = (),
    db_path: Path | str = DEFAULT_DB_PATH,
) -> list[dict[str, Any]]:
    """Run a SQL query against SQLite. Returns rows for SELECT/PRAGMA/RETURNING, or rowcount for writes."""
    sql = query.strip()
    if not sql:
        raise ValueError("SQL query cannot be empty.")

    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute(sql, params)

        returns_rows = cur.description is not None
        if returns_rows:
            return [dict(row) for row in cur.fetchall()]

        conn.commit()
        return [{"rows_affected": cur.rowcount}]

query: str = """
SELECT name
FROM sqlite_master
WHERE type = 'table'
  AND name NOT LIKE 'sqlite_%'
ORDER BY name
"""

rows = run_sql(query)
for row in rows:
    print(row["name"])


if __name__ == "__main__":
    query: str = """
    SELECT name
    FROM sqlite_master
    WHERE type = 'table'
    AND name NOT LIKE 'sqlite_%'
    ORDER BY name
    """

    rows = run_sql(query)
    for row in rows:
        print(row["name"])