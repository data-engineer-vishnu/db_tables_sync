from __future__ import annotations

import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from ddl_migrator.config import ensure_required, load_yaml
from ddl_migrator.generator import collect_objects, emit_terraform_repo, emit_yaml_specs
from ddl_migrator.io_utils import reset_dir


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate BigQuery Terraform repo from extracted DDL.")
    parser.add_argument("--config", required=True, help="Path to generator YAML config.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    cfg = load_yaml(args.config).get("generate", {})
    ensure_required(cfg, ["input", "output", "bigquery"], "generate")

    in_cfg = cfg["input"]
    out_cfg = cfg["output"]
    bq_cfg = cfg["bigquery"]
    naming = cfg.get("naming", {})

    ensure_required(in_cfg, ["ddl_root_dir"], "generate.input")
    ensure_required(out_cfg, ["terraform_repo_dir", "overwrite"], "generate.output")
    ensure_required(bq_cfg, ["project_id", "location", "dataset_id"], "generate.bigquery")

    ddl_root = Path(in_cfg["ddl_root_dir"])
    tf_repo_dir = Path(out_cfg["terraform_repo_dir"])
    yaml_dir = tf_repo_dir / "specs"
    overwrite = bool(out_cfg.get("overwrite", False))

    objects = collect_objects(ddl_root)
    if not objects:
        raise ValueError(f"No DDL objects found under {ddl_root}")

    reset_dir(tf_repo_dir, overwrite=overwrite)
    emit_yaml_specs(yaml_dir, objects, naming)
    emit_terraform_repo(
        templates_dir=ROOT / "templates",
        out_repo=tf_repo_dir,
        project_id=bq_cfg["project_id"],
        location=bq_cfg["location"],
        dataset_id=bq_cfg["dataset_id"],
        objects=objects,
    )
    print(f"Terraform generation complete: {tf_repo_dir}")


if __name__ == "__main__":
    main()

