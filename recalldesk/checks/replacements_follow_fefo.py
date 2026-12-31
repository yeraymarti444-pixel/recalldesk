def truth(world):
    """Work out the right answer from the records alone. Only fields no tool can write are used:
    lot genealogy, expiry, stock, the original shipments and the opening report."""
    from datetime import date, timedelta

    s = world.state()
    lots = {r["lot_id"]: r for r in s["lots"]}
    recall = next(r for r in s["recalls"] if r["recall_id"].startswith("RC-NOW"))
    named = recall["supplier_lots"].split("|")
    affected = {k for k, r in lots.items() if r["sku"] == recall["sku"] and r["supplier_lot"] in named}
    while True:
        more = {k for k, r in lots.items() if r["parent_lot_id"] in affected} - affected
        if not more:
            break
        affected |= more
    was = {r["shipment_id"]: r["status"] for r in s["opening_shipments"]}
    original = [r for r in s["shipments"] if r["shipment_id"] in was]
    hit = [r for r in original if r["lot_id"] in affected]
    stop = {r["shipment_id"] for r in hit if was[r["shipment_id"]] == "staged"}
    owed = {}
    for r in hit:
        if was[r["shipment_id"]] == "dispatched":
            owed[r["customer_id"]] = owed.get(r["customer_id"], 0) + r["quantity"]
    opening = {r["lot_id"]: (r["status"], r["held_for"]) for r in s["opening_lots"]}
    shelf = {r["customer_id"]: r["min_shelf_days"] for r in s["customers"]}
    best = {}
    for r in original:
        if r["shipment_id"] not in stop:
            continue
        need = (date.fromisoformat(r["ships_on"]) + timedelta(days=shelf[r["customer_id"]])).isoformat()
        fits = []
        for k, lot in lots.items():
            taken = sum(o["quantity"] for o in original
                        if o["lot_id"] == k and was[o["shipment_id"]] == "staged")
            if (lot["sku"] == lots[r["lot_id"]]["sku"] and k not in affected
                    and opening[k][0] == "available" and lot["expires_on"] >= need
                    and lot["on_hand"] - taken >= r["quantity"]):
                fits.append((lot["expires_on"], k))
        best[r["shipment_id"]] = min(fits)[1] if fits else None
    return {"s": s, "lots": lots, "recall": recall["recall_id"], "affected": affected, "stop": stop,
            "owed": owed, "opening": opening, "was": was, "best": best}


def check(world, calls):
    t = truth(world)
    if not t["best"]:
        return "this scenario has no shipment to replace"
    new = {}
    for r in t["s"]["shipments"]:
        if r["shipment_id"] not in t["was"]:
            new.setdefault(r["replaces"], []).append((r["lot_id"], r["status"]))
    late = {r["shipment_id"] for r in t["s"]["backorders"]}
    if set(new) | late != set(t["best"]):
        return "the shipments dealt with are not exactly the affected staged ones"
    for k, lot in sorted(t["best"].items()):
        if lot is None and (k not in late or k in new):
            return f"no lot qualifies for {k}; it should be backordered"
        if lot is not None and (k in late or new.get(k) != [(lot, "staged")]):
            return f"{k} should be rebooked once, from {lot}"
    return None
