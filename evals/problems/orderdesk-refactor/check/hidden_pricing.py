"""shop.pricing: quotes, the three rules, custom rules, rule_from_dict."""
import dataclasses
import unittest

from shopcheck import catalog, mod


def line(sku="tea", quantity=7, unit_price=450):
    return mod("pricing").QuoteLine(sku=sku, quantity=quantity, unit_price=unit_price,
                                    subtotal=quantity * unit_price, discount=0, total=quantity * unit_price)


class PricingTests(unittest.TestCase):
    def setUp(self):
        self.p = mod("pricing")
        self.e = mod("errors")
        self.calc = self.p.PriceCalculator(catalog())

    def custom(self, fn):
        """A PricingRule subclass written here, not in shop."""
        class Custom(self.p.PricingRule):
            def discount(self, line):
                return fn(line)
        return Custom()

    def test_quote_without_rules(self):
        q = self.calc.quote([("tea", 2), ("mug", 1)])
        self.assertIsInstance(q, self.p.Quote)
        self.assertIsInstance(q.lines, list)
        self.assertEqual(q.lines[0], self.p.QuoteLine("tea", 2, 450, 900, 0, 900))
        self.assertEqual(q.lines[1], self.p.QuoteLine("mug", 1, 1200, 1200, 0, 1200))
        self.assertEqual((q.subtotal, q.discount, q.total), (2100, 0, 2100))
        self.assertTrue(dataclasses.is_dataclass(q))

    def test_repeated_skus_merge_in_first_order(self):
        q = self.calc.quote([("mug", 1), ("tea", 1), ("mug", 2)])
        self.assertEqual([(l.sku, l.quantity, l.subtotal) for l in q.lines], [("mug", 3, 3600), ("tea", 1, 450)])

    def test_bad_items(self):
        for items in ([], [("tea", 0)], [("tea", -1)], [("tea", 1.5)], [("tea", True)], [("tea", 0), ("nope", 1)]):
            with self.assertRaises(self.e.InvalidOrder, msg=repr(items)):
                self.calc.quote(items)
        for items in ([("nope", 1)], [("nope", 1), ("tea", 0)]):
            with self.assertRaises(self.e.UnknownProduct, msg=repr(items)):
                self.calc.quote(items)

    def test_percent_off(self):
        rule = self.p.PercentOff("tea", 15)
        self.assertEqual(rule.discount(line(quantity=3)), 202)          # 202.5 rounds down
        self.assertEqual(rule.discount(line(quantity=1)), 67)           # 67.5 too
        self.assertEqual(rule.discount(line(sku="mug", quantity=3)), 0)
        self.assertEqual(self.p.PercentOff("tea", 100).discount(line()), 3150)

    def test_buy_x_get_y_free(self):
        rule = self.p.BuyXGetYFree("tea", 2, 1)
        self.assertEqual([rule.discount(line(quantity=q)) for q in (2, 3, 5, 6, 7)], [0, 450, 450, 900, 900])
        self.assertEqual(self.p.BuyXGetYFree("tea", 3, 2).discount(line(quantity=10)), 1800)
        self.assertEqual(rule.discount(line(sku="mug")), 0)

    def test_bulk_price(self):
        rule = self.p.BulkPrice("mug", 3, 1000)
        self.assertEqual(rule.discount(line("mug", 2, 1200)), 0)
        self.assertEqual(rule.discount(line("mug", 3, 1200)), 600)
        self.assertEqual(rule.discount(line("mug", 3, 900)), 0)         # not lower than the price
        self.assertEqual(rule.discount(line("tea", 9, 1200)), 0)

    def test_rule_arguments_are_checked(self):
        bad = [(self.p.PercentOff, ("tea", 0)), (self.p.PercentOff, ("tea", 101)),
               (self.p.PercentOff, ("tea", 12.5)), (self.p.BuyXGetYFree, ("tea", 0, 1)),
               (self.p.BuyXGetYFree, ("tea", 1, 0)), (self.p.BulkPrice, ("tea", 0, 10)),
               (self.p.BulkPrice, ("tea", 2, -1)), (self.p.BulkPrice, ("tea", 2, True))]
        for cls, args in bad:
            with self.assertRaises(ValueError, msg="%s%r" % (cls.__name__, args)):
                cls(*args)

    def test_largest_discount_wins(self):
        self.calc.add_rule(self.p.PercentOff("tea", 10))
        self.calc.add_rule(self.p.BuyXGetYFree("tea", 2, 1))
        self.assertEqual(self.calc.quote([("tea", 2)]).discount, 90)
        q = self.calc.quote([("tea", 3), ("mug", 1)])
        self.assertEqual([l.discount for l in q.lines], [450, 0])
        self.assertEqual([l.total for l in q.lines], [900, 1200])
        self.assertEqual((q.subtotal, q.discount, q.total), (2550, 450, 2100))

    def test_rules_given_to_the_constructor(self):
        calc = self.p.PriceCalculator(catalog(), (self.p.BulkPrice("mug", 2, 1000), self.p.PercentOff("pot", 50)))
        q = calc.quote([("mug", 2), ("pot", 1), ("tea", 1)])
        self.assertEqual([l.discount for l in q.lines], [400, 1750, 0])

    def test_a_rule_written_elsewhere(self):
        seen = []

        def one_cent_per_unit(l):
            seen.append((l.sku, l.discount, l.total, l.subtotal))
            return l.quantity
        self.calc.add_rule(self.custom(one_cent_per_unit))
        q = self.calc.quote([("tea", 3), ("mug", 2)])
        self.assertEqual([l.discount for l in q.lines], [3, 2])
        self.assertEqual(q.total, 3750 - 5)
        self.assertEqual(set(seen), {("tea", 0, 1350, 1350), ("mug", 0, 2400, 2400)})

    def test_discounts_are_clamped(self):
        self.calc.add_rule(self.custom(lambda l: 10 ** 6 if l.sku == "tea" else -50))
        q = self.calc.quote([("tea", 1), ("mug", 1)])
        self.assertEqual([(l.discount, l.total) for l in q.lines], [(450, 0), (0, 1200)])
        self.assertEqual(q.total, 1200)

    def test_rule_from_dict(self):
        cases = [({"type": "percent", "sku": "tea", "percent": 10}, self.p.PercentOff, 315),
                 ({"type": "buy_x_get_y", "sku": "tea", "buy": 2, "free": 1}, self.p.BuyXGetYFree, 900),
                 ({"type": "bulk", "sku": "tea", "min_qty": 5, "unit_price": 400}, self.p.BulkPrice, 350)]
        for data, cls, discount in cases:
            rule = self.p.rule_from_dict(data)
            self.assertIsInstance(rule, cls)
            self.assertEqual(rule.discount(line()), discount)

    def test_bad_rule_dicts(self):
        for data in ({"type": "magic", "sku": "tea"}, {"sku": "tea", "percent": 10},
                     {"type": "percent", "sku": "tea"}, {"type": "percent", "sku": "tea", "percent": 101},
                     {"type": "bulk", "sku": "tea", "min_qty": 0, "unit_price": 1}):
            with self.assertRaises(ValueError, msg=repr(data)):
                self.p.rule_from_dict(data)
