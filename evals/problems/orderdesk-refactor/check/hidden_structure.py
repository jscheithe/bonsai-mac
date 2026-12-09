"""The package's structure: modules, error classes, layering, I/O and time, abstract bases, the facade."""
import ast
import unittest

from shopcheck import MODULES, calls_named, mod, shop_imports, top_level_imports, tree

# which shop modules each module may import (storage: any; nothing else may import storage)
ALLOWED = {
    "errors": set(),
    "catalog": {"errors"},
    "pricing": {"errors", "catalog"},
    "inventory": {"errors"},
    "orders": {"errors", "catalog", "pricing", "inventory"},
}
FILE_MODULES = {"json", "os", "pathlib", "io", "shutil", "tempfile", "pickle"}


class Structure(unittest.TestCase):
    def test_every_module_imports(self):
        for name in MODULES:
            mod(name)

    def test_error_classes(self):
        e = mod("errors")
        self.assertTrue(issubclass(e.ShopError, Exception))
        expected = {"UnknownProduct": KeyError, "UnknownOrder": KeyError, "InvalidOrder": ValueError,
                    "OutOfStock": None, "InvalidTransition": None}
        for name, also in expected.items():
            cls = getattr(e, name)
            self.assertTrue(issubclass(cls, e.ShopError), name)
            if also:
                self.assertTrue(issubclass(cls, also), name)

    def _layer(self, name):
        mod(name)
        extra = shop_imports(name) - ALLOWED[name]
        self.assertEqual(extra, set(), "shop/%s.py imports %s" % (name, ", ".join(sorted(extra))))

    def test_errors_imports_nothing_from_shop(self):
        self._layer("errors")

    def test_catalog_layer(self):
        self._layer("catalog")

    def test_pricing_layer(self):
        self._layer("pricing")

    def test_inventory_layer(self):
        self._layer("inventory")

    def test_orders_layer_does_not_import_storage(self):
        self._layer("orders")

    def test_only_storage_touches_files(self):
        for name in ("__init__",) + tuple(m for m in MODULES if m != "storage"):
            try:
                found = top_level_imports(name) & FILE_MODULES
            except FileNotFoundError:
                if name == "__init__":
                    continue
                raise
            self.assertEqual(found, set(), "shop/%s.py imports %s" % (name, ", ".join(sorted(found))))
            self.assertEqual(calls_named(name, "open"), [], "shop/%s.py calls open()" % name)
        mod("storage")

    def test_no_clock_of_its_own(self):
        for name in MODULES:
            found = top_level_imports(name) & {"time", "datetime"}
            self.assertEqual(found, set(), "shop/%s.py imports %s" % (name, ", ".join(sorted(found))))

    def test_abstract_bases(self):
        rule, repo = mod("pricing").PricingRule, mod("orders").OrderRepository
        self.assertEqual(set(rule.__abstractmethods__), {"discount"})
        self.assertEqual(set(repo.__abstractmethods__), {"save", "get", "list"})
        for cls in (rule, repo):
            with self.assertRaises(TypeError):
                cls()
        for name in ("PercentOff", "BuyXGetYFree", "BulkPrice"):
            self.assertTrue(issubclass(getattr(mod("pricing"), name), rule), name)
        for name in ("InMemoryOrderRepository", "JsonFileOrderRepository"):
            self.assertTrue(issubclass(getattr(mod("storage"), name), repo), name)

    def test_orderdesk_is_a_thin_layer(self):
        desk = mod("orderdesk")
        e = mod("errors")
        self.assertIs(desk.OutOfStock, e.OutOfStock)
        self.assertIs(desk.InvalidTransition, e.InvalidTransition)
        self.assertTrue(shop_imports("orderdesk"), "orderdesk.py imports nothing from shop")
        arithmetic = (ast.Mult, ast.Div, ast.FloorDiv, ast.Sub, ast.Mod)
        for node in ast.walk(tree("orderdesk")):
            if isinstance(node, ast.BinOp) and isinstance(node.op, arithmetic):
                self.fail("orderdesk.py line %d does arithmetic" % node.lineno)
            if isinstance(node, ast.AugAssign):
                self.fail("orderdesk.py line %d does arithmetic" % node.lineno)

    def test_instances_share_no_state(self):
        catalog, product = mod("catalog").Catalog, mod("catalog").Product
        a, b = catalog(), catalog()
        a.add(product("tea", "Tea", 450))
        self.assertNotIn("tea", b)
        b.add(product("tea", "Tea", 450))        # no duplicate across catalogs
        inv_a, inv_b = mod("inventory").Inventory(), mod("inventory").Inventory()
        inv_a.add_stock("tea", 3)
        self.assertEqual(inv_b.on_hand("tea"), 0)
        calc_a, calc_b = mod("pricing").PriceCalculator(a), mod("pricing").PriceCalculator(b)
        calc_a.add_rule(mod("pricing").PercentOff("tea", 50))
        self.assertEqual(calc_b.quote([("tea", 2)]).discount, 0)
        repo_a = mod("storage").InMemoryOrderRepository()
        repo_b = mod("storage").InMemoryOrderRepository()
        svc = mod("orders").OrderService(calc_a, inv_a, repo_a, lambda: 1)
        order = svc.place([("tea", 1)])
        self.assertEqual(repo_b.list(), [])
        inv_b.add_stock("tea", 3)
        other = mod("orders").OrderService(calc_b, inv_b, repo_b, lambda: 1)
        self.assertEqual(other.place([("tea", 1)]).id, order.id)      # numbering is per repository
