import argparse
import sys

from sqlalchemy.exc import ArgumentError, NoSuchTableError, SQLAlchemyError

from .config import (
    CONFIG_FILE,
    PASSWORD_ENV_VAR,
    ConfigError,
    PasswordStoreError,
    delete_config,
    delete_password,
    get_env_password,
    load_config,
    resolve_password,
    save_config,
    save_password,
)
from .db import (
    DriverNotInstalledError,
    get_engine,
    get_table,
    mask_conn_string,
    normalize_conn_string,
    profile_table,
    split_password,
    verify_connection,
    with_password,
)
from .logic import find_unknown_columns, parse_table_name


def positive_int(value: str) -> int:
    """Convert a command-line argument to an integer greater than zero."""
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"'{value}' is not an integer") from None

    if number < 1:
        raise argparse.ArgumentTypeError(f"must be at least 1, got {number}")
    return number


def column_list(value: str) -> list[str]:
    """Convert "a, b,a" to ["a", "b"]: trimmed, without duplicates, on order."""
    names = [name.strip() for name in value.split(",")]
    if "" in names:
        raise argparse.ArgumentTypeError(f"empty column name in '{value}'")
    return list(dict.fromkeys(names))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="checktb",
        description=(
            "A lightweight data profiling tool that scans your database tables and surfaces "
            "quality stats — nulls, duplicates, distributions, and patterns — in seconds."
        ),
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    p_connect = subparsers.add_parser(
        "connect",
        help="Test and save a database connection",
        description=(
            "Test a connection to a database and, if it succeeds, save it. "
            "The connection string is saved to the config file without the password; "
            "a password given in the URL is stored in the system keyring. "
            f"The password can also come from the {PASSWORD_ENV_VAR} environment "
            "variable, which takes priority over the keyring. "
            "Examples: sqlite:///file.db, postgresql://user:pass@host/db"
        ),
    )
    p_connect.add_argument("connection_string", help="SQLAlchemy connection string")
    p_connect.set_defaults(func=cmd_connect)

    p_check = subparsers.add_parser(
        "check",
        help="Profile a table",
        description=(
            "Connect using the saved configuration and show a profile of each "
            "column: type, row count, nulls, distinct values and most frequent values."
        ),
    )
    p_check.add_argument("table", help="Table to profile, in the format [schema.]table")
    p_check.add_argument(
        "--top",
        type=positive_int,
        default=5,
        metavar="N",
        help="Number of most frequent values to show per column (default: %(default)s)",
    )
    p_check.add_argument(
        "--columns",
        type=column_list,
        metavar="COL1,COL2",
        help="Comma-separated columns to profile, in this order (default: all)",
    )
    p_check.set_defaults(func=cmd_check)

    p_status = subparsers.add_parser(
        "status",
        help="Show the saved connection and test it",
        description=(
            "Show the saved connection string (with the password masked), the path "
            "of the config file and where the password comes from, then test the "
            "connection. Exits with 0 if the connection works and 1 otherwise."
        ),
    )
    p_status.set_defaults(func=cmd_status)

    p_disconnect = subparsers.add_parser(
        "disconnect",
        help="Remove the saved connection and stored password",
        description=(
            "Remove the saved connection by deleting the config file and the password "
            "stored in the system keyring. "
            "If no connection is saved, there is nothing to do and it exits with 0."
        ),
    )
    p_disconnect.set_defaults(func=cmd_disconnect)

    args = parser.parse_args(argv)
    return args.func(args)


