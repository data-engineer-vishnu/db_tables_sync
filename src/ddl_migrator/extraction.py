from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import pyodbc

from .io_utils import ensure_dir, write_text


@dataclass
class SqlServerConnection:
    server: str
    database: str
    username: str
    password: str
    driver: str = "ODBC Driver 18 for SQL Server"
    trust_server_certificate: bool = True

    def dsn(self) -> str:
        trust = "yes" if self.trust_server_certificate else "no"
        return (
            f"DRIVER={{{self.driver}}};"
            f"SERVER={self.server};"
            f"DATABASE={self.database};"
            f"UID={self.username};"
            f"PWD={self.password};"
            f"TrustServerCertificate={trust};"
        )


TABLE_COLUMNS_SQL = """
SELECT
    s.name AS schema_name,
    t.name AS table_name,
    c.column_id,
    c.name AS column_name,
    ty.name AS data_type,
    c.max_length,
    c.precision,
    c.scale,
    c.is_nullable
FROM sys.tables t
JOIN sys.schemas s ON s.schema_id = t.schema_id
JOIN sys.columns c ON c.object_id = t.object_id
JOIN sys.types ty ON ty.user_type_id = c.user_type_id
ORDER BY s.name, t.name, c.column_id;
"""

VIEWS_SQL = """
SELECT
    s.name AS schema_name,
    v.name AS object_name,
    m.definition AS object_definition
FROM sys.views v
JOIN sys.schemas s ON s.schema_id = v.schema_id
JOIN sys.sql_modules m ON m.object_id = v.object_id
ORDER BY s.name, v.name;
"""

PROCS_SQL = """
SELECT
    s.name AS schema_name,
    p.name AS object_name,
    m.definition AS object_definition
FROM sys.procedures p
JOIN sys.schemas s ON s.schema_id = p.schema_id
JOIN sys.sql_modules m ON m.object_id = p.object_id
ORDER BY s.name, p.name;
"""

FUNCS_SQL = """
SELECT
    s.name AS schema_name,
    o.name AS object_name,
    m.definition AS object_definition
FROM sys.objects o
JOIN sys.schemas s ON s.schema_id = o.schema_id
JOIN sys.sql_modules m ON m.object_id = o.object_id
WHERE o.type IN ('FN', 'IF', 'TF')
ORDER BY s.name, o.name;
"""


def _safe_name(schema: str, name: str) -> str:
    return f"{schema}.{name}".replace("/", "_").replace("\\", "_")


def _group_rows_for_tables(rows: Iterable[pyodbc.Row]) -> dict[tuple[str, str], list[pyodbc.Row]]:
    grouped: dict[tuple[str, str], list[pyodbc.Row]] = {}
    for row in rows:
        key = (str(row.schema_name), str(row.table_name))
        grouped.setdefault(key, []).append(row)
    return grouped


def build_create_table_sql(schema: str, table: str, cols: list[pyodbc.Row]) -> str:
    col_lines: list[str] = []
    for col in cols:
        typename = str(col.data_type)
        nullable = "NULL" if bool(col.is_nullable) else "NOT NULL"
        if typename in {"varchar", "nvarchar", "char", "nchar", "varbinary", "binary"}:
            max_len = "MAX" if int(col.max_length) < 0 else str(int(col.max_length))
            type_expr = f"{typename}({max_len})"
        elif typename in {"decimal", "numeric"}:
            type_expr = f"{typename}({int(col.precision)},{int(col.scale)})"
        else:
            type_expr = typename
        col_lines.append(f"    [{col.column_name}] {type_expr} {nullable}")
    cols_sql = ",\n".join(col_lines)
    return f"CREATE TABLE [{schema}].[{table}] (\n{cols_sql}\n);\n"


def extract_all(
    conn_cfg: SqlServerConnection,
    out_root: Path,
    include_tables: bool,
    include_views: bool,
    include_procedures: bool,
    include_functions: bool,
) -> None:
    tables_dir = out_root / "tables"
    views_dir = out_root / "views"
    procedures_dir = out_root / "procedures"
    functions_dir = out_root / "functions"
    metadata_dir = out_root / "_metadata"
    ensure_dir(metadata_dir)

    with pyodbc.connect(conn_cfg.dsn()) as conn:
        cur = conn.cursor()

        if include_tables:
            ensure_dir(tables_dir)
            rows = list(cur.execute(TABLE_COLUMNS_SQL).fetchall())
            grouped = _group_rows_for_tables(rows)
            for (schema, table), cols in grouped.items():
                sql = build_create_table_sql(schema, table, cols)
                write_text(tables_dir / f"{_safe_name(schema, table)}.sql", sql)

        if include_views:
            ensure_dir(views_dir)
            rows = cur.execute(VIEWS_SQL).fetchall()
            for row in rows:
                write_text(
                    views_dir / f"{_safe_name(str(row.schema_name), str(row.object_name))}.sql",
                    str(row.object_definition).strip() + "\n",
                )

        if include_procedures:
            ensure_dir(procedures_dir)
            rows = cur.execute(PROCS_SQL).fetchall()
            for row in rows:
                write_text(
                    procedures_dir / f"{_safe_name(str(row.schema_name), str(row.object_name))}.sql",
                    str(row.object_definition).strip() + "\n",
                )

        if include_functions:
            ensure_dir(functions_dir)
            rows = cur.execute(FUNCS_SQL).fetchall()
            for row in rows:
                write_text(
                    functions_dir / f"{_safe_name(str(row.schema_name), str(row.object_name))}.sql",
                    str(row.object_definition).strip() + "\n",
                )

