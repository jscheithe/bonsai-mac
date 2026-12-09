"""orderdesk: the order desk of a small shop.

Products, stock, price rules and orders live in module-level dictionaries.
All prices and amounts are integer cents. Times come from the clock set with
set_clock() (time.time by default).
"""
import time


class OutOfStock(Exception):
    """An order asked for more of a product than is available."""


class InvalidTransition(Exception):
    """An order cannot go from its current status to the one asked for."""


PRODUCTS = {}   # sku -> {"name": str, "price": int}
STOCK = {}      # sku -> {"on_hand": int, "reserved": int}
RULES = []      # price rule dicts, in the order they were added
ORDERS = {}     # order id -> {"id", "status", "quote", "history"}
CLOCK = [time.time]


def reset():
    """Forget every product, stock level, rule and order; the clock is time.time again."""
    PRODUCTS.clear()
    STOCK.clear()
    del RULES[:]
    ORDERS.clear()
    CLOCK[0] = time.time


def set_clock(clock):
    """Use clock() for the timestamps in order histories."""
    CLOCK[0] = clock


def _is_count(value, minimum):
    return isinstance(value, int) and not isinstance(value, bool) and value >= minimum


# --- products and stock -------------------------------------------------------

def add_product(sku, name, price):
    if not isinstance(sku, str) or not sku:
        raise ValueError("sku must be a non-empty string")
    if not _is_count(price, 0):
        raise ValueError("price must be a whole number of cents, 0 or more")
    if sku in PRODUCTS:
        raise ValueError("duplicate sku: " + sku)
    PRODUCTS[sku] = {"name": name, "price": price}


def add_stock(sku, qty):
    if sku not in PRODUCTS:
        raise KeyError(sku)
    if not _is_count(qty, 1):
        raise ValueError("stock is added in whole units, 1 or more")
    level = STOCK.setdefault(sku, {"on_hand": 0, "reserved": 0})
    level["on_hand"] += qty


def stock_level(sku):
    """(on hand, reserved) for a product; reserved units belong to orders not yet shipped."""
    if sku not in PRODUCTS:
        raise KeyError(sku)
    level = STOCK.get(sku, {"on_hand": 0, "reserved": 0})
    return level["on_hand"], level["reserved"]


# --- price rules --------------------------------------------------------------

def add_rule(rule):
    """Add a price rule. One of:
        {"type": "percent", "sku": S, "percent": P}                    P% off (1-100)
        {"type": "buy_x_get_y", "sku": S, "buy": X, "free": Y}        of every X+Y units, Y are free
        {"type": "bulk", "sku": S, "min_qty": N, "unit_price": U}     from N units on, each costs U
    A rule for a sku that is not (yet) a product is kept; it applies once the product exists.
    """
    kind = rule.get("type")
    if not isinstance(rule.get("sku"), str):
        raise ValueError("a rule needs a sku")
    if kind == "percent":
        if not _is_count(rule.get("percent"), 1) or rule["percent"] > 100:
            raise ValueError("percent must be a whole number from 1 to 100")
    elif kind == "buy_x_get_y":
        if not _is_count(rule.get("buy"), 1) or not _is_count(rule.get("free"), 1):
            raise ValueError("buy and free must be whole numbers, 1 or more")
    elif kind == "bulk":
        if not _is_count(rule.get("min_qty"), 1) or not _is_count(rule.get("unit_price"), 0):
            raise ValueError("min_qty must be 1 or more and unit_price 0 or more")
    else:
        raise ValueError("unknown rule type: %r" % (kind,))
    RULES.append(dict(rule))


