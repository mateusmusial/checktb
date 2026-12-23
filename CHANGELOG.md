# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.3.0] - 2026-12-23

### Added

- `--top N` option in `check`: number of most frequent values shown per column (default: 5).
- `--columns COL1,COL2` option in `check`: profile only the given columns, in that order.

### Fixed

- `check` reports a missing SQLite database file with a clear error instead of a traceback.

## [0.2.1] - 2026-12-14

### Fixed

- `check` no longer fails on PostgreSQL enum columns; text stats are skipped for them.
- A missing database driver is reported with a clear error instead of a traceback.
- A corrupted config file is reported with a clear error instead of a traceback.

## [0.2.0] - 2026-12-07

### Added

- Type-specific stats in `check`: min/max/avg for numeric columns;
  length stats and blank count for text columns; min/max, span and
  future count for date columns.
- Column alerts in `check`: all-null, constant and possible-key columns.
- `status` command: shows the saved connection with the password masked,
  where the password comes from, and tests the connection.
- `disconnect` command: removes the saved connection and the stored password.
- Passwords are stored in the system keyring instead of the config file.
- `CHECKTB_PASSWORD` environment variable to provide the password;
  it takes priority over the keyring.

### Security

- The config file no longer stores the password in plaintext. Config files
  created by 0.1.0 keep working; run `checktb connect` again to move the
  password out of the file.

## [0.1.0] - 2026-11-15

### Added

- `connect` command: tests a connection string and saves it to `~/.config/checktb/config.json`.
- `check` command: profiles each column of a table, showing type, total rows,
  null count and percentage, distinct values, and the 5 most frequent values.
- Support for `schema.table` names, with the schema being optional.
- SQLite connections are validated: a missing database file is reported instead
  of silently creating an empty one, and relative paths are saved as absolute.
