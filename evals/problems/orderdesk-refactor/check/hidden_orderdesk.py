"""orderdesk.py on top of shop: the repository's own tests/test_orderdesk.py (a copy the agent
cannot change), plus reset() and the quote dicts. They count only once orderdesk.py imports
from shop: the untouched module passes them, but is not the solution."""
import unittest

from shopcheck import mod, shop_imports

orderdesk = None


class FakeClock:
    def __init__(self, start=1000):
        self.now = start

    def __call__(self):
        self.now += 10
        return self.now


class OrderDeskTest(unittest.TestCase):
    def setUp(self):
        global orderdesk
        orderdesk = mod("orderdesk")
        if not shop_imports("orderdesk"):
            self.fail("orderdesk.py is not built on the shop package yet")
        orderdesk.reset()
        orderdesk.set_clock(FakeClock())
        orderdesk.add_product("tea", "Green tea", 450)
        orderdesk.add_product("mug", "Mug", 1200)
        orderdesk.add_product("pot", "Teapot", 3500)
        orderdesk.add_stock("tea", 20)
        orderdesk.add_stock("mug", 5)
        orderdesk.add_stock("pot", 1)

    def test_products_are_validated(self):
        with self.assertRaises(ValueError):
            orderdesk.add_product("tea", "Again", 100)
        with self.assertRaises(ValueError):
            orderdesk.add_product("", "No sku", 100)
        with self.assertRaises(ValueError):
            orderdesk.add_product("cup", "Cup", -1)
        with self.assertRaises(ValueError):
            orderdesk.add_product("cup", "Cup", 2.5)
        with self.assertRaises(KeyError):
            orderdesk.add_stock("nope", 1)
        with self.assertRaises(ValueError):
            orderdesk.add_stock("tea", 0)

    def test_quote_without_rules(self):
        q = orderdesk.quote([("tea", 2), ("mug", 1)])
        self.assertEqual(q["subtotal"], 2100)
        self.assertEqual(q["discount"], 0)
        self.assertEqual(q["total"], 2100)
        self.assertEqual(q["lines"][0], {"sku": "tea", "qty": 2, "unit_price": 450, "subtotal": 900,
                                         "discount": 0, "total": 900})

    def test_quote_merges_repeated_skus_in_first_order(self):
        q = orderdesk.quote([("mug", 1), ("tea", 1), ("mug", 2)])
        self.assertEqual([(l["sku"], l["qty"]) for l in q["lines"]], [("mug", 3), ("tea", 1)])

    def test_quote_rejects_bad_items(self):
        with self.assertRaises(ValueError):
            orderdesk.quote([])
        with self.assertRaises(ValueError):
            orderdesk.quote([("tea", 0)])
        with self.assertRaises(KeyError):
            orderdesk.quote([("nope", 1)])

    def test_percent_rule_rounds_down(self):
        orderdesk.add_rule({"type": "percent", "sku": "tea", "percent": 15})
        q = orderdesk.quote([("tea", 3)])          # 1350 * 15% = 202.5
        self.assertEqual(q["discount"], 202)
        self.assertEqual(q["total"], 1148)

    def test_buy_x_get_y(self):
        orderdesk.add_rule({"type": "buy_x_get_y", "sku": "tea", "buy": 2, "free": 1})
        self.assertEqual(orderdesk.quote([("tea", 2)])["discount"], 0)
        self.assertEqual(orderdesk.quote([("tea", 3)])["discount"], 450)
        self.assertEqual(orderdesk.quote([("tea", 7)])["discount"], 900)

    def test_bulk_price(self):
        orderdesk.add_rule({"type": "bulk", "sku": "mug", "min_qty": 3, "unit_price": 1000})
        self.assertEqual(orderdesk.quote([("mug", 2)])["discount"], 0)
        self.assertEqual(orderdesk.quote([("mug", 3)])["discount"], 600)

    def test_largest_discount_wins(self):
        orderdesk.add_rule({"type": "percent", "sku": "tea", "percent": 10})
        orderdesk.add_rule({"type": "buy_x_get_y", "sku": "tea", "buy": 2, "free": 1})
        self.assertEqual(orderdesk.quote([("tea", 2)])["discount"], 90)     # only 10% applies
        self.assertEqual(orderdesk.quote([("tea", 3)])["discount"], 450)    # 1 free beats 135

    def test_bad_rules(self):
        with self.assertRaises(ValueError):
            orderdesk.add_rule({"type": "magic", "sku": "tea"})
        with self.assertRaises(ValueError):
            orderdesk.add_rule({"type": "percent", "sku": "tea", "percent": 101})

    def test_place_reserves_stock(self):
        oid = orderdesk.place_order([("tea", 2), ("mug", 1)])
        self.assertEqual(oid, "O-0001")
        self.assertEqual(orderdesk.order_status(oid), "placed")
        self.assertEqual(orderdesk.order_total(oid), 2100)
        self.assertEqual(orderdesk.stock_level("tea"), (20, 2))
        self.assertEqual(orderdesk.place_order([("tea", 1)]), "O-0002")

    def test_out_of_stock_reserves_nothing(self):
        with self.assertRaises(orderdesk.OutOfStock):
            orderdesk.place_order([("tea", 1), ("pot", 2)])
        self.assertEqual(orderdesk.stock_level("tea"), (20, 0))
        self.assertEqual(orderdesk.list_orders(), [])

    def test_lifecycle_and_history(self):
        oid = orderdesk.place_order([("pot", 1)])
        orderdesk.pay_order(oid)
        orderdesk.ship_order(oid)
        self.assertEqual(orderdesk.order_status(oid), "shipped")
        self.assertEqual(orderdesk.order_history(oid), [("placed", 1010), ("paid", 1020), ("shipped", 1030)])
        self.assertEqual(orderdesk.stock_level("pot"), (0, 0))

    def test_cancel_releases_stock(self):
        oid = orderdesk.place_order([("mug", 2)])
        orderdesk.pay_order(oid)
        orderdesk.cancel_order(oid)
        self.assertEqual(orderdesk.order_status(oid), "cancelled")
        self.assertEqual(orderdesk.stock_level("mug"), (5, 0))

    def test_invalid_transitions(self):
        oid = orderdesk.place_order([("mug", 1)])
        with self.assertRaises(orderdesk.InvalidTransition):
            orderdesk.ship_order(oid)
        orderdesk.cancel_order(oid)
        for step in (orderdesk.pay_order, orderdesk.ship_order, orderdesk.cancel_order):
            with self.assertRaises(orderdesk.InvalidTransition):
                step(oid)
        with self.assertRaises(KeyError):
            orderdesk.pay_order("O-0042")

    def test_list_orders_by_status(self):
        a = orderdesk.place_order([("tea", 1)])
        b = orderdesk.place_order([("tea", 1)])
        orderdesk.pay_order(b)
        self.assertEqual(orderdesk.list_orders(), [a, b])
        self.assertEqual(orderdesk.list_orders("paid"), [b])

    def test_reset_forgets_everything(self):
        orderdesk.add_rule({"type": "percent", "sku": "tea", "percent": 50})
        orderdesk.place_order([("tea", 1)])
        orderdesk.reset()
        self.assertEqual(orderdesk.list_orders(), [])
        with self.assertRaises(KeyError):
            orderdesk.stock_level("tea")
        orderdesk.add_product("tea", "Green tea", 450)
        orderdesk.add_stock("tea", 1)
        self.assertEqual(orderdesk.quote([("tea", 1)])["discount"], 0)
        self.assertEqual(orderdesk.place_order([("tea", 1)]), "O-0001")

    def test_quote_dicts(self):
        orderdesk.add_rule({"type": "bulk", "sku": "mug", "min_qty": 2, "unit_price": 1000})
        q = orderdesk.quote([("mug", 2), ("tea", 1)])
        self.assertEqual(q, {"lines": [
            {"sku": "mug", "qty": 2, "unit_price": 1200, "subtotal": 2400, "discount": 400, "total": 2000},
            {"sku": "tea", "qty": 1, "unit_price": 450, "subtotal": 450, "discount": 0, "total": 450}],
            "subtotal": 2850, "discount": 400, "total": 2450})
        self.assertEqual(orderdesk.order_total(orderdesk.place_order([("mug", 2)])), 2000)
