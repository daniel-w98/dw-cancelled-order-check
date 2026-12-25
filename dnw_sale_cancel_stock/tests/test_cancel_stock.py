from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import Form, TransactionCase, new_test_user, tagged


@tagged("post_install", "-at_install")
class TestCancelStock(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.warehouse = cls.env["stock.warehouse"].create({"name": "Test", "code": "TST", "delivery_steps": "pick_pack_ship"})
        cls.stock = cls.warehouse.lot_stock_id
        cls.output = cls.warehouse.wh_output_stock_loc_id
        cls.lamp, cls.table = cls._product("Lamp"), cls._product("Table")
        cls.sales = new_test_user(cls.env, login="dnw_sales", groups="sales_team.group_sale_salesman_all_leads")
        # with Purchase or Batch Transfers installed, Odoo itself does not let a pure salesperson cancel an order with transfers
        rights = ["sales_team.group_sale_salesman_all_leads", "stock.group_stock_user", "purchase.group_purchase_user"]
        cls.office = new_test_user(cls.env, login="dnw_office", groups=",".join(right for right in rights if cls.env.ref(right, raise_if_not_found=False)))
        cls.keeper = new_test_user(cls.env, login="dnw_keeper", groups="stock.group_stock_user")
        cls.customer = cls.env["res.partner"].create({"name": "Customer A"})

    @classmethod
    def _product(cls, name, quantity=100, **vals):
        kind = {"type": "product"} if "is_storable" not in cls.env["product.template"]._fields else {"type": "consu", "is_storable": True}
        product = cls.env["product.product"].create({"name": name, **kind, **vals})
        if quantity:
            cls.env["stock.quant"]._update_available_quantity(product, cls.stock, quantity)
        return product

    def _order(self, *goods, **vals):
        order = self.env["sale.order"].create({
            "partner_id": self.customer.id, "warehouse_id": self.warehouse.id, "user_id": self.sales.id,
            "order_line": [Command.create({"product_id": product.id, "product_uom_qty": quantity}) for product, quantity in goods or [(self.lamp, 10)]], **vals,
        })
        order.action_confirm()
        return order

    def _step(self, order, quantity=None):
        """Finish the next open transfer of the order."""
        picking = order.picking_ids.filtered(lambda p: p.state not in ("done", "cancel")).sorted(lambda p: (p.state != "assigned", p.id))[:1]
        picking.action_assign()
        for move in picking.move_ids:
            move.quantity = quantity or move.product_uom_qty
            move.picked = True
        picking._action_done()
        return picking

    def _cancel(self, order, user=None):
        order.with_user(user or self.office)._action_cancel()
        self.env.flush_all()
        self.env.invalidate_all()

    def _on_hand(self, product, location):
        return sum(self.env["stock.quant"].search([("product_id", "=", product.id), ("location_id", "child_of", location.id)]).mapped("quantity"))

    def _tasks(self, order):
        return order.picking_ids.activity_ids.filtered(lambda a: a.activity_type_id == self.env.ref("dnw_sale_cancel_stock.activity_bring_back"))

    def test_picked_and_packed(self):
        order = self._order()
        self._step(order)
        pack = self._step(order)
        self.assertFalse(order.dnw_goods_left_note, "no warning while the order is running")
        self.assertIs(pack.dnw_goods_left_note, False)
        pack.user_id = self.keeper
        self._cancel(order)
        self.assertEqual(order.state, "cancel")
        self.assertEqual(order.dnw_goods_left_note, "10 Units Lamp in TST/Output")
        task = self._tasks(order)
        self.assertEqual((len(task), task.user_id, task.res_id), (1, self.keeper, pack.id))
        self.assertIn("10 Units Lamp in TST/Output", task.note)
        self.assertEqual(pack.dnw_goods_left_note, "10 Units Lamp in TST/Output")

    def test_bring_back(self):
        order = self._order()
        self._step(order)
        pack = self._step(order)
        self._cancel(order)
        action = pack.with_user(self.keeper).action_dnw_bring_back()
        back = self.env["stock.picking"].browse(action["res_id"])
        self.assertEqual((back.state, back.location_id, back.location_dest_id, back.origin), ("assigned", self.output, self.stock, order.name))
        self.assertFalse(order.dnw_goods_left_note, "already on the way")
        self.assertTrue(self._tasks(order), "but the task stays until the goods are there")
        with self.assertRaises(UserError):
            order.with_user(self.keeper).sudo().action_dnw_bring_back()
        back.with_user(self.keeper).move_ids.picked = True
        back.with_user(self.keeper)._action_done()
        self.env.invalidate_all()
        self.assertEqual((self._on_hand(self.lamp, self.stock), self._on_hand(self.lamp, self.output)), (100, 0))
        self.assertFalse(self._tasks(order))
        self.assertFalse(order.dnw_goods_left_note)

    def test_cancelled_transfer_back_shows_the_goods_again(self):
        order = self._order()
        self._step(order)
        self._step(order)
        self._cancel(order)
        back = self.env["stock.picking"].browse(order.sudo().action_dnw_bring_back()["res_id"])
        back.action_cancel()
        self.env.invalidate_all()
        self.assertEqual(order.dnw_goods_left_note, "10 Units Lamp in TST/Output")

    def test_only_picked(self):
        order = self._order()
        pick = self._step(order)
        self._cancel(order)
        self.assertEqual(order.dnw_goods_left_note, "10 Units Lamp in TST/Packing Zone")
        self.assertEqual(self._tasks(order).res_id, pick.id)

    def test_nothing_picked(self):
        order = self._order()
        self._cancel(order)
        self.assertFalse(order.dnw_goods_left_note)
        self.assertFalse(self._tasks(order))
        with self.assertRaises(UserError):
            order.action_dnw_bring_back()

    def test_two_steps_two_products(self):
        self.warehouse.delivery_steps = "pick_ship"
        order = self._order((self.lamp, 10), (self.table, 2))
        self._step(order)
        self._cancel(order)
        self.assertEqual(set(order.dnw_goods_left_note.split(", ")), {"10 Units Lamp in TST/Output", "2 Units Table in TST/Output"})
        self.assertEqual(len(self._tasks(order)), 1)

    def test_one_step(self):
        self.warehouse.delivery_steps = "ship_only"
        order = self._order()
        self._cancel(order)
        self.assertFalse(order.dnw_goods_left_note)

    def test_already_returned(self):
        """Somebody returned the pick before the cancel."""
        self.warehouse.delivery_steps = "pick_ship"
        order = self._order()
        pick = self._step(order)
        wizard = Form(self.env["stock.return.picking"].with_context(active_id=pick.id, active_ids=pick.ids, active_model="stock.picking")).save()
        wizard.product_return_moves.quantity = 10
        result = wizard.create_returns() if hasattr(wizard, "create_returns") else wizard.action_create_returns()
        back = self.env["stock.picking"].browse(result["res_id"])
        back.move_ids.quantity = 10
        back.move_ids.picked = True
        back._action_done()
        self._cancel(order)
        self.assertEqual(self._on_hand(self.lamp, self.stock), 100)
        self.assertFalse(order.dnw_goods_left_note)
        self.assertFalse(self._tasks(order))

    def test_taken_back_by_hand(self):
        """An internal transfer without a link to the order counts as well."""
        order = self._order()
        self._step(order)
        self._step(order)
        self._cancel(order)
        self.env["stock.quant"]._update_available_quantity(self.lamp, self.output, -7)
        self.env["stock.quant"]._update_available_quantity(self.lamp, self.stock, 7)
        self.env.invalidate_all()
        self.assertEqual(order.dnw_goods_left_note, "3 Units Lamp in TST/Output")

    def test_goods_of_another_order_stay(self):
        first, second = self._order(), self._order()
        for order in (first, second):
            self._step(order)
            self._step(order)
        self.assertEqual(self._on_hand(self.lamp, self.output), 20)
        self._cancel(first)
        self.assertEqual(first.dnw_goods_left_note, "10 Units Lamp in TST/Output")
        self.assertFalse(second.dnw_goods_left_note)
        back = self.env["stock.picking"].browse(first.sudo().action_dnw_bring_back()["res_id"])
        self.assertEqual(sum(back.move_ids.mapped("product_uom_qty")), 10)
        ship = second.picking_ids.filtered(lambda p: p.state not in ("done", "cancel"))
        self.assertEqual(ship.state, "assigned", "the other order can still be shipped")

    def test_partly_delivered(self):
        order = self._order()
        self._step(order)
        self._step(order)
        ship = order.picking_ids.filtered(lambda p: p.state == "assigned")
        ship.move_ids.quantity = 4
        ship.move_ids.picked = True
        ship._action_done()
        self._cancel(order)
        self.assertEqual(order.dnw_goods_left_note, "6 Units Lamp in TST/Output")

    def test_other_unit(self):
        order = self.env["sale.order"].create({"partner_id": self.customer.id, "warehouse_id": self.warehouse.id, "order_line": [
            Command.create({"product_id": self.lamp.id, "product_uom_qty": 2, ("product_uom_id" if "product_uom_id" in self.env["sale.order.line"]._fields else "product_uom"): self.env.ref("uom.product_uom_dozen").id})]})
        order.action_confirm()
        self._step(order)
        self._cancel(order)
        self.assertEqual(order.dnw_goods_left_note, "24 Units Lamp in TST/Packing Zone")

    def test_lots(self):
        milk = self._product("Milk", quantity=0, tracking="lot")
        lots = self.env["stock.lot"].create([{"name": name, "product_id": milk.id, "company_id": self.env.company.id} for name in ("L1", "L2")])
        for lot in lots:
            self.env["stock.quant"]._update_available_quantity(milk, self.stock, 5, lot_id=lot)
        order = self._order((milk, 10))
        for _i in range(2):
            picking = order.picking_ids.filtered(lambda p: p.state == "assigned")
            picking.move_ids.picked = True
            picking._action_done()
        self._cancel(order)
        self.assertEqual(order.dnw_goods_left_note, "10 Units Milk in TST/Output")
        back = self.env["stock.picking"].browse(order.sudo().action_dnw_bring_back()["res_id"])
        self.assertEqual(back.move_ids.move_line_ids.lot_id, lots)

    def test_task_falls_back_to_who_cancels(self):
        order = self._order()
        self._step(order)
        self._cancel(order)
        self.assertEqual(self._tasks(order).user_id, self.office)

    def test_pure_salesperson_can_cancel(self):
        if {"batch_id"} & set(self.env["stock.picking"]._fields) or {"created_purchase_line_id", "created_purchase_line_ids"} & set(self.env["stock.move"]._fields):
            self.skipTest("Odoo itself blocks this with Purchase or Batch Transfers")
        order = self._order()
        self._step(order)
        self._cancel(order, self.sales)
        self.assertTrue(self._tasks(order).user_id.has_group("stock.group_stock_manager"), "the salesperson cannot do this task")

    def test_salesperson_never_gets_the_task(self):
        order = self._order()
        self._step(order)
        order._action_cancel()
        self._tasks(order).unlink()
        order.with_user(self.sales).sudo()._dnw_plan_bring_back()
        self.assertTrue(self._tasks(order).user_id.has_group("stock.group_stock_manager"))

    def test_backorder_keeps_the_task_open(self):
        self.warehouse.delivery_steps = "pick_ship"
        order = self._order()
        self._step(order)
        self._cancel(order)
        back = self.env["stock.picking"].browse(order.sudo().action_dnw_bring_back()["res_id"])
        back.move_ids.quantity = 4
        back.move_ids.picked = True
        back._action_done()
        self.env.invalidate_all()
        rest = back.backorder_ids
        self.assertEqual((rest.dnw_cancelled_order_id, rest.move_ids.product_uom_qty), (order, 6))
        self.assertTrue(self._tasks(order), "six pieces are still in Output")
        self.assertFalse(order.dnw_goods_left_note, "but they are planned already")
        rest.do_unreserve()
        self.env.invalidate_all()
        self.assertFalse(order.dnw_goods_left_note)
        rest.action_assign()
        rest.move_ids.picked = True
        rest._action_done()
        self.env.invalidate_all()
        self.assertFalse(self._tasks(order))
        self.assertEqual(self._on_hand(self.lamp, self.stock), 100)

    def test_confirmed_again(self):
        order = self._order()
        self._step(order)
        self._cancel(order)
        back = self.env["stock.picking"].browse(order.sudo().action_dnw_bring_back()["res_id"])
        order.action_draft()
        self.env.invalidate_all()
        self.assertFalse(order.dnw_goods_left_note, "a quotation is not a cancelled order")
        order.action_confirm()
        self.env.invalidate_all()
        self.assertEqual(back.state, "cancel")
        self.assertFalse(self._tasks(order))
        self.assertFalse(order.dnw_goods_left_note)

    def test_text_of_quantities(self):
        order = self._order()
        for quantity, text in ((10, "10 Units"), (100, "100 Units"), (2.5, "2.5 Units"), (0.04, "0.04 Units")):
            self.assertTrue(order._dnw_goods_text({(self.lamp, self.output): quantity}).startswith(text), text)

    def test_product_responsible(self):
        self.lamp.responsible_id = self.keeper
        order = self._order()
        self._step(order)
        self._cancel(order)
        self.assertEqual(self._tasks(order).user_id, self.keeper)

    def test_no_new_rights(self):
        """Somebody without warehouse rights sees the note; the button is only for warehouse users."""
        order = self._order()
        self._step(order)
        self._cancel(order)
        self.assertTrue(order.with_user(self.sales).dnw_goods_left_note)
        form = self.env["sale.order"].with_user(self.sales).get_view(self.env.ref("sale.view_order_form").id, "form")["arch"]
        self.assertNotIn("action_dnw_bring_back", form)