def _line_discount(sku, qty, price):
    """The largest discount any rule gives this line (rules never add to a price)."""
    best = 0
    for rule in RULES:
        if rule["sku"] != sku:
            continue
        if rule["type"] == "percent":
            discount = qty * price * rule["percent"] // 100
        elif rule["type"] == "buy_x_get_y":
            discount = qty // (rule["buy"] + rule["free"]) * rule["free"] * price
        else:
            if qty >= rule["min_qty"] and rule["unit_price"] < price:
                discount = qty * (price - rule["unit_price"])
            else:
                discount = 0
        if discount > best:
            best = discount
    return min(best, qty * price)


# --- quotes -------------------------------------------------------------------

def _merge(items):
    """[(sku, qty), ...] -> the same with each sku once, in order of first appearance."""
    items = list(items)
    if not items:
        raise ValueError("an order needs at least one item")
    totals = {}
    order = []
    for sku, qty in items:
        if not _is_count(qty, 1):
            raise ValueError("quantity must be a whole number, 1 or more")
        if sku not in PRODUCTS:
            raise KeyError(sku)
        if sku not in totals:
            totals[sku] = 0
            order.append(sku)
        totals[sku] += qty
    return [(sku, totals[sku]) for sku in order]


def quote(items):
    """Price a list of (sku, qty) pairs. Returns
        {"lines": [{"sku", "qty", "unit_price", "subtotal", "discount", "total"}, ...],
         "subtotal": int, "discount": int, "total": int}
    """
    lines = []
    for sku, qty in _merge(items):
        price = PRODUCTS[sku]["price"]
        subtotal = qty * price
        discount = _line_discount(sku, qty, price)
        lines.append({"sku": sku, "qty": qty, "unit_price": price, "subtotal": subtotal,
                      "discount": discount, "total": subtotal - discount})
    subtotal = sum(line["subtotal"] for line in lines)
    discount = sum(line["discount"] for line in lines)
    return {"lines": lines, "subtotal": subtotal, "discount": discount, "total": subtotal - discount}


# --- orders -------------------------------------------------------------------

def place_order(items):
    """Price the items, reserve their stock and record the order. Returns its id.
    Raises OutOfStock, reserving nothing, if any product lacks the units."""
    q = quote(items)
    for line in q["lines"]:
        on_hand, reserved = stock_level(line["sku"])
        if on_hand - reserved < line["qty"]:
            raise OutOfStock(line["sku"])
    for line in q["lines"]:
        level = STOCK.setdefault(line["sku"], {"on_hand": 0, "reserved": 0})
        level["reserved"] += line["qty"]
    order_id = "O-%04d" % (len(ORDERS) + 1)
    ORDERS[order_id] = {"id": order_id, "status": "placed", "quote": q,
                        "history": [("placed", CLOCK[0]())]}
    return order_id


def _order(order_id):
    if order_id not in ORDERS:
        raise KeyError(order_id)
    return ORDERS[order_id]


def _move(order, allowed_from, status):
    if order["status"] not in allowed_from:
        raise InvalidTransition("%s: %s -> %s" % (order["id"], order["status"], status))
    order["status"] = status
    order["history"].append((status, CLOCK[0]()))


def pay_order(order_id):
    _move(_order(order_id), ("placed",), "paid")


def ship_order(order_id):
    order = _order(order_id)
    _move(order, ("paid",), "shipped")
    for line in order["quote"]["lines"]:
        level = STOCK[line["sku"]]
        level["on_hand"] -= line["qty"]
        level["reserved"] -= line["qty"]


def cancel_order(order_id):
    order = _order(order_id)
    _move(order, ("placed", "paid"), "cancelled")
    for line in order["quote"]["lines"]:
        STOCK[line["sku"]]["reserved"] -= line["qty"]


def order_status(order_id):
    return _order(order_id)["status"]


def order_total(order_id):
    return _order(order_id)["quote"]["total"]


def order_history(order_id):
    """[(status, time), ...], oldest first."""
    return list(_order(order_id)["history"])


def list_orders(status=None):
    """Order ids, oldest first; only those with the given status if one is given."""
    return [oid for oid in sorted(ORDERS) if status is None or ORDERS[oid]["status"] == status]
