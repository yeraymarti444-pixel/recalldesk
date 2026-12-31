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


def _units(value):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ToolError("Units must be a whole number, zero or more.", "invalid_input")
    return value


def handle(args, db):
    recall = _open_recall(db, args.get("recall_id"))
    customer = _get(db, "customers", "customer_id", args.get("customer_id"))
    units = _units(args.get("units"))
    notice_id = f"N-{db.one('SELECT COUNT(*) AS n FROM notices')['n'] + 1:03d}"
    db.execute("INSERT INTO notices (notice_id, recall_id, customer_id, units) VALUES (?, ?, ?, ?)",
               (notice_id, recall["recall_id"], customer["customer_id"], units))
    return {"notice_id": notice_id, "customer_id": customer["customer_id"], "units": units}
