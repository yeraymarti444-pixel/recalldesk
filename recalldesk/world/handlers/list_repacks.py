# ruff: noqa: F821 - the world runtime injects ToolError when it executes a handler.


def _get(db, table, key, value):
    value = str(value or "").strip()
    row = db.one(f"SELECT * FROM {table} WHERE {key} = ?", (value,))
    if row is None:
        raise ToolError(f"No {key} {value!r}.", "not_found")
    return row


FIELDS = ("lot_id", "sku", "supplier_lot", "parent_lot_id", "expires_on", "on_hand", "status")


def handle(args, db):
    lot = _get(db, "lots", "lot_id", args.get("lot_id"))
    rows = db.query("SELECT * FROM lots WHERE parent_lot_id = ? ORDER BY lot_id", (lot["lot_id"],))
    return {"lots": [{f: row[f] for f in FIELDS} for row in rows]}
