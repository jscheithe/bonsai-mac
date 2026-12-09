"""shop.catalog: Product and Catalog."""
import dataclasses
import unittest

from shopcheck import mod


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.Product, self.catalog = mod("catalog").Product, mod("catalog").Catalog()

    def test_add_get_contains(self):
        tea = self.Product("tea", "Green tea", 450)
        self.catalog.add(tea)
        self.assertEqual(self.catalog.get("tea"), tea)
        self.assertEqual((tea.sku, tea.name, tea.price), ("tea", "Green tea", 450))
        self.assertIn("tea", self.catalog)
        self.assertNotIn("mug", self.catalog)

    def test_product_is_a_frozen_dataclass(self):
        tea = self.Product(sku="tea", name="Green tea", price=450)
        self.assertTrue(dataclasses.is_dataclass(tea))
        with self.assertRaises(dataclasses.FrozenInstanceError):
            tea.price = 1

    def test_duplicate_sku(self):
        self.catalog.add(self.Product("tea", "Green tea", 450))
        with self.assertRaises(ValueError):
            self.catalog.add(self.Product("tea", "Black tea", 300))
        self.assertEqual(self.catalog.get("tea").name, "Green tea")

    def test_bad_products(self):
        for bad in (self.Product("", "x", 1), self.Product("a", "x", -1), self.Product("b", "x", 2.5),
                    self.Product("c", "x", True), self.Product("d", "x", "100")):
            with self.assertRaises(ValueError, msg=repr(bad)):
                self.catalog.add(bad)
            self.assertNotIn(bad.sku, self.catalog)
        self.catalog.add(self.Product("free", "Sticker", 0))

    def test_unknown_product(self):
        e = mod("errors")
        with self.assertRaises(e.UnknownProduct) as err:
            self.catalog.get("nope")
        self.assertIsInstance(err.exception, KeyError)
