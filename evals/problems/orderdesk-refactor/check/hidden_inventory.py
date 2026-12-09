"""shop.inventory: stock, reservations, all-or-nothing changes."""
import unittest

from shopcheck import mod


class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.e = mod("errors")
        self.inv = mod("inventory").Inventory()

    def levels(self, sku):
        return self.inv.on_hand(sku), self.inv.reserved(sku), self.inv.available(sku)

    def test_unknown_sku_is_empty(self):
        self.assertEqual(self.levels("tea"), (0, 0, 0))

    def test_add_stock(self):
        self.inv.add_stock("tea", 3)
        self.inv.add_stock("tea", 2)
        self.assertEqual(self.levels("tea"), (5, 0, 5))
        for bad in (0, -1, 1.5, True):
            with self.assertRaises(ValueError, msg=repr(bad)):
                self.inv.add_stock("tea", bad)
        self.assertEqual(self.inv.on_hand("tea"), 5)

    def test_reserve_adds_up_repeated_skus(self):
        self.inv.add_stock("tea", 5)
        self.inv.reserve([("tea", 2), ("tea", 1)])
        self.assertEqual(self.levels("tea"), (5, 3, 2))
        self.inv.reserve([("tea", 2)])
        self.assertEqual(self.levels("tea"), (5, 5, 0))

    def test_reserve_is_all_or_nothing(self):
        self.inv.add_stock("tea", 5)
        self.inv.add_stock("mug", 1)
        for items in ([("tea", 1), ("mug", 2)], [("tea", 3), ("tea", 3)], [("tea", 1), ("pot", 1)]):
            with self.assertRaises(self.e.OutOfStock, msg=repr(items)):
                self.inv.reserve(items)
        self.assertEqual((self.levels("tea"), self.levels("mug")), ((5, 0, 5), (1, 0, 1)))

    def test_release_and_commit(self):
        self.inv.add_stock("tea", 5)
        self.inv.reserve([("tea", 4)])
        self.inv.release([("tea", 1)])
        self.assertEqual(self.levels("tea"), (5, 3, 2))
        self.inv.commit([("tea", 2), ("tea", 1)])
        self.assertEqual(self.levels("tea"), (2, 0, 2))

    def test_release_or_commit_more_than_reserved(self):
        self.inv.add_stock("tea", 5)
        self.inv.add_stock("mug", 5)
        self.inv.reserve([("tea", 2), ("mug", 1)])
        for change in (self.inv.release, self.inv.commit):
            with self.assertRaises(ValueError):
                change([("tea", 1), ("mug", 2)])
            with self.assertRaises(ValueError):
                change([("pot", 1)])
        self.assertEqual((self.levels("tea"), self.levels("mug")), ((5, 2, 3), (5, 1, 4)))
