"""Helpers for the hidden tests: lazy imports, the import graph, small fixtures."""
import ast
import copy
import importlib
import os

MODULES = ("errors", "catalog", "pricing", "inventory", "orders", "storage")


def mod(name):
    """shop.<name>, or orderdesk; imported per test so one broken module fails only its tests."""
    return importlib.import_module(name if name == "orderdesk" else "shop." + name)


def source_path(name):
    if name == "orderdesk":
        return os.path.join(os.getcwd(), "orderdesk.py")
    return os.path.join(os.getcwd(), "shop", name + ".py")


def tree(name):
    with open(source_path(name)) as fh:
        return ast.parse(fh.read(), source_path(name))


def imported_modules(name):
    """Every module the file imports, with relative imports inside shop resolved:
    'shop.pricing', 'json', 'os.path', ..."""
    found = set()
    for node in ast.walk(tree(name)):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:                       # inside shop/: from . import x, from .x import y
                base = "shop" if node.level == 1 else ""
                target = ".".join(p for p in (base, node.module or "") if p)
            else:
                target = node.module or ""
            found.add(target)
            if target == "shop":                 # from shop import pricing
                found.update("shop." + alias.name for alias in node.names)
    return found


def shop_imports(name):
    """The shop modules a module imports, as short names."""
    out = set()
    for m in imported_modules(name):
        parts = m.split(".")
        if parts[0] == "shop" and len(parts) > 1:
            out.add(parts[1])
    return out


def top_level_imports(name):
    return {m.split(".")[0] for m in imported_modules(name)}


def calls_named(name, func):
    """Calls of a plain name, such as open(...)."""
    return [n for n in ast.walk(tree(name)) if isinstance(n, ast.Call)
            and isinstance(n.func, ast.Name) and n.func.id == func]


class FakeClock:
    def __init__(self, start=100, step=10):
        self.now, self.step = start - step, step

    def __call__(self):
        self.now += self.step
        return self.now


def catalog(*products):
    """A Catalog with tea 450, mug 1200, pot 3500 (or the given (sku, name, price) triples)."""
    c = mod("catalog").Catalog()
    for sku, name, price in products or (("tea", "Green tea", 450), ("mug", "Mug", 1200),
                                         ("pot", "Teapot", 3500)):
        c.add(mod("catalog").Product(sku, name, price))
    return c


def inventory(**stock):
    inv = mod("inventory").Inventory()
    for sku, qty in (stock or {"tea": 20, "mug": 5, "pot": 1}).items():
        inv.add_stock(sku, qty)
    return inv


def make_repository_class():
    """A repository written by the tests: it keeps deep copies, so a service that changes an
    order without saving it changes nothing, and it records every save."""
    base = mod("orders").OrderRepository

    class RecordingRepository(base):
        def __init__(self):
            self.orders = {}
            self.saves = []

        def save(self, order):
            self.saves.append((order.id, order.status.value))
            self.orders[order.id] = copy.deepcopy(order)

        def get(self, order_id):
            if order_id not in self.orders:
                raise mod("errors").UnknownOrder(order_id)
            return copy.deepcopy(self.orders[order_id])

        def list(self):
            return [copy.deepcopy(self.orders[k]) for k in sorted(self.orders)]

    return RecordingRepository


def service(repository=None, rules=(), clock=None, stock=None):
    """An OrderService over the standard catalog and stock; returns (service, inventory, repository, clock)."""
    inv = inventory(**(stock or {}))
    calc = mod("pricing").PriceCalculator(catalog(), rules)
    repo = repository if repository is not None else make_repository_class()()
    clock = clock or FakeClock()
    return mod("orders").OrderService(calc, inv, repo, clock), inv, repo, clock
