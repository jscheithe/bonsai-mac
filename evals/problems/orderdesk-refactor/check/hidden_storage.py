"""shop.storage: the in-memory and the JSON file repository."""
import json
import os
import pathlib
import shutil
import tempfile
import unittest

from shopcheck import mod, service


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.e, self.o, self.p, self.s = mod("errors"), mod("orders"), mod("pricing"), mod("storage")
        self.tmp = tempfile.mkdtemp(prefix="shop-check-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.path = os.path.join(self.tmp, "orders.json")

    def order(self, oid, status="placed", total=900):
        q = self.p.Quote(lines=[self.p.QuoteLine(sku="tea", quantity=2, unit_price=450, subtotal=900,
                                                 discount=900 - total, total=total)],
                         subtotal=900, discount=900 - total, total=total)
        return self.o.Order(id=oid, status=self.o.OrderStatus(status), quote=q, history=[("placed", 1.5)])

    def check_repository(self, repo, again):
        self.assertEqual(repo.list(), [])
        with self.assertRaises(self.e.UnknownOrder):
            repo.get("O-0001")
        b, a = self.order("O-0002"), self.order("O-0001")
        repo.save(b)
        repo.save(a)
        self.assertEqual([o.id for o in again().list()], ["O-0001", "O-0002"])
        paid = self.order("O-0002", "paid", 810)
        paid.history.append(("paid", 2))
        repo.save(paid)
        self.assertEqual(again().list(), [a, paid])
        self.assertEqual(again().get("O-0002"), paid)

    def test_in_memory(self):
        repo = self.s.InMemoryOrderRepository()
        self.check_repository(repo, lambda: repo)

    def test_json_file(self):
        repo = self.s.JsonFileOrderRepository(self.path)
        self.check_repository(repo, lambda: self.s.JsonFileOrderRepository(self.path))

    def test_json_missing_file_and_path_object(self):
        repo = self.s.JsonFileOrderRepository(pathlib.Path(self.path))
        self.assertEqual(repo.list(), [])
        self.assertFalse(os.path.exists(self.path))
        repo.save(self.order("O-0001"))
        with open(self.path) as fh:
            json.load(fh)                        # one JSON document

    def test_json_round_trip_types(self):
        repo = self.s.JsonFileOrderRepository(self.path)
        saved = self.order("O-0007", "paid", 810)
        saved.history.append(("paid", 2))
        repo.save(saved)
        back = self.s.JsonFileOrderRepository(self.path).get("O-0007")
        self.assertEqual(back, saved)
        self.assertIs(back.status, self.o.OrderStatus.PAID)
        self.assertIsInstance(back.quote, self.p.Quote)
        self.assertIsInstance(back.quote.lines[0], self.p.QuoteLine)
        self.assertEqual(back.history, [("placed", 1.5), ("paid", 2)])
        self.assertIsInstance(back.history[1], tuple)

    def test_two_json_repositories_on_one_file(self):
        one = self.s.JsonFileOrderRepository(self.path)
        two = self.s.JsonFileOrderRepository(self.path)
        one.save(self.order("O-0001"))
        two.save(self.order("O-0002"))
        self.assertEqual([o.id for o in one.list()], ["O-0001", "O-0002"])

    def test_in_memory_repositories_are_separate(self):
        one, two = self.s.InMemoryOrderRepository(), self.s.InMemoryOrderRepository()
        one.save(self.order("O-0001"))
        self.assertEqual(two.list(), [])

    def test_a_service_on_a_json_file_survives_a_restart(self):
        svc, inv, _, clock = service(repository=self.s.JsonFileOrderRepository(self.path),
                                     rules=[self.p.PercentOff("tea", 10)])
        first = svc.place([("tea", 3)]).id
        svc.pay(first)
        svc2, _, _, _ = service(repository=self.s.JsonFileOrderRepository(self.path))
        order = svc2.get(first)
        self.assertEqual((order.status, order.quote.discount, order.quote.total), (self.o.OrderStatus.PAID, 135, 1215))
        self.assertEqual(order.history, [("placed", 100), ("paid", 110)])
        self.assertEqual(svc2.place([("mug", 1)]).id, "O-0002")
