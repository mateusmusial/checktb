import pytest

from checktb.logic import find_unknown_columns, get_column_alerts, parse_table_name


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("customers", (None, "customers")),
        ("public.customers", ("public", "customers")),
    ],
)
def test_parse_table_name_valid(name, expected):
    assert parse_table_name(name) == expected


@pytest.mark.parametrize("name", ["", ".", ".customers", "public.", "a.b.c"])
def test_parse_table_name_invalid(name):
    with pytest.raises(ValueError):
        parse_table_name(name)


@pytest.mark.parametrize(
    ("total_rows", "null_count", "distinct_count", "expected"),
    [
        (0, 0, 0, []),
        (5, 5, 0, ["all_null"]),
        (1, 0, 1, []),
        (5, 0, 1, ["constant"]),
        (5, 2, 1, ["constant"]),
        (5, 0, 5, ["possible_key"]),
        (5, 0, 3, []),
    ],
)
def test_get_column_alerts(total_rows, null_count, distinct_count, expected):
    assert get_column_alerts(total_rows, null_count, distinct_count) == expected


@pytest.mark.parametrize(
    ("requested", "unknown"),
    [
        (["id", "city"], []),
        (["id", "foo"], ["foo"]),
        (["foo", "id", "bar"], ["foo", "bar"]),
        (["ID"], ["ID"]),  # names are case-sensitive
    ],
)
def test_find_unknown_columns(requested, unknown):
    assert find_unknown_columns(requested, ["id", "name", "city"]) == unknown
