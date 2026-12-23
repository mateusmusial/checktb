from pathlib import Path
from typing import Any, Literal

from sqlalchemy import (
    URL,
    Column,
    Engine,
    MetaData,
    Table,
    case,
    create_engine,
    func,
    select,
    text,
)
from sqlalchemy.engine import make_url
from sqlalchemy.sql import sqltypes

from .logic import get_column_alerts


def _sqlite_path(url: URL) -> Path | None:
    if url.get_backend_name() != "sqlite":
        return None
    if not url.database or url.database == ":memory:":
        return None
    return Path(url.database)


def normalize_conn_string(conn_string: str) -> str:
    url = make_url(conn_string)
    path = _sqlite_path(url)
    if path is not None:
        url = url.set(database=str(path.resolve()))
    return url.render_as_string(hide_password=False)


def split_password(conn_string: str) -> tuple[str, str | None]:
    """Return (conn_string without password, password or None)."""
    url = make_url(conn_string)
    password = url.password
    stripped = url._replace(password=None).render_as_string(hide_password=False)
    return stripped, password


def with_password(conn_string: str, password: str | None) -> str:
    """Return conn_string with password injected; unchanged if password is None."""
    # TODO: password is silently dropped when the URL has no username
    if password is None:
        return conn_string
    url = make_url(conn_string).set(password=password)
    return url.render_as_string(hide_password=False)


class DriverNotInstalledError(Exception):
    """The database driver (DBAPI) for this connection string is not installed."""


def get_engine(conn_string: str) -> Engine:
    path = _sqlite_path(make_url(conn_string))
    if path is not None and not path.exists():
        raise FileNotFoundError(f"SQLite database file not found: {path}")

    try:
        engine = create_engine(conn_string)
    except ModuleNotFoundError as e:
        raise DriverNotInstalledError(
            f"database driver '{e.name}' is not installed"
        ) from e
    return engine


def verify_connection(engine: Engine) -> None:
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))


def get_table(engine: Engine, table_name: str, schema: str | None = None) -> Table:
    table = Table(table_name, MetaData(), autoload_with=engine, schema=schema)
    return table


def get_column_kind(column: Column) -> Literal["numeric", "text", "date"] | None:
    col_type = column.type
    # Enum subclasses String in SQLAlchemy, but text functions (trim, length)
    # don't accept enums in PostgreSQL: check it first
    if isinstance(col_type, sqltypes.Enum):
        return None
    if isinstance(col_type, (sqltypes.Integer, sqltypes.Numeric)):
        return "numeric"
    if isinstance(col_type, sqltypes.String):
        return "text"
    if isinstance(col_type, (sqltypes.Date, sqltypes.DateTime)):
        return "date"
    return None


def get_column_stats(
    engine: Engine, table_obj: Table, column_name: str
) -> dict[str, Any]:
    # TODO: types like PostgreSQL json don't support COUNT(DISTINCT)
    col = table_obj.c[column_name]

    total = func.count()
    null_count = total - func.count(col)

    stmt = select(
        total.label("total_rows"),
        null_count.label("null_count"),
        (100.0 * null_count / func.nullif(total, 0)).label("null_pct"),
        func.count(col.distinct()).label("distinct_count"),
    ).select_from(table_obj)

    with engine.connect() as conn:
        row = conn.execute(stmt).one()

    return dict(row._mapping)


def get_text_stats(
    engine: Engine, table_obj: Table, column_name: str
) -> dict[str, Any]:
    col = table_obj.c[column_name]
    length = case((func.trim(col) != "", func.length(col)))
    query = select(
        func.min(length).label("min_length"),
        func.max(length).label("max_length"),
        func.avg(length).label("avg_length"),
        func.count(case((func.trim(col) == "", 1))).label("blank_count"),
    )
    with engine.connect() as conn:
        row = conn.execute(query).one()

    return dict(row._mapping)


def get_numeric_stats(
    engine: Engine, table_obj: Table, column_name: str
) -> dict[str, Any]:
    col = table_obj.c[column_name]
    query = select(
        func.min(col).label("min"),
        func.max(col).label("max"),
        func.avg(col).label("avg"),
    )

    with engine.connect() as conn:
        row = conn.execute(query).one()

    return dict(row._mapping)


def get_date_stats(
    engine: Engine, table_obj: Table, column_name: str
) -> dict[str, Any]:
    col = table_obj.c[column_name]
    query = select(
        func.min(col).label("min"),
        func.max(col).label("max"),
        func.count(case((col > func.current_date(), 1))).label("future_count"),
    )

    with engine.connect() as conn:
        row = conn.execute(query).one()

    stats = dict(row._mapping)
    if stats["min"] is not None:
        stats["span_days"] = (stats["max"] - stats["min"]).days
    else:
        stats["span_days"] = None

    return stats


TYPE_STATS_FUNC = {
    "numeric": get_numeric_stats,
    "text": get_text_stats,
    "date": get_date_stats,
}


def get_type_stats(
    engine: Engine, table_obj: Table, column_name: str, kind: str | None
) -> dict[str, Any] | None:
    if kind is None:
        return None
    stats_func = TYPE_STATS_FUNC[kind]
    return stats_func(engine, table_obj, column_name)


def get_top_values(
    engine: Engine, table_obj: Table, column_name: str, limit: int = 5
) -> list[tuple[Any, int]]:
    # TODO: types like PostgreSQL json don't support GROUP BY
    col = table_obj.c[column_name]
    frequency = func.count().label("frequency")

    stmt = (
        select(col.label("value"), frequency)
        .where(col.is_not(None))
        .group_by(col)
        .order_by(frequency.desc(), col)
        .limit(limit)
    )

    with engine.connect() as conn:
        rows = conn.execute(stmt).all()

    return [(row.value, row.frequency) for row in rows]


def profile_table(
    engine: Engine,
    table_obj: Table,
    top: int = 5,
    columns: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Profile the given columns, in the given order; all of them if None."""
    # PERF: one stats query per column; could be a single SELECT with all columns
    if columns is None:
        selected = list(table_obj.columns)
    else:
        selected = [table_obj.c[name] for name in columns]

    profiles = []
    for col in selected:
        stats = get_column_stats(engine, table_obj, col.name)
        kind = get_column_kind(col)

        profiles.append(
            {
                "name": col.name,
                "type": str(col.type),
                "kind": kind,
                **stats,
                "top_values": get_top_values(engine, table_obj, col.name, limit=top),
                "type_stats": get_type_stats(engine, table_obj, col.name, kind),
                "alerts": get_column_alerts(
                    stats["total_rows"], stats["null_count"], stats["distinct_count"]
                ),
            }
        )

    return profiles


def mask_conn_string(conn_string: str) -> str:
    return make_url(conn_string).render_as_string(hide_password=True)
