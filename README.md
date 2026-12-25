# Cancelled Order Check for Odoo 20

See the goods that a cancelled sales order left outside the stock, and bring them back with one button. Free and open source.

![The cancelled order shows the goods, the place and the button](dnw_sale_cancel_stock/static/description/01_order_ee.png)

## The problem

Your warehouse picks, packs and ships in separate steps. Ten lamps are picked and packed, then the order is cancelled. In Odoo 20 the ten lamps stay in Output. Nobody gets a task. Odoo counts them as free, but the next order cannot reserve them.

## What it does

- The cancelled order shows which goods are still outside the stock, how many and where.
- The warehouse gets one task, **Bring Back Goods**, on the transfer that moved the goods there.
- The button **Bring Back to Stock** prepares an internal transfer. A person checks and validates it.
- When the goods are back, the task is done and the warning is gone.
- Goods that were delivered, returned or taken away by hand are not counted.

## Install

1. Download this repository, branch `20.0`, and add its folder to `addons_path`.
2. Restart Odoo. Turn on developer mode and choose **Apps > Update Apps List**.
3. Remove the **Apps** filter, search for **Cancelled Order Check** and press **Activate**.

It needs: Sales and Inventory. Try new modules on a copy of your database first.

## Good to know

- This branch is for Odoo 20. Branches `19.0`, `18.0` and `17.0` are for Odoo 19, 18 and 17.
- Only for warehouses that deliver in two or three steps. With one step nothing is left behind.
- Only for products that are counted in stock.
- No goods are moved without a person.
- If you confirm a cancelled order again, the open transfer back is cancelled and the task is removed. Check then what is still in Output.

## Documents

- [User guide](docs/user-guide.md)
- [Requirements](docs/requirements.md)
- [Test report](docs/test-report.md)

## Help and contact

Found a problem or missing something? Write to [hello@danielwidjojo.dev](mailto:hello@danielwidjojo.dev). Please add your Odoo version, the edition and the steps.

Need an Odoo implementation, a custom module or training? See [danielwidjojo.dev](https://danielwidjojo.dev).

## Licence

[LGPL-3](LICENSE). Odoo is a trademark of Odoo S.A. This module is not made or endorsed by Odoo S.A.
