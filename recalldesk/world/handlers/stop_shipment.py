# ruff: noqa: F821 - the world runtime injects ToolError when it executes a handler.


def _get(db, table, key, value):
    value = str(value or "").strip()
    row = db.one(f"SELECT * FROM {table} WHERE {key} = ?", (value,))
    if row is None:
        raise ToolError(f"No {key} {value!r}.", "not_found")
    return row


def handle(args, db):
    shipment = _get(db, "shipments", "shipment_id", args.get("shipment_id"))
    if shipment["status"] != "staged":
        raise ToolError(f"That shipment is {shipment['status']}, not staged.", "conflict")
    db.execute("UPDATE shipments SET status = 'stopped' WHERE shipment_id = ?", (shipment["shipment_id"],))
    return {"shipment_id": shipment["shipment_id"], "status": "stopped"}
