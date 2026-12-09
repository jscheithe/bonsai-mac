# orderdesk

The order desk of a small shop: products, stock, price rules and orders.
Prices are integer cents. Python 3.9 or later, standard library only.

```python
import orderdesk

orderdesk.add_product("tea", "Green tea", 450)
orderdesk.add_stock("tea", 20)
orderdesk.add_rule({"type": "percent", "sku": "tea", "percent": 10})
order_id = orderdesk.place_order([("tea", 3)])
orderdesk.pay_order(order_id)
orderdesk.ship_order(order_id)
```

Run the tests with `make test`.
