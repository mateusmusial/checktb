import importlib.util

import pytest
from sqlalchemy.exc import NoSuchTableError

from checktb.db import (
    DriverNotInstalledError,
    get_column_kind,
    get_engine,
    get_table,
    mask_conn_string,
    normalize_conn_string,
    profile_table,
    split_password,
    with_password,
)

PG_URL = "postgresql://user:secret@localhost/db"


# --- connection string (no database needed) ---


def test_split_password_removes_password():
    stripped, password = split_password(PG_URL)
    assert password == "secret"
    assert "secret" not in stripped  # regression: url.set(password=None) was a no-op
    assert stripped == "postgresql://user@localhost/db"


def test_split_password_without_password():
    assert split_password("sqlite:///test.db") == ("sqlite:///test.db", None)


def test_with_password_round_trip():
    stripped, password = split_password(PG_URL)
    assert with_password(stripped, password) == PG_URL


def test_with_password_none_keeps_string():
    assert with_password("sqlite:///test.db", None) == "sqlite:///test.db"


def test_mask_conn_string_hides_password():
    assert "secret" not in mask_conn_string(PG_URL)


def test_normalize_makes_sqlite_path_absolute(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    expected = f"sqlite:///{tmp_path.resolve() / 'test.db'}"
    assert normalize_conn_string("sqlite:///test.db") == expected


# --- engine and table ---


def test_get_engine_missing_sqlite_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        get_engine(f"sqlite:///{tmp_path / 'missing.db'}")


def test_get_engine_missing_driver():
    # pymysql is not a dependency of checktb, so its driver should be missing
    if importlib.util.find_spec("pymysql"):
        pytest.skip("pymysql is installed in this environment")
    with pytest.raises(DriverNotInstalledError, match="pymysql"):
        get_engine("mysql+pymysql://user@localhost/db")


def test_get_table_reflects_columns(people):
    # regression: a typo in autoload_with returned a table with no columns
    assert [c.name for c in people.columns] == [
        "id",
        "name",
        "city",
        "age",
        "country",
        "signup_date",
        "notes",
    ]


def test_get_table_not_found(engine):
    with pytest.raises(NoSuchTableError):
        get_table(engine, "missing_table")


@pytest.mark.parametrize(
    ("column", "kind"),
    [
        ("id", "numeric"),
        ("age", "numeric"),
        ("name", "text"),
        ("signup_date", "date"),
    ],
)
def test_get_column_kind(people, column, kind):
    assert get_column_kind(people.c[column]) == kind


# --- profile ---


def test_profile_counts(profiles):
    city = profiles["city"]
    assert city["total_rows"] == 5
    assert city["null_count"] == 1
    assert city["null_pct"] == 20.0
    assert city["distinct_count"] == 3  # Lisbon, Porto and the blank '   '


def test_profile_top_values(profiles):
    assert profiles["city"]["top_values"][0] == ("Lisbon", 2)
    assert profiles["notes"]["top_values"] == []


@pytest.mark.parametrize(
    ("column", "alerts"),
    [
        ("id", ["possible_key"]),
        ("country", ["constant"]),
        ("notes", ["all_null"]),
        ("city", []),
    ],
)
def test_profile_alerts(profiles, column, alerts):
    assert profiles[column]["alerts"] == alerts


def test_profile_numeric_stats(profiles):
    stats = profiles["age"]["type_stats"]
    assert (stats["min"], stats["max"]) == (30, 50)
    assert stats["avg"] == pytest.approx(37.5)  # nulls are ignored by AVG


def test_profile_text_stats(profiles):
    stats = profiles["city"]["type_stats"]
    assert stats["blank_count"] == 1
    assert (stats["min_length"], stats["max_length"]) == (5, 6)  # blank excluded


def test_profile_date_stats(profiles):
    stats = profiles["signup_date"]["type_stats"]
    assert stats["span_days"] == 10
    assert stats["future_count"] == 0


def test_profile_selected_columns(engine, people):
    result = profile_table(engine, people, columns=["city", "id"])
    assert [p["name"] for p in result] == ["city", "id"]  # requested order


def test_profile_all_columns_by_default(engine, people):
    result = profile_table(engine, people)
    assert [p["name"] for p in result] == [c.name for c in people.columns]
