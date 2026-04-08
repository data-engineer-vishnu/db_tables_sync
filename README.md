# SQL Server to BigQuery DDL Migration Toolkit

This repository contains two Python workflows to help migrate schema assets from Microsoft SQL Server (Cloud SQL) to BigQuery-managed infrastructure.

## What this repo does

1. **Extract DDL from SQL Server** (one-time/manual)
   - Exports definitions for:
     - Tables
     - Views
     - Stored procedures
     - User-defined functions (UDFs)
   - Writes output into structured `.sql` files

2. **Generate Terraform + YAML configs for BigQuery**
   - Reads extracted DDL files
   - Parses and classifies SQL objects
   - Produces:
     - Declarative YAML object specs
     - Terraform code (`google_bigquery_table`, `google_bigquery_routine`, `google_bigquery_dataset`)
     - `terraform.tfvars.json`

## Repository layout

```text
.
├── scripts/
│   ├── extract_sqlserver_ddl.py
│   └── generate_bigquery_terraform.py
├── src/
│   ├── ddl_migrator/
│   │   ├── __init__.py
│   │   ├── config.py
│   │   ├── extraction.py
│   │   ├── parser.py
│   │   ├── generator.py
│   │   └── io_utils.py
├── config/
│   ├── extract.example.yaml
│   └── generate.example.yaml
├── templates/
│   ├── main.tf.j2
│   ├── variables.tf.j2
│   ├── providers.tf.j2
│   └── outputs.tf.j2
├── requirements.txt
└── README.md
```

## Prerequisites

- Python 3.10+
- Network access to Cloud SQL for SQL Server
- SQL Server credentials with metadata access
- Terraform 1.5+ (for generated repo usage)

## Install

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## 1) Extract DDL (manual run)

Copy and edit configuration:

```bash
copy config\extract.example.yaml config\extract.yaml
```

Run:

```bash
python scripts\extract_sqlserver_ddl.py --config config\extract.yaml
```

Output directory (default): `output/extracted_ddl/`

## 2) Generate Terraform repository

Copy and edit configuration:

```bash
copy config\generate.example.yaml config\generate.yaml
```

Run:

```bash
python scripts\generate_bigquery_terraform.py --config config\generate.yaml
```

Output directory (example): `output/bq_terraform_repo/`

## Notes and caveats

- SQL Server procedural T-SQL is not directly executable in BigQuery. Stored procedures/UDFs may require manual adaptation.
- The generator preserves extracted SQL text and emits it into BigQuery resources where possible.
- Table schema extraction maps common SQL Server data types to BigQuery types; review generated YAML for accuracy.

