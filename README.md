# checktb

<!--toc:start-->
- [checktb](#checktb)
  - [Usage](#usage)
  - [Development](#development)
<!--toc:end-->

A command-line tool that profiles the columns of a database table.

For each column it shows the type, total rows, null count and percentage,
distinct values, and the 5 most frequent values.

## Usage

```bash
checktb connect sqlite:///path/to/database.db
checktb check schema.table
```

## Development

```bash
uv sync
uv run python scripts/create_sample_db.py
uv run checktb connect sqlite:///test.db
uv run checktb check customers
```

> Work in progress. Built as a learning project.
