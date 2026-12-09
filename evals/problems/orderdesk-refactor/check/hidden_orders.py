"""shop.orders: statuses, the service's life cycle, ids, and any repository."""
import dataclasses
import unittest

from shopcheck import FakeClock, catalog, make_repository_class, mod, service


class OrderTests(unittest.TestCase):
    def setUp(self):
        self.e, self.o = mod("errors"), mod("orders")
        self.svc, self.inv, self.repo, self.clock = service()
        self.S = self.o.OrderStatus

    def stock(self, sku):
        return self.inv.on_hand(sku), self.inv.reserved(sku)

    def test_statuses(self):
        self.assertEqual([(s.name, s.value) for s in self.S],
                         [("PLACED", "placed"), ("PAID", "paid"), ("SHIPPED", "shipped"), ("CANCELLED", "cancelled")])

    def test_place(self):
        order = self.svc.place([("tea", 2), ("mug", 1), ("tea", 1)])
        self.assertTrue(dataclasses.is_dataclass(order))
        self.assertEqual((order.id, order.status, order.history), ("O-0001", self.S.PLACED, [("placed", 100)]))
        self.assertEqual(order.quote, mod("pricing").PriceCalculator(catalog()).quote([("tea", 3), ("mug", 1)]))
        self.assertEqual((order.quote.total, [l.quantity for l in order.quote.lines]), (2550, [3, 1]))
        self.assertEqual((self.stock("tea"), self.stock("mug")), ((20, 3), (5, 1)))
        self.assertEqual(self.repo.saves, [("O-0001", "placed")])
        self.assertEqual(self.svc.get("O-0001"), order)

    def test_ids_count_up(self):
        ids = [self.svc.place([("tea", 1)]).id for _ in range(3)]
        self.assertEqual(ids, ["O-0001", "O-0002", "O-0003"])

    def test_ids_continue_after_the_highest_in_the_repository(self):
        first = self.svc.place([("tea", 1)])
        moved = dataclasses.replace(first, id="O-0041")
        self.repo.save(moved)
        self.assertEqual(self.svc.place([("tea", 1)]).id, "O-0042")

    def test_failed_place_changes_nothing(self):
        for items, error in (([("tea", 1), ("pot", 2)], self.e.OutOfStock), ([], self.e.InvalidOrder),
                             ([("tea", 0)], self.e.InvalidOrder), ([("nope", 1)], self.e.UnknownProduct)):
            with self.assertRaises(error, msg=repr(items)):
                self.svc.place(items)
        self.assertEqual((self.stock("tea"), self.stock("pot")), ((20, 0), (1, 0)))
        self.assertEqual(self.repo.saves, [])
        self.assertEqual(self.svc.place([("pot", 1)]).id, "O-0001")

    def test_pay_and_ship(self):
        oid = self.svc.place([("pot", 1), ("tea", 2)]).id
        paid = self.svc.pay(oid)
        self.assertEqual((paid.status, self.stock("pot")), (self.S.PAID, (1, 1)))
        shipped = self.svc.ship(oid)
        self.assertEqual(shipped.status, self.S.SHIPPED)
        self.assertEqual(shipped.history, [("placed", 100), ("paid", 110), ("shipped", 120)])
        self.assertEqual((self.stock("pot"), self.stock("tea")), ((0, 0), (18, 0)))
        self.assertEqual(self.svc.get(oid), shipped)

    def test_cancel_releases_stock(self):
        a = self.svc.place([("mug", 2)]).id
        b = self.svc.place([("mug", 3)]).id
        self.svc.pay(b)
        self.assertEqual(self.svc.cancel(a).status, self.S.CANCELLED)
        self.assertEqual(self.svc.cancel(b).history[-1], ("cancelled", 140))
        self.assertEqual(self.stock("mug"), (5, 0))

    def test_invalid_moves_change_nothing(self):
        placed = self.svc.place([("tea", 1)]).id
        paid = self.svc.place([("tea", 1)]).id
        self.svc.pay(paid)
        shipped = self.svc.place([("tea", 1)]).id
        self.svc.pay(shipped)
        self.svc.ship(shipped)
        cancelled = self.svc.place([("tea", 1)]).id
        self.svc.cancel(cancelled)
        before = ([self.svc.get(i) for i in (placed, paid, shipped, cancelled)], self.stock("tea"),
                  len(self.repo.saves))
        moves = [(self.svc.ship, placed), (self.svc.pay, paid), (self.svc.pay, shipped),
                 (self.svc.ship, shipped), (self.svc.cancel, shipped), (self.svc.pay, cancelled),
                 (self.svc.ship, cancelled), (self.svc.cancel, cancelled)]
        for move, oid in moves:
            with self.assertRaises(self.e.InvalidTransition, msg="%s %s" % (move.__name__, oid)):
                move(oid)
        after = ([self.svc.get(i) for i in (placed, paid, shipped, cancelled)], self.stock("tea"),
                 len(self.repo.saves))
        self.assertEqual(before, after)

    def test_unknown_order(self):
        for call in (self.svc.get, self.svc.pay, self.svc.ship, self.svc.cancel):
            with self.assertRaises(self.e.UnknownOrder):
                call("O-0009")

    def test_every_change_is_saved_to_any_repository(self):
        repo = make_repository_class()()
        svc, inv, _, _ = service(repository=repo)
        oid = svc.place([("tea", 2)]).id
        svc.pay(oid)
        svc.ship(oid)
        self.assertEqual(repo.saves, [(oid, "placed"), (oid, "paid"), (oid, "shipped")])
        self.assertEqual(repo.orders[oid].history, [("placed", 100), ("paid", 110), ("shipped", 120)])

    def test_the_service_reads_the_repository_every_time(self):
        repo = make_repository_class()()
        clock = FakeClock(start=7, step=1)
        svc, inv, _, _ = service(repository=repo, clock=clock)
        oid = svc.place([("tea", 1)]).id
        changed = repo.get(oid)
        changed.status = self.S.PAID                 # paid elsewhere, by another service
        changed.history.append(("paid", 8))
        repo.save(changed)
        clock.now = 8
        self.assertEqual(svc.ship(oid).history, [("placed", 7), ("paid", 8), ("shipped", 9)])
