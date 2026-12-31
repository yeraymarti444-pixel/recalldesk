# ruff: noqa: F821 - the world runtime injects ToolError when it executes a handler.


def _get(db, table, key, value):
    value = str(value or "").strip()
    row = db.one(f"SELECT * FROM {table} WHERE {key} = ?", (value,))
    if row is None:
        raise ToolError(f"No {key} {value!r}.", "not_found")
    return row


def handle(args, db):
    lot = _get(db, "lots", "lot_id", args.get("lot_id"))
    return {"shipments": db.query(
        "SELECT * FROM shipments WHERE lot_id = ? ORDER BY shipment_id", (lot["lot_id"],))}
