# Plan

Goal: restructure `orderdesk.py` (module-level dicts, 223 lines) into the
package `shop/` (errors, catalog, pricing, inventory, orders, storage), make
`orderdesk.py` a thin translating layer over it, and add JSON order storage.
Python 3.9, stdlib only. `tests/test_orderdesk.py` must keep passing
unchanged; do not change the Makefile. Build order: errors -> catalog ->
pricing -> inventory -> orders -> storage -> orderdesk rewrite -> final check.

## Build order (module order)

1. shop/errors.py
2. shop/catalog.py
3. shop/pricing.py (4 tasks)
4. shop/inventory.py (2 tasks)
5. shop/orders.py (3 tasks)
6. shop/storage.py (2 tasks)
7. orderdesk.py rewrite (3 tasks, each keeps the suite green)
8. Final full check

Every implementation task adds its first tests to `tests/test_*.py`;
`python -m unittest discover -s tests -t .` (what `make test` runs) picks new
`test_*.py` files up automatically, so "registration" means: the file is named
`tests/test_<module>.py` and passes in that same task.

## Acceptance criteria

- (from the goal) Every public name in the goal spec exists with the exact
  behaviour: exceptions, Product/Catalog, QuoteLine/Quote/PricingRule/
  PercentOff/BuyXGetYFree/BulkPrice/rule_from_dict/PriceCalculator,
  Inventory, OrderStatus/Order/OrderRepository/OrderService,
  InMemoryOrderRepository/JsonFileOrderRepository.
- Structural checks: one-way imports inside shop/, only storage.py touches
  files, no time/datetime imports in shop/, no state shared between
  instances, orderdesk keeps every function and both exception names with
  the same behaviour, its OutOfStock/InvalidTransition are shop.errors'
  classes, and it does no arithmetic.
- `make test` passes after every task and at the end;
  tests/test_orderdesk.py passes unchanged.

## Tasks

- [x] T0 - Break the goal into small tasks (planning only; orderdesk.py and tests/test_orderdesk.py read)
- [x] T1 - shop/errors.py: the six exception classes; tests/test_errors.py (smoke: UnknownProduct is a KeyError, InvalidOrder a ValueError) — verify: make test
- [x] T2 - shop/catalog.py: Product, Catalog add/get/contains; first tests of validation — verify: make test
- [x] T3 - shop/pricing.py: QuoteLine, Quote, PricingRule ABC, PercentOff; first tests incl. a custom PricingRule subclass — verify: make test
- [x] T4 - shop/pricing.py: BuyXGetYFree, BulkPrice with constructor validation; tests — verify: make test
- [x] T5 - shop/pricing.py: rule_from_dict; tests for unknown type/missing key/bad value — verify: make test
- [x] T6 - shop/pricing.py: PriceCalculator quote: item checks, merging, max discount, clamping; tests — verify: make test
- [x] T7 - shop/inventory.py: add_stock, queries, all-or-nothing reserve; first tests — verify: make test
- [x] T8 - shop/inventory.py: release and commit; tests — verify: make test
- [x] T9 - shop/orders.py: OrderStatus, Order, OrderRepository ABC; smoke test — verify: make test
- [x] T10 - shop/orders.py: OrderService.place, id generation, nothing-on-error; first test — verify: make test
- [x] T11 - shop/orders.py: pay/ship/cancel/get, transitions and history; tests — verify: make test
- [x] T12 - shop/storage.py: InMemoryOrderRepository; first test — verify: make test
- [x] T13 - shop/storage.py: JsonFileOrderRepository; equality round trips incl. a paid order — verify: make test
- [x] T14 - orderdesk.py rewrite 1: shop objects in reset(); product/stock translated — verify: make test
- [x] T15 - orderdesk.py rewrite 2: add_rule/quote translated to PriceCalculator (dict results kept) — verify: make test
- [x] T16 - orderdesk.py rewrite 3: orders via OrderService + JsonFileOrderRepository; errors re-exported; no arithmetic left — verify: make test
- [x] T17 - Final full check: make test green; grep shop/ for forbidden imports and orderdesk for arithmetic — verify: make test

## Policy

- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes.
- A task's verify runs what it changed; new tests are added in the task that implements the code.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff

- Read ranges: orderdesk.py:1-223 and tests/test_orderdesk.py:1-138 (read in full by T0; task read_ranges point at the exact regions each task needs)
- Key translation notes for T14-T16: orderdesk quote() returns dicts with key "qty" (QuoteLine has `quantity`); list_orders takes a plain status string ("paid"); add_stock/stock_level/quote raise KeyError for unknown skus and orderdesk must keep that (map UnknownProduct -> KeyError at the boundary); order ids "O-%04d" come from repository count.
- Open questions: none.