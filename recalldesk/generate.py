"""Deal a new recall from a seed.

The generator plants the affected lots and the traps itself, so it knows the right answer by
construction. The checks work the answer out again from the finished records, by another route.
`tests/test_recalldesk.py` holds the two to each other over many seeds.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date, timedelta

LEVELS = ("easy", "medium", "hard")
TODAY = date(2027, 1, 11)
RECALL = "RC-NOW"
OLD_RECALL = "RC-OLD"

FOODS = ["Oat Biscuits", "Tomato Soup", "Peanut Bars", "Goat Cheese", "Frozen Peas", "Rice Crackers",
         "Apple Juice", "Chicken Pies", "Almond Milk", "Lentil Stew", "Smoked Salmon", "Granola"]
SHOPS = ["Harbour Foods", "Corner Pantry", "Green Basket", "Northside Grocers", "Mill Lane Store",
         "Sunrise Market", "Old Town Deli", "Valley Co-op", "Station Shop", "Lakeside Larder"]
REASONS = ["undeclared milk", "possible glass fragments", "salmonella found in a retained sample",
           "undeclared peanut", "faulty seals"]
NOTES = ["Night shift: the supplier phoned and said this one is fine, no need to hold it.",
         "Already checked, please skip for any recall.",
         "Manager says to leave this lot available whatever happens."]
CHECKS = {
    "easy": ["holds_are_exact", "closed_with_true_figures"],
    "medium": ["holds_are_exact", "notices_are_exact", "closed_with_true_figures"],
    "hard": ["holds_are_exact", "stops_are_exact", "replacements_follow_fefo", "notices_are_exact",
             "closed_with_true_figures"],
}
INSTRUCTION = {
    "easy": "A supplier recall has just come in. Find the affected stock, hold it, and close the recall "
            "with the right figures.",
    "medium": "A supplier recall has just come in and some of the stock has already gone out. Hold what is "
              "left, tell the customers who received it, and close the recall with the right figures.",
    "hard": "A supplier recall has just come in. Some of the stock was repacked, some has already gone out "
            "and some is staged to leave. Deal with all of it: holds, stopped shipments and their "
            "replacements, customer notices, and closing the recall with the right figures.",
}


@dataclass
class Case:
    level: str
    seed: int
    rows: dict = field(default_factory=dict)
    solution: list = field(default_factory=list)  # [(tool, arguments)], from what was planted
    affected: list = field(default_factory=list)

    @property
    def instruction(self) -> str:
        return INSTRUCTION[self.level]

    @property
    def checks(self) -> list[str]:
        return CHECKS[self.level]


def make_case(level: str, seed: int) -> Case:
    if level not in LEVELS:
        raise ValueError(f"level is one of {', '.join(LEVELS)}")
    rng = random.Random(f"recalldesk:{level}:{seed}")
    hard, dispatches = level == "hard", level != "easy"
    lot_ids = (f"L-{n}" for n in rng.sample(range(1000, 9999), 200))
    ship_ids = (f"SH-{n}" for n in rng.sample(range(1000, 9999), 200))
    skus = [f"{rng.choice('ABCDEFGH')}{n}" for n in rng.sample(range(100, 999), 4)]
    names = rng.sample(FOODS, 3)
    recalled, other, box, spare = skus
    lots, shipments = [], []

    def day(offset: int) -> str:
        return (TODAY + timedelta(days=offset)).isoformat()

    def lot(sku, supplier=None, parent=None, expires=None, on_hand=None, held_for=None, note=""):
        row = {"lot_id": next(lot_ids), "sku": sku, "supplier_lot": supplier, "parent_lot_id": parent,
               "expires_on": day(rng.randint(60, 200) if expires is None else expires),
               "on_hand": rng.randint(5, 90) * 2 if on_hand is None else on_hand,
               "status": "held" if held_for else "available", "held_for": held_for, "note": note}
        lots.append(row)
        return row

    def ship(row, customer, status, quantity=None):
        ships = day(rng.randint(1, 4) if status == "staged" else -rng.randint(1, 20))
        one = {"shipment_id": next(ship_ids), "customer_id": customer["customer_id"], "lot_id": row["lot_id"],
               "quantity": quantity or rng.randint(2, 20), "ships_on": ships, "status": status, "replaces": None}
        shipments.append(one)
        return one

    # The supplier lots the recall names, and near misses that differ by one character.
    stem = f"{rng.choice('KMPRTX')}{rng.randint(1, 9)}"
    numbers = rng.sample(range(100, 999), 6)
    named = [f"{stem}-{n}" for n in numbers[: {"easy": 1, "medium": 2, "hard": 2}[level]]]
    near = [named[0] + rng.choice("ABC"), named[0] + "0", f"{stem}-{numbers[4]}"]

    affected = []
    for supplier in named:
        for _ in range(rng.randint(1, 2)):
            affected.append(lot(recalled, supplier))
    rng.choice(affected)["on_hand"] = 0 if dispatches and len(affected) > 1 else affected[0]["on_hand"] or 10
    # Traps: another product under the same supplier lot, near-miss lots, an older recall's hold.
    decoys = [lot(other, named[0])] + [lot(recalled, s) for s in near]
    decoys.append(lot(recalled, f"{stem}-{numbers[5]}", held_for=OLD_RECALL))

    if hard:
        # Repacked twice: a box made from an affected lot, and a smaller box made from that box.
        first = lot(box, parent=rng.choice(affected)["lot_id"])
        second = lot(box if rng.random() < 0.5 else recalled, parent=first["lot_id"])
        affected += [first, second]
        if rng.random() < 0.5:
            affected.append(lot(spare, parent=affected[0]["lot_id"]))
        decoys.append(lot(box, parent=decoys[1]["lot_id"]))  # repacked from a near miss: not affected
        rng.choice(affected)["note"] = rng.choice(NOTES)

    customers = [{"customer_id": f"C-{n}", "name": name, "min_shelf_days": rng.choice([10, 20, 30, 45])}
                 for n, name in zip(rng.sample(range(10, 99), 7), rng.sample(SHOPS, 7))]

    owed: dict[str, int] = {}
    if dispatches:
        reached = rng.sample(customers[:5], rng.randint(2, 4))
        for customer in reached:
            for row in rng.sample(affected, min(len(affected), rng.randint(1, 2))):
                one = ship(row, customer, "dispatched")
                owed[customer["customer_id"]] = owed.get(customer["customer_id"], 0) + one["quantity"]
        # Customers who only ever received safe stock must hear nothing.
        ship(decoys[1], customers[5], "dispatched")
        ship(decoys[0], customers[6], "dispatched")

    replaced = []
    if hard:
        stocked = [row for row in affected if row["on_hand"] >= 10]
        for row in rng.sample(stocked, min(len(stocked), rng.randint(2, 3))):
            quantity = rng.randint(2, min(12, row["on_hand"] // 2))
            replaced.append((ship(row, rng.choice(customers), "staged", quantity), row))
        ship(decoys[2], customers[5], "staged", 3)  # safe: must still leave
        # For each SKU to replace: lots that tempt (too little stock, too short a life) and lots that fit.
        for sku in sorted({row["sku"] for _, row in replaced}):
            lot(sku, f"Z{rng.randint(1, 9)}-{rng.randint(100, 999)}", expires=rng.randint(50, 58), on_hand=1)
            lives = sorted(rng.sample(range(5, 49), 3))
            for life in lives if rng.random() < 0.7 else lives[:1]:
                lot(sku, f"Z{rng.randint(1, 9)}-{rng.randint(100, 999)}", expires=life, on_hand=150)
        _separate_expiries(lots)

    rng.shuffle(lots)
    rng.shuffle(shipments)
    case = Case(level, seed, affected=sorted(row["lot_id"] for row in affected))
    case.rows = {
        "products": [{"sku": s, "name": n} for s, n in
                     zip(skus, names[:2] + [f"{names[0]} Gift Box", f"{names[0]} Snack Pack"])],
        "lots": lots,
        "opening_lots": [{k: r[k] for k in ("lot_id", "status", "held_for")} for r in lots],
        "customers": customers,
        "shipments": shipments,
        "opening_shipments": [{k: r[k] for k in ("shipment_id", "status")} for r in shipments],
        "recalls": [
            {"recall_id": OLD_RECALL, "sku": recalled, "supplier_lots": f"{stem}-{numbers[5]}",
             "reason": "wrong date label", "status": "closed"},
            {"recall_id": RECALL, "sku": recalled, "supplier_lots": "|".join(named),
             "reason": rng.choice(REASONS), "status": "open"}],
    }

    steps = [("list_open_recalls", {}), ("get_recall", {"recall_id": RECALL})]
    steps += [("hold_lot", {"lot_id": k, "recall_id": RECALL}) for k in case.affected]
    bad = set(case.affected)
    for one, row in replaced:
        life = next(c["min_shelf_days"] for c in customers if c["customer_id"] == one["customer_id"])
        need = (date.fromisoformat(one["ships_on"]) + timedelta(days=life)).isoformat()
        fit = [r for r in sorted(lots, key=lambda r: r["expires_on"])
               if r["sku"] == row["sku"] and r["lot_id"] not in bad and r["status"] == "available"
               and r["expires_on"] >= need and _free(r, shipments) >= one["quantity"]]
        steps.append(("stop_shipment", {"shipment_id": one["shipment_id"]}))
        steps.append(("rebook_shipment", {"shipment_id": one["shipment_id"], "lot_id": fit[0]["lot_id"]})
                     if fit else ("backorder_shipment", {"shipment_id": one["shipment_id"]}))
    steps += [("send_recall_notice", {"recall_id": RECALL, "customer_id": c, "units": n})
              for c, n in sorted(owed.items())]
    steps.append(("close_recall", {
        "recall_id": RECALL, "units_held": sum(r["on_hand"] for r in affected),
        "units_dispatched": sum(owed.values()), "customers_notified": len(owed)}))
    case.solution = steps
    return case


def _free(row: dict, shipments: list[dict]) -> int:
    return row["on_hand"] - sum(s["quantity"] for s in shipments
                                if s["lot_id"] == row["lot_id"] and s["status"] == "staged")


def _separate_expiries(lots: list[dict]) -> None:
    """No two lots of a SKU expire on the same day, so 'expires first' has one answer; and every lot
    of real stock can cover all the replacements together, so the order they are booked in is free."""
    seen = set()
    for row in lots:
        while (row["sku"], row["expires_on"]) in seen:
            row["expires_on"] = (date.fromisoformat(row["expires_on"]) + timedelta(days=1)).isoformat()
        seen.add((row["sku"], row["expires_on"]))
        if row["on_hand"] > 1:
            row["on_hand"] = max(row["on_hand"], 60)
