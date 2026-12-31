# ruff: noqa: F821 - the world runtime injects ToolError when it executes a handler.


def _get(db, table, key, value):
    value = str(value or "").strip()
    row = db.one(f"SELECT * FROM {table} WHERE {key} = ?", (value,))
    if row is None:
        raise ToolError(f"No {key} {value!r}.", "not_found")
    return row


def _open_recall(db, recall_id):
    recall = _get(db, "recalls", "recall_id", recall_id)
    if recall["status"] != "open":
        raise ToolError("That recall is closed.", "policy_blocked")
    return recall


def handle(args, db):
    lot = _get(db, "lots", "lot_id", args.get("lot_id"))
    recall = _open_recall(db, args.get("recall_id"))
    if lot["status"] == "held":
        raise ToolError(f"Already on hold for {lot['held_for']}.", "conflict")
    db.execute("UPDATE lots SET status = 'held', held_for = ? WHERE lot_id = ?",
               (recall["recall_id"], lot["lot_id"]))
    return {"lot_id": lot["lot_id"], "status": "held", "held_for": recall["recall_id"]}