def cmd_connect(args: argparse.Namespace) -> int:
    try:
        conn_string = normalize_conn_string(args.connection_string)
        base_conn_string, url_password = split_password(conn_string)
        # Only the URL or the env var may provide the password here:
        # an old keyring password must never validate a new connection.
        password = url_password or get_env_password()
        engine = get_engine(with_password(base_conn_string, password))
        verify_connection(engine)
    except FileNotFoundError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    except DriverNotInstalledError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    except SQLAlchemyError as e:
        print(f"Error: could not connect: {e}", file=sys.stderr)
        return 1

    if url_password:
        try:
            save_password(url_password)
        except PasswordStoreError as e:
            print(f"Error: could not store password in keyring: {e}", file=sys.stderr)
            return 1
    else:
        try:
            delete_password()
        except PasswordStoreError as e:
            print(
                f"Warning: could not remove old password from keyring: {e}",
                file=sys.stderr,
            )

    try:
        save_config(base_conn_string)
    except OSError as e:
        print(f"Error: could not save config file: {e}", file=sys.stderr)
        return 1

    print(f"Connection successful! Saved to {CONFIG_FILE}")
    if url_password:
        print("Password stored in the system keyring.")
        if get_env_password():
            print(
                f"Warning: {PASSWORD_ENV_VAR} is set and takes priority over the stored password",
                file=sys.stderr,
            )
    elif password:
        print(f"Using password from {PASSWORD_ENV_VAR} (not stored).")
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    try:
        connection_string, _ = get_conn_string()
    except FileNotFoundError:
        print(
            "Error: no connection configured. Run 'checktb connect <connection_string>' first.",
            file=sys.stderr,
        )
        return 1
    except ArgumentError as e:
        print(
            f"Error: invalid connection string in config file: {e}. "
            "Run 'checktb connect' again.",
            file=sys.stderr,
        )
        return 1
    except ConfigError as e:
        print(f"Error: {e}. Run 'checktb connect' again.", file=sys.stderr)
        return 1

    try:
        schema, table = parse_table_name(args.table)
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1

    try:
        engine = get_engine(connection_string)
        table_obj = get_table(engine, table, schema)
        if args.columns is not None:
            available = [col.name for col in table_obj.columns]
            unknown = find_unknown_columns(args.columns, available)
            if unknown:
                print(
                    f"Error: column(s) not found in '{args.table}': {', '.join(unknown)}",
                    file=sys.stderr,
                )
                return 1
        profiles = profile_table(engine, table_obj, top=args.top, columns=args.columns)
    except NoSuchTableError:
        print(f"Error: table '{args.table}' not found.", file=sys.stderr)
        return 1
    except (FileNotFoundError, DriverNotInstalledError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    except SQLAlchemyError as e:
        print(f"Error: could not read table: {e}", file=sys.stderr)
        return 1

    print_profile(args.table, profiles)
    return 0


PASSWORD_SOURCE_LABELS: dict[str | None, str] = {
    "env": f"environment variable {PASSWORD_ENV_VAR}",
    "keyring": "system keyring",
    "config": "config file (plaintext; run 'checktb connect' again)",
    None: "none",
}


def cmd_status(args: argparse.Namespace) -> int:
    try:
        conn_string, source = get_conn_string()
    except FileNotFoundError:
        print(
            "Error: no connection configured. Run 'checktb connect <connection_string>' first.",
            file=sys.stderr,
        )
        return 1
    except ArgumentError as e:
        print(
            f"Error: invalid connection string in config file: {e}. "
            "Run 'checktb connect' again.",
            file=sys.stderr,
        )
        return 1
    except ConfigError as e:
        print(f"Error: {e}. Run 'checktb connect' again.", file=sys.stderr)
        return 1

    print(f"{'Connection:':<16}{mask_conn_string(conn_string)}")
    print(f"{'Config file:':<16}{CONFIG_FILE}")
    print(f"{'Password:':<16}{PASSWORD_SOURCE_LABELS[source]}")

    try:
        engine = get_engine(conn_string)
        verify_connection(engine)
    except (FileNotFoundError, DriverNotInstalledError, SQLAlchemyError) as e:
        print(f"Status: FAILED ({e})")
        return 1

    print("Status: OK")
    return 0


def cmd_disconnect(args: argparse.Namespace) -> int:
    try:
        delete_password()
    except PasswordStoreError as e:
        print(f"Error: could not remove password from keyring: {e}", file=sys.stderr)
        return 1

    try:
        delete_config()
    except FileNotFoundError:
        print("No connection configured. Nothing to do.")
        return 0
    except OSError as e:
        print(f"Error: could not remove config file: {e}", file=sys.stderr)
        return 1

    print(f"Disconnected. Removed {CONFIG_FILE}")
    return 0


def get_conn_string() -> tuple[str, str | None]:
    """Return (connection string with password applied, password source)"""
    conn_string = load_config()
    password, source = resolve_password()
    if source is None and split_password(conn_string)[1] is not None:
        source = "config"
    return with_password(conn_string, password), source


def format_pct(value):
    return "-" if value is None else f"{value:.1f}%"


def format_number(value):
    if value is None:
        return "-"
    if isinstance(value, int):
        return str(value)
    return f"{value:.2f}"


def format_value(value):
    if value is None:
        return "-"
    if isinstance(value, str) and not value.strip():
        return repr(value)  # '' or '   ' instead of invisible text
    return str(value)


def format_days(value):
    return "-" if value is None else f"{value} days"


TYPE_STATS_LAYOUT = {
    "numeric": [
        ("min:", "min", format_number),
        ("max:", "max", format_number),
        ("avg:", "avg", format_number),
    ],
    "text": [
        ("min len:", "min_length", format_number),
        ("max len:", "max_length", format_number),
        ("avg len:", "avg_length", format_number),
        ("blank:", "blank_count", format_number),
    ],
    "date": [
        ("min:", "min", format_value),
        ("max:", "max", format_value),
        ("span:", "span_days", format_days),
        ("future:", "future_count", format_value),
    ],
}


def print_type_stats(col_profile):
    type_stats = col_profile["type_stats"]
    layout = TYPE_STATS_LAYOUT.get(col_profile["kind"])
    if type_stats is None or layout is None:
        return

    for label, key, formatter in layout:
        print(f"  {label:<10}{formatter(type_stats[key])}")


ALERT_LABELS = {
    "all_null": "all null",
    "constant": "constant",
    "possible_key": "possible key",
}


def print_alerts(col_profile):
    alerts: list[str] = col_profile["alerts"]
    if not alerts:
        return
    labels = [ALERT_LABELS.get(code, code) for code in alerts]
    print(f"  {'alerts:':<10}{', '.join(labels)}")


def print_profile(table_name, profiles):
    total_rows = profiles[0]["total_rows"] if profiles else 0

    print(f"Table:      {table_name}")
    print(f"Rows:       {total_rows}")
    print(f"Columns:    {len(profiles)}")

    for p in profiles:
        print()
        print(f"{p['name']} ({p['type']})")
        print_alerts(p)
        print(f"  {'nulls:':<10}{p['null_count']} ({format_pct(p['null_pct'])})")
        print(f"  {'distinct:':<10}{p['distinct_count']}")

        print_type_stats(p)

        if p["top_values"]:
            print("  top values:")
            for value, frequency in p["top_values"]:
                print(f"    {format_value(value)!s:<20} {frequency}")
        else:
            print("  top values: (none)")


if __name__ == "__main__":
    sys.exit(main())
