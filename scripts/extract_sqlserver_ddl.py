from __future__ import annotations

import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from ddl_migrator.config import ensure_required, load_yaml
from ddl_migrator.extraction import SqlServerConnection, extract_all
from ddl_migrator.io_utils import reset_dir


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Extract SQL Server DDL objects into files.")
    parser.add_argument("--config", required=True, help="Path to extract YAML config.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    cfg = load_yaml(args.config).get("extract", {})
    ensure_required(cfg, ["sqlserver", "output"], "extract")

    sql_cfg = cfg["sqlserver"]
    out_cfg = cfg["output"]

    ensure_required(
        sql_cfg,
        ["server", "database", "username", "password"],
        "extract.sqlserver",
    )
    ensure_required(out_cfg, ["root_dir", "overwrite", "include"], "extract.output")

    conn_cfg = SqlServerConnection(
        server=sql_cfg["server"],
        database=sql_cfg["database"],
        username=sql_cfg["username"],
        password=sql_cfg["password"],
        driver=sql_cfg.get("driver", "ODBC Driver 18 for SQL Server"),
        trust_server_certificate=bool(sql_cfg.get("trust_server_certificate", True)),
    )

    out_root = Path(out_cfg["root_dir"])
    reset_dir(out_root, overwrite=bool(out_cfg.get("overwrite", False)))

    include = out_cfg.get("include", {})
    extract_all(
        conn_cfg=conn_cfg,
        out_root=out_root,
        include_tables=bool(include.get("tables", True)),
        include_views=bool(include.get("views", True)),
        include_procedures=bool(include.get("procedures", True)),
        include_functions=bool(include.get("functions", True)),
    )
    print(f"DDL extraction complete: {out_root}")


if __name__ == "__main__":
    main()

