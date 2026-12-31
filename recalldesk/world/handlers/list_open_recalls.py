# ruff: noqa: F821 - the world runtime injects ToolError when it executes a handler.


def handle(args, db):
    return {"today": db.one("SELECT now FROM clock")["now"], "recalls": db.query(
        "SELECT recall_id, sku FROM recalls WHERE status = 'open' ORDER BY recall_id")}
