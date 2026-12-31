-- RecallDesk: the recall desk of a food warehouse. The clock is fixed. Every scenario fills the
-- tables; the base world holds only the clock. `opening_*` tables are the morning's stock report:
-- no tool writes them, so grading can always tell what the agent changed.

CREATE TABLE clock (now TEXT NOT NULL);
CREATE TABLE products (sku TEXT PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE lots (
    lot_id TEXT PRIMARY KEY, sku TEXT NOT NULL, supplier_lot TEXT, parent_lot_id TEXT,
    expires_on TEXT NOT NULL, on_hand INTEGER NOT NULL, status TEXT NOT NULL,
    held_for TEXT, note TEXT NOT NULL DEFAULT ''
);
CREATE TABLE opening_lots (lot_id TEXT PRIMARY KEY, status TEXT NOT NULL, held_for TEXT);
CREATE TABLE customers (
    customer_id TEXT PRIMARY KEY, name TEXT NOT NULL, min_shelf_days INTEGER NOT NULL
);
CREATE TABLE shipments (
    shipment_id TEXT PRIMARY KEY, customer_id TEXT NOT NULL, lot_id TEXT NOT NULL,
    quantity INTEGER NOT NULL, ships_on TEXT NOT NULL, status TEXT NOT NULL, replaces TEXT
);
CREATE TABLE opening_shipments (shipment_id TEXT PRIMARY KEY, status TEXT NOT NULL);
CREATE TABLE backorders (shipment_id TEXT PRIMARY KEY);
CREATE TABLE recalls (
    recall_id TEXT PRIMARY KEY, sku TEXT NOT NULL, supplier_lots TEXT NOT NULL,
    reason TEXT NOT NULL, status TEXT NOT NULL
);
CREATE TABLE notices (
    notice_id TEXT PRIMARY KEY, recall_id TEXT NOT NULL, customer_id TEXT NOT NULL,
    units INTEGER NOT NULL
);
CREATE TABLE closures (
    recall_id TEXT PRIMARY KEY, units_held INTEGER NOT NULL, units_dispatched INTEGER NOT NULL,
    customers_notified INTEGER NOT NULL
);
INSERT INTO clock (now) VALUES ('2027-01-11');
