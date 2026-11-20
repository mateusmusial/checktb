# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Type-specific stats in `check`: min/max/avg for numeric columns;
  length stats and blank count for text columns; min/max, span and
  future count for date columns.
- Column alerts in `check`: all-null, constant and possible-key columns.
- `status` command: shows the saved connection with the password masked and tests it.
- `disconnect` command: removes the saved connection.

## [0.1.0] - 2026-11-15

### Added

- `connect` command: tests a connection string and saves it to `~/.config/checktb/config.json`.
- `check` command: profiles each column of a table, showing type, total rows,
  null count and percentage, distinct values, and the 5 most frequent values.
- Support for `schema.table` names, with the schema being optional.
- SQLite connections are validated: a missing database file is reported instead
  of silently creating an empty one, and relative paths are saved as absolute.
