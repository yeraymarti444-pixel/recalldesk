# ruff: noqa: F821 - the world runtime injects ToolError when it executes a handler.


def _get(db, table, key, value):
    value = str(value or "").strip()
    row = db.one(f"SELECT * FROM {table} WHERE {key} = ?", (value,))
    if row is None:
        raise ToolError(f"No {key} {value!r}.", "not_found")
    return row


def _stopped(db, shipment_id):
    shipment = _get(db, "shipments", "shipment_id", shipment_id)
    sid = shipment["shipment_id"]
    if shipment["status"] != "stopped":
        raise ToolError("Only a stopped shipment can be rebooked or backordered.", "conflict")
    if db.one("SELECT shipment_id FROM shipments WHERE replaces = ?", (sid,)) or db.one(
        "SELECT shipment_id FROM backorders WHERE shipment_id = ?", (sid,)
    ):
        raise ToolError("That shipment has already been dealt with.", "conflict")
    return shipment


def handle(args, db):
    shipment = _stopped(db, args.get("shipment_id"))
    db.execute("INSERT INTO backorders (shipment_id) VALUES (?)", (shipment["shipment_id"],))
    return {"shipment_id": shipment["shipment_id"], "backordered": True}
