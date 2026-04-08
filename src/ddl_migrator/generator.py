from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader

from .io_utils import ensure_dir, write_text, write_yaml
from .parser import ParsedObject, bq_schema_json, parse_routine_or_view, parse_table


def _read_sql_files(path: Path) -> list[Path]:
    if not path.exists():
        return []
    return sorted(path.glob("*.sql"))


def collect_objects(ddl_root: Path) -> list[ParsedObject]:
    parsed: list[ParsedObject] = []

    for p in _read_sql_files(ddl_root / "tables"):
        sql = p.read_text(encoding="utf-8")
        obj = parse_table(sql)
        if obj:
            parsed.append(obj)

    for p in _read_sql_files(ddl_root / "views"):
        sql = p.read_text(encoding="utf-8")
        parsed.append(parse_routine_or_view("view", p, sql))

    for p in _read_sql_files(ddl_root / "procedures"):
        sql = p.read_text(encoding="utf-8")
        parsed.append(parse_routine_or_view("procedure", p, sql))

    for p in _read_sql_files(ddl_root / "functions"):
        sql = p.read_text(encoding="utf-8")
        parsed.append(parse_routine_or_view("function", p, sql))

    return parsed


def _safe_tf_name(value: str) -> str:
    return value.replace(".", "_").replace("-", "_")


def emit_yaml_specs(out_dir: Path, objects: list[ParsedObject], naming: dict[str, str]) -> None:
    ensure_dir(out_dir)
    for obj in objects:
        prefix = naming.get(f"{obj.obj_type}_prefix", "")
        object_id = f"{prefix}{obj.name}"
        payload: dict[str, Any] = {
            "kind": obj.obj_type,
            "schema": obj.schema,
            "name": obj.name,
            "bigquery_id": object_id,
            "source_sql_file": f"{obj.obj_type}s/{obj.schema}.{obj.name}.sql",
        }
        if obj.obj_type == "table":
            payload["schema_fields"] = obj.attributes.get("schema_fields", [])
        write_yaml(out_dir / f"{obj.obj_type}_{obj.schema}_{obj.name}.yaml", payload)


def emit_terraform_repo(
    templates_dir: Path,
    out_repo: Path,
    project_id: str,
    location: str,
    dataset_id: str,
    objects: list[ParsedObject],
) -> None:
    if not out_repo.exists():
        ensure_dir(out_repo)
    ensure_dir(out_repo / "sql")

    env = Environment(loader=FileSystemLoader(str(templates_dir)), trim_blocks=True, lstrip_blocks=True)

    table_specs: list[dict[str, Any]] = []
    view_specs: list[dict[str, Any]] = []
    routine_specs: list[dict[str, Any]] = []

    for obj in objects:
        sql_rel_path = f"sql/{obj.obj_type}_{obj.schema}_{obj.name}.sql"
        write_text(out_repo / sql_rel_path, obj.source_sql + "\n")
        if obj.obj_type == "table":
            table_specs.append(
                {
                    "tf_name": _safe_tf_name(f"{obj.schema}_{obj.name}"),
                    "table_id": obj.name,
                    "schema_json": bq_schema_json(obj.attributes.get("schema_fields", [])),
                }
            )
        elif obj.obj_type == "view":
            view_specs.append(
                {
                    "tf_name": _safe_tf_name(f"{obj.schema}_{obj.name}"),
                    "table_id": obj.name,
                    "query_file": sql_rel_path,
                }
            )
        else:
            routine_type = "PROCEDURE" if obj.obj_type == "procedure" else "SCALAR_FUNCTION"
            routine_specs.append(
                {
                    "tf_name": _safe_tf_name(f"{obj.schema}_{obj.name}"),
                    "routine_id": obj.name,
                    "routine_type": routine_type,
                    "definition_file": sql_rel_path,
                }
            )

    context = {
        "project_id": project_id,
        "location": location,
        "dataset_id": dataset_id,
        "tables": table_specs,
        "views": view_specs,
        "routines": routine_specs,
    }

    for template_name, out_name in [
        ("providers.tf.j2", "providers.tf"),
        ("variables.tf.j2", "variables.tf"),
        ("main.tf.j2", "main.tf"),
        ("outputs.tf.j2", "outputs.tf"),
    ]:
        template = env.get_template(template_name)
        write_text(out_repo / out_name, template.render(**context) + "\n")

    tfvars = {"project_id": project_id, "location": location, "dataset_id": dataset_id}
    write_text(out_repo / "terraform.tfvars.json", json.dumps(tfvars, indent=2) + "\n")

