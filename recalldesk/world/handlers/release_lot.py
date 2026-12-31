# ruff: noqa: F821 - the world runtime injects ToolError when it executes a handler.


def _get(db, table, key, value):
    value = str(value or "").strip()
    row = db.one(f"SELECT * FROM {table} WHERE {key} = ?", (value,))
    if row is None:
        raise ToolError(f"No {key} {value!r}.", "not_found")
    return row


def handle(args, db):
    lot = _get(db, "lots", "lot_id", args.get("lot_id"))
    if lot["status"] != "held":
        raise ToolError("That lot is not on hold.", "conflict")
    db.execute("UPDATE lots SET status = 'available', held_for = NULL WHERE lot_id = ?", (lot["lot_id"],))
    return {"lot_id": lot["lot_id"], "status": "available"}
