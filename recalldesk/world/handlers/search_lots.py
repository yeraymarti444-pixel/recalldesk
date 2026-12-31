# ruff: noqa: F821 - the world runtime injects ToolError when it executes a handler.


FIELDS = ("lot_id", "sku", "supplier_lot", "parent_lot_id", "expires_on", "on_hand", "status")


def handle(args, db):
    wanted = {k: str(args[k]).strip() for k in ("sku", "supplier_lot") if args.get(k)}
    if not wanted:
        raise ToolError("Give a SKU, a supplier lot, or both.", "invalid_input")
    where = " AND ".join(f"{key} = ?" for key in wanted)
    rows = db.query(f"SELECT * FROM lots WHERE {where} ORDER BY lot_id", tuple(wanted.values()))
    return {"lots": [{f: row[f] for f in FIELDS} for row in rows]}
