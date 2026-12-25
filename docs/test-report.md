# Test report: Cancelled Order Check, Odoo 20

Date: 25 December 2026. Odoo 20.0, module version 20.0.1.0.0.

Every run used a new database, installed the module and ran its tests.

| System | Automatic tests | Failed |
|---|---|---|
| Community, many apps installed | 23 | 0 |
| Enterprise, many apps installed | 23 | 0 |
| Community, empty database | 23 | 0 |

Removing the module on Odoo 20. On Community: installed alone, updated, uninstalled and installed again without errors. A comparison of tables, fields, views, menus and scheduled actions before and after showed no leftovers. An open **Bring Back Goods** activity stays as a normal to-do, and a return transfer that was already made stays too.

We also clicked through these screens in a browser, on Community and Enterprise, without errors:

- A cancelled order with the goods still in the output area.
- Its transfer back.

## Not tested

- Upgrade of an Odoo 19 database with data to Odoo 20.
- Speed on Odoo 20.
- Phones and the Barcode app.
- Very large databases.
- Other languages than English. A file for translations is included.
