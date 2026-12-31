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
    lot = _get(db, "lots", "lot_id", args.get("lot_id"))
    old = _get(db, "lots", "lot_id", shipment["lot_id"])
    if lot["sku"] != old["sku"]:
        raise ToolError("The replacement must be the same SKU.", "policy_blocked")
    if lot["status"] != "available":
        raise ToolError("That lot is on hold.", "policy_blocked")
    if _free(db, lot) < shipment["quantity"]:
        raise ToolError("Not enough free stock in that lot.", "conflict")
    new_id = f"{shipment['shipment_id']}-R"
    db.execute(
        "INSERT INTO shipments (shipment_id, customer_id, lot_id, quantity, ships_on, status, replaces) "
        "VALUES (?, ?, ?, ?, ?, 'staged', ?)",
        (new_id, shipment["customer_id"], lot["lot_id"], shipment["quantity"],
         shipment["ships_on"], shipment["shipment_id"]),
    )
    return {"shipment_id": new_id, "lot_id": lot["lot_id"], "status": "staged"}
