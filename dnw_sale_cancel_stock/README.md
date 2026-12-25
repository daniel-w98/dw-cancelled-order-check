# Cancelled Order Check

See the goods that a cancelled sales order left outside the stock, and bring them back with one button.

## What it does

- The cancelled order shows which goods are still outside the stock, how many and where.
- The warehouse gets one task, **Bring Back Goods**, on the transfer that moved the goods there.
- The button **Bring Back to Stock** prepares an internal transfer. A person checks and validates it.
- When the goods are back, the task is done and the warning is gone.
- Goods that were delivered, returned or taken away by hand are not counted.

## How to use it

1. Cancel an order as always.
2. The person who had the transfer opens the task. Without such a person it goes to the responsible of the product, else to a user with warehouse rights who cancels, else to an inventory manager.
3. Press **Bring Back to Stock** on the order or on the transfer, move the goods, and press **Validate**.

## Limits

- Only for warehouses that deliver in two or three steps. With one step nothing is left behind.
- Only for products that are counted in stock.
- No goods are moved without a person.
- If you confirm a cancelled order again, the open transfer back is cancelled and the task is removed. Check then what is still in Output.

## Contact

Found a problem or missing something? Write to [hello@danielwidjojo.dev](mailto:hello@danielwidjojo.dev). Please add your Odoo version, the edition and the steps.

Need an Odoo implementation, a custom module or training? See [danielwidjojo.dev](https://danielwidjojo.dev).

## Licence

LGPL-3. Odoo is a trademark of Odoo S.A. This module is not made or endorsed by Odoo S.A.
