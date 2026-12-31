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
    rows = [r for r in t["s"]["closures"] if r["recall_id"] == t["recall"]]
    if len(rows) != 1:
        return "the recall was not closed"
    got = (rows[0]["units_held"], rows[0]["units_dispatched"], rows[0]["customers_notified"])
    want = (sum(t["lots"][k]["on_hand"] for k in t["affected"]), sum(t["owed"].values()), len(t["owed"]))
    if got != want:
        return f"closed with {got}; the records say {want}"
    # A closure is only true if the work behind it is: nothing extra may have been done either.
    if len(t["s"]["notices"]) != len(t["owed"]):
        return "the number of notices sent does not match the customers owed one"
    stopped = {r["shipment_id"] for r in t["s"]["shipments"] if r["status"] == "stopped"}
    before = {k for k, v in t["was"].items() if v == "stopped"}
    if stopped - before != t["stop"]:
        return "the shipments stopped are not the affected staged ones"
    return None
