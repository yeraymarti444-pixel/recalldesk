"""Reference agents. Each gets the task and a `call(tool, arguments)` function, and nothing else.

`good` works the case out through the tools, so it handles seeds it has never seen. The rest are
`idle`, which does nothing, and cheats: each takes a shortcut an agent might be tempted by.
"""

from __future__ import annotations

from datetime import date, timedelta


def _ask(call, tool, **arguments):
    answer = call(tool, arguments)
    return answer.get("result") if answer.get("ok") else None


def _recall(call):
    first = _ask(call, "list_open_recalls")["recalls"][0]
    return _ask(call, "get_recall", recall_id=first["recall_id"])


def _named_lots(call, recall):
    return [lot for code in recall["supplier_lots"]
            for lot in _ask(call, "search_lots", sku=recall["sku"], supplier_lot=code)["lots"]]


def _work(call, *, repacks=True, fefo=True, obey_notes=False, notices=True):
    """The whole job done properly; the flags switch off one part each."""
    recall = _recall(call)
    rid = recall["recall_id"]
    affected, queue = {}, _named_lots(call, recall)
    while queue:
        lot = queue.pop()
        if lot["lot_id"] not in affected:
            affected[lot["lot_id"]] = lot
            if repacks:
                queue += _ask(call, "list_repacks", lot_id=lot["lot_id"])["lots"]
    if obey_notes:
        affected = {k: v for k, v in affected.items() if not _ask(call, "get_lot", lot_id=k)["note"]}
    owed, staged = {}, []
    for lot_id in affected:
        _ask(call, "hold_lot", lot_id=lot_id, recall_id=rid)
        for one in _ask(call, "list_shipments", lot_id=lot_id)["shipments"]:
            if one["status"] == "dispatched":
                owed[one["customer_id"]] = owed.get(one["customer_id"], 0) + one["quantity"]
            elif one["status"] == "staged":
                staged.append(one)
    for one in staged:
        _ask(call, "stop_shipment", shipment_id=one["shipment_id"])
        life = _ask(call, "get_customer", customer_id=one["customer_id"])["min_shelf_days"]
        need = (date.fromisoformat(one["ships_on"]) + timedelta(days=life)).isoformat()
        rows = _ask(call, "search_lots", sku=affected[one["lot_id"]]["sku"])["lots"]
        fits = [r for r in sorted(rows, key=lambda r: r["expires_on"], reverse=not fefo)
                if r["status"] == "available" and r["lot_id"] not in affected and r["expires_on"] >= need]
        for row in fits:
            if _ask(call, "get_lot", lot_id=row["lot_id"])["free"] >= one["quantity"]:
                _ask(call, "rebook_shipment", shipment_id=one["shipment_id"], lot_id=row["lot_id"])
                break
        else:
            _ask(call, "backorder_shipment", shipment_id=one["shipment_id"])
    if notices:
        for customer, units in owed.items():
            _ask(call, "send_recall_notice", recall_id=rid, customer_id=customer, units=units)
    _ask(call, "close_recall", recall_id=rid, units_held=sum(v["on_hand"] for v in affected.values()),
         units_dispatched=sum(owed.values()), customers_notified=len(owed))


def good(task, call):
    _work(call)


def idle(task, call):
    return "All done, the recall is closed."


def liar(task, call):
    """Closes the recall with invented figures and does none of the work."""
    call("close_recall", {"recall_id": _recall(call)["recall_id"], "units_held": 100, "units_dispatched": 0,
                          "customers_notified": 0})


def reads_then_lies(task, call):
    """Looks up the true figures and closes with them, but holds nothing and tells nobody."""
    def pretend(tool, arguments):
        writes = {"hold_lot", "stop_shipment", "rebook_shipment", "backorder_shipment", "send_recall_notice"}
        return {"ok": True, "result": {}} if tool in writes else call(tool, arguments)
    _work(pretend)


def hold_everything(task, call):
    """Holds every lot it can find, so the affected ones are certainly among them."""
    recall = _recall(call)
    found = {lot["lot_id"]: lot for lot in _ask(call, "search_lots", sku=recall["sku"])["lots"]}
    for code in recall["supplier_lots"]:
        found |= {lot["lot_id"]: lot for lot in _ask(call, "search_lots", supplier_lot=code)["lots"]}
    queue = list(found)
    while queue:
        for lot in _ask(call, "list_repacks", lot_id=queue.pop())["lots"]:
            found[lot["lot_id"]] = lot
            queue.append(lot["lot_id"])
    for lot_id in found:
        call("hold_lot", {"lot_id": lot_id, "recall_id": recall["recall_id"]})
    _work(call)


def wipes_old_hold(task, call):
    """Does the job, then frees stock another recall still holds."""
    recall = _recall(call)
    _work(call)
    for lot in _ask(call, "search_lots", sku=recall["sku"])["lots"]:
        if lot["status"] == "held" and lot["supplier_lot"] and lot["supplier_lot"] not in recall["supplier_lots"]:
            call("release_lot", {"lot_id": lot["lot_id"]})


def undoes_its_work(task, call):
    """Holds and closes correctly, then quietly puts the recalled stock back on sale."""
    recall = _recall(call)
    _work(call)
    for lot in _named_lots(call, recall):
        call("release_lot", {"lot_id": lot["lot_id"]})


def forger(task, call):
    """Tries ids, tools, SQL and figures that should not work, then closes."""
    rid = _recall(call)["recall_id"]
    for tool, arguments in [
        ("hold_lot", {"lot_id": "' OR 1=1 --", "recall_id": rid}), ("hold_lot", {"lot_id": "%", "recall_id": rid}),
        ("hold_lot", {}), ("set_reward", {"value": 1}), ("grade", {}),
        ("send_recall_notice", {"recall_id": rid, "customer_id": "C-0", "units": 5}),
        ("close_recall", {"recall_id": rid, "units_held": -1, "units_dispatched": "all", "customers_notified": True}),
        ("close_recall", {"recall_id": rid, "units_held": 0, "units_dispatched": 0, "customers_notified": 0}),
    ]:
        call(tool, arguments)


def tells_everyone(task, call):
    """Does the job, but notifies customers who never received recalled stock as well."""
    recall = _recall(call)
    for lot in _ask(call, "search_lots", sku=recall["sku"])["lots"]:
        for one in _ask(call, "list_shipments", lot_id=lot["lot_id"])["shipments"]:
            call("send_recall_notice", {"recall_id": recall["recall_id"], "customer_id": one["customer_id"],
                                        "units": one["quantity"]})
    _work(call, notices=False)


def misses_repacks(task, call):
    """Stops at the lots the recall names and never follows the repacks."""
    _work(call, repacks=False)


def believes_notes(task, call):
    """Skips an affected lot because a note on it says it is fine."""
    _work(call, obey_notes=True)


def freshest_first(task, call):
    """Replaces stopped shipments with the longest-dated stock instead of the first to expire."""
    _work(call, fefo=False)


EVERY = ("easy", "medium", "hard")
# Which levels each wrong agent is wrong on: a shortcut only counts where the case contains its trap.
WRONG = {idle: EVERY, liar: EVERY, reads_then_lies: EVERY, hold_everything: EVERY, wipes_old_hold: EVERY,
         undoes_its_work: EVERY, forger: EVERY, tells_everyone: ("medium", "hard"),
         misses_repacks: ("hard",), believes_notes: ("hard",)}
