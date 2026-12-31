# ruff: noqa: F821 - the world runtime injects ToolError when it executes a handler.


def _get(db, table, key, value):
    value = str(value or "").strip()
    row = db.one(f"SELECT * FROM {table} WHERE {key} = ?", (value,))
    if row is None:
        raise ToolError(f"No {key} {value!r}.", "not_found")
    return row


def _free(db, lot):
    row = db.one(
        "SELECT COALESCE(SUM(quantity), 0) AS n FROM shipments WHERE lot_id = ? AND status = 'staged'",
        (lot["lot_id"],),
    )
    return lot["on_hand"] - int(row["n"])


def handle(args, db):
    lot = _get(db, "lots", "lot_id", args.get("lot_id"))
    return {**lot, "free": _free(db, lot)}
