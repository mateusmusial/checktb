# checktb

<!--toc:start-->
- [checktb](#checktb)
  - [Installation](#installation)
  - [Usage](#usage)
  - [Passwords](#passwords)
  - [Development](#development)
<!--toc:end-->

A command-line tool that profiles the columns of a database table.

For each column it shows the type, total rows, null count and percentage,
distinct values and the most frequent values, plus type-specific stats
(numbers, text and dates) and alerts for columns that are all null,
constant or a possible key.

## Installation

Requires Python 3.13+ and [uv](https://docs.astral.sh/uv/).

```bash
uv tool install git+https://github.com/mateusmusial/checktb
```

SQLite works out of the box. For other databases, install the driver with `--with`:

```bash
uv tool install --with "psycopg[binary]" git+https://github.com/mateusmusial/checktb   # PostgreSQL
```

checktb is tested with SQLite and PostgreSQL. Other databases supported by
[SQLAlchemy](https://docs.sqlalchemy.org/en/20/dialects/) may work with their
driver (for example MySQL with `--with pymysql` and a `mysql+pymysql://` URL),
but are not tested yet.

To install a specific version, add the tag: `git+https://github.com/mateusmusial/checktb@v0.3.0`.

To uninstall: `uv tool uninstall checktb`.

## Usage

```bash
checktb connect sqlite:///path/to/database.db   # test and save a connection
checktb check schema.table                      # profile a table (schema is optional)
checktb check customers --top 10                # show the 10 most frequent values
checktb check customers --columns name,city     # profile only these columns
checktb status                                  # show the saved connection and test it
checktb disconnect                              # remove the saved connection
```

Run `checktb <command> --help` for details.

## Passwords

checktb never stores your password in the config file. There are two ways to provide it:

1. **In the connection URL (stored in the system keyring)**

```bash
   checktb connect postgresql://user:secret@localhost/mydb
```

   The connection string is saved without the password, and the password goes to
   your system keyring (Secret Service on Linux, Keychain on macOS, Credential
   Manager on Windows). On Linux you need a Secret Service provider running, such
   as GNOME Keyring or KWallet.

2. **In the `CHECKTB_PASSWORD` environment variable (never stored)**

```bash
   export CHECKTB_PASSWORD='secret'
   checktb connect postgresql://user@localhost/mydb
```

   Useful for CI, containers or machines without a keyring.

If both are available, **`CHECKTB_PASSWORD` takes priority** over the keyring.
Run `checktb status` to see where the password is coming from.

`checktb disconnect` removes both the config file and the password stored in the keyring.

> **Upgrading from 0.1.0:** older versions saved the password in the config file.
> It still works, but `checktb status` will warn you. Run `checktb connect` again
> to move the password out of the file.

## Development

```bash
uv sync
uv run python scripts/create_sample_db.py
uv run checktb connect sqlite:///test.db
uv run checktb check customers
```

> Work in progress. Built as a learning project.
