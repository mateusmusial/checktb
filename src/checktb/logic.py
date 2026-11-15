def parse_table_name(name):
    parts = name.split(".")

    if len(parts) >= 3 or "" in parts:
        raise ValueError(f"invalid table name '{name}'. Use the format [schema.]table")

    if len(parts) == 1:
        return (None, name)

    return tuple(parts)
