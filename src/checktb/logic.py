def parse_table_name(name):
    parts = name.split(".")

    if len(parts) >= 3 or "" in parts:
        raise ValueError(f"invalid table name '{name}'. Use the format [schema.]table")

    if len(parts) == 1:
        return (None, name)

    return tuple(parts)


def get_column_alerts(total_rows, null_count, distinct_count):
    # TODO: possible_key has false positives on small tables and date columns
    if total_rows == 0:
        return []
    if null_count == total_rows:
        return ["all_null"]
    if total_rows == 1:
        return []

    alerts = []
    if distinct_count == 1:
        alerts.append("constant")
    if distinct_count == total_rows:
        alerts.append("possible_key")
    return alerts
