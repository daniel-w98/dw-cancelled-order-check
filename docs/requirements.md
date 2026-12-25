# Requirements: Cancelled Order Check

## Problem

Your warehouse picks, packs and ships in separate steps. Ten lamps are picked and packed, then the order is cancelled. In Odoo 20 the ten lamps stay in Output. Nobody gets a task. Odoo counts them as free, but the next order cannot reserve them. We repeated this on Odoo 19, 18 and 17 before we built the module. On Odoo 20 the goods also stay in Output.

## The module must

1. The cancelled order shows which goods are still outside the stock, how many and where.
2. The warehouse gets one task, **Bring Back Goods**, on the transfer that moved the goods there.
3. The button **Bring Back to Stock** prepares an internal transfer. A person checks and validates it.
4. When the goods are back, the task is done and the warning is gone.
5. Goods that were delivered, returned or taken away by hand are not counted.

## Limits we chose

- Only for warehouses that deliver in two or three steps. With one step nothing is left behind.
- Only for products that are counted in stock.
- No goods are moved without a person.
- If you confirm a cancelled order again, the open transfer back is cancelled and the task is removed. Check then what is still in Output.
