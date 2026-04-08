from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any


CREATE_TABLE_RE = re.compile(
    r"CREATE\s+TABLE\s+\[(?P<schema>[^\]]+)\]\.\[(?P<name>[^\]]+)\]\s*\((?P<body>.*)\)\s*;",
    re.IGNORECASE | re.DOTALL,
)

COLUMN_RE = re.compile(
    r"\[(?P<name>[^\]]+)\]\s+(?P<dtype>[A-Za-z0-9_]+)(?:\((?P<args>[^\)]*)\))?\s+(?P<nullable>NULL|NOT\s+NULL)",
    re.IGNORECASE,
)


@dataclass
class ParsedObject:
    obj_type: str
    schema: str
    name: str
    source_sql: str
    attributes: dict[str, Any]


def _map_sqlserver_type_to_bq(dtype: str) -> str:
    d = dtype.lower()
    if d in {"bigint", "int", "smallint", "tinyint"}:
        return "INT64"
    if d in {"decimal", "numeric", "money", "smallmoney"}:
        return "NUMERIC"
    if d in {"float", "real"}:
        return "FLOAT64"
    if d == "bit":
        return "BOOL"
    if d in {"date"}:
        return "DATE"
    if d in {"datetime", "datetime2", "smalldatetime"}:
        return "DATETIME"
    if d in {"datetimeoffset"}:
        return "TIMESTAMP"
    if d in {"time"}:
        return "TIME"
    if d in {"binary", "varbinary", "image", "rowversion", "timestamp"}:
        return "BYTES"
    if d in {"uniqueidentifier"}:
        return "STRING"
    return "STRING"


def parse_table(sql_text: str) -> ParsedObject | None:
    m = CREATE_TABLE_RE.search(sql_text)
    if not m:
        return None
    schema = m.group("schema")
    name = m.group("name")
    body = m.group("body")
    fields: list[dict[str, Any]] = []
    for raw_line in body.splitlines():
        line = raw_line.strip().rstrip(",")
        if not line or line.startswith("--"):
            continue
        cm = COLUMN_RE.match(line)
        if not cm:
            continue
        col_name = cm.group("name")
        dtype = cm.group("dtype")
        nullable = "NOT" not in cm.group("nullable").upper()
        fields.append(
            {
                "name": col_name,
                "type": _map_sqlserver_type_to_bq(dtype),
                "mode": "NULLABLE" if nullable else "REQUIRED",
                "description": f"source_type={dtype}",
            }
        )
    return ParsedObject(
        obj_type="table",
        schema=schema,
        name=name,
        source_sql=sql_text,
        attributes={"schema_fields": fields},
    )


def parse_routine_or_view(obj_type: str, path: Path, sql_text: str) -> ParsedObject:
    stem = path.stem
    schema, _, name = stem.partition(".")
    if not name:
        schema = "dbo"
        name = stem
    return ParsedObject(
        obj_type=obj_type,
        schema=schema,
        name=name,
        source_sql=sql_text,
        attributes={},
    )


def bq_schema_json(fields: list[dict[str, Any]]) -> str:
    return json.dumps(fields, indent=2)

