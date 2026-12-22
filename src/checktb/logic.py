def parse_table_name(name: str) -> tuple[str | None, str]:
    parts = name.split(".")

    if len(parts) >= 3 or "" in parts:
        raise ValueError(f"invalid table name '{name}'. Use the format [schema.]table")

    if len(parts) == 1:
        return (None, name)

    schema, table = parts
    return schema, table


def find_unknown_columns(requested: list[str], available: list[str]) -> list[str]:
    """Return the requested columns that do not exist, in the requested order."""
    return [name for name in requested if name not in available]


def get_column_alerts(
    total_rows: int, null_count: int, distinct_count: int
) -> list[str]:
    # TODO: possible_key has false positives on small tables and date columns
    if total_rows == 0:
        return []
    if null_count == total_rows:
        return ["all_null"]
    if total_rows == 1:
        return []

    alerts: list[str] = []
    if distinct_count == 1:
        alerts.append("constant")
    if distinct_count == total_rows:
        alerts.append("possible_key")
    return alerts
