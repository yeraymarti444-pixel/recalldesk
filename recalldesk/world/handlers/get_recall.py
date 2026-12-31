# ruff: noqa: F821 - the world runtime injects ToolError when it executes a handler.


def _get(db, table, key, value):
    value = str(value or "").strip()
    row = db.one(f"SELECT * FROM {table} WHERE {key} = ?", (value,))
    if row is None:
        raise ToolError(f"No {key} {value!r}.", "not_found")
    return row


def handle(args, db):
    recall = _get(db, "recalls", "recall_id", args.get("recall_id"))
    return {**recall, "supplier_lots": recall["supplier_lots"].split("|")}
