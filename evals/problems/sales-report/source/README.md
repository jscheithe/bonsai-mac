# Bean & Leaf: sales 2025

`data/orders.csv` is last year's export from the shop system: one line per
order line (an order with three products has three lines).

| column | meaning |
|---|---|
| order_id | the order; all its lines share it |
| order_date | the day the order was placed, YYYY-MM-DD |
| customer_id | the customer |
| region | the customer's delivery region |
| product, category | what was ordered |
| quantity | units ordered |
| unit_price | price per unit in euros, before discount |
| discount_pct | discount on this line in percent; blank means none |
| status | completed, returned (sent back and refunded) or cancelled (never shipped) |

Known problems with the export:
- Some lines appear twice, exactly the same. They are one line.
- The region is typed in by hand: "north", " North" and "NORTH " are all
  North (East, North, South, West).
- Some unit prices have a euro sign in front ("€24.90").
