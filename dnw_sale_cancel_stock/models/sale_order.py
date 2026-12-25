from collections import defaultdict

from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_compare, float_repr


class SaleOrder(models.Model):
    _inherit = "sale.order"

    dnw_goods_left_note = fields.Char("Goods Left Behind", compute="_compute_dnw_goods_left_note")

    @api.depends("state", "picking_ids.state")
    def _compute_dnw_goods_left_note(self):
        for order in self:
            order.dnw_goods_left_note = order._dnw_goods_text(order._dnw_goods_left())

    def _dnw_goods_left(self):
        """{(product, location): quantity} of picked goods that are neither delivered nor back in stock."""
        self.ensure_one()
        order = self.sudo()
        if order.state != "cancel" or not order.picking_ids:
            return {}
        back = self.env["stock.picking"].sudo().search([("dnw_cancelled_order_id", "in", order.ids)])
        net = defaultdict(float)
        for move in (order.picking_ids | back).move_ids:
            if move.sale_line_id and move.sale_line_id.order_id != order:
                continue  # a transfer can hold goods of several orders
            if move.state == "done":
                for line in move.move_line_ids:
                    net[line.product_id, line.location_dest_id] += line.quantity_product_uom
                    net[line.product_id, line.location_id] -= line.quantity_product_uom
            elif move.state not in ("draft", "cancel"):
                net[move.product_id, move.location_id] -= move.product_qty
        left = {}
        for (product, location), quantity in net.items():
            rounding = product.uom_id.rounding
            stock = location.warehouse_id.lot_stock_id
            if location.usage != "internal" or not stock or location._child_of(stock) or float_compare(quantity, 0, precision_rounding=rounding) <= 0:
                continue
            # goods that somebody already took away by hand are no longer there
            free = self.env["stock.quant"].sudo()._get_available_quantity(product, location)
            quantity = min(quantity, free)
            if float_compare(quantity, 0, precision_rounding=rounding) > 0:
                left[product, location] = quantity
        return left

    def _dnw_goods_text(self, goods):
        """For example: 10 Units Lamp in WH/Output, 2 Units Table in WH/Output."""
        digits = self.env["decimal.precision"].precision_get("Product Unit of Measure")
        parts = []
        for (product, location), quantity in goods.items():
            parts.append(_(
                "%(quantity)s %(unit)s %(product)s in %(location)s", quantity=(float_repr(quantity, digits) + ("" if digits else ".")).rstrip("0").rstrip("."),
                unit=product.uom_id.name, product=product.display_name, location=location.complete_name))
        return ", ".join(parts)

    def _action_cancel(self):
        """After the cancel, give the warehouse one task for each transfer that brought the goods where they are now."""
        result = super()._action_cancel()
        for order in self:
            order._dnw_plan_bring_back()
        return result

    def _action_confirm(self):
        """A confirmed order needs its goods again: stop the transfers back and remove the task."""
        for order in self.sudo():
            back = self.env["stock.picking"].sudo().search([("dnw_cancelled_order_id", "=", order.id), ("state", "not in", ("done", "cancel"))])
            back.action_cancel()
            order.picking_ids.activity_unlink(["dnw_sale_cancel_stock.activity_bring_back"])
        return super()._action_confirm()

    def _dnw_plan_bring_back(self):
        order = self.sudo()
        tasks = defaultdict(dict)
        for (product, location), quantity in order._dnw_goods_left().items():
            lines = order.picking_ids.move_line_ids.filtered(
                lambda line: line.state == "done" and line.product_id == product and line.location_dest_id == location)
            if lines:
                tasks[lines.sorted("id")[-1].picking_id][product, location] = quantity
        for picking, goods in tasks.items():
            managers = self.env["res.users"].sudo().search([
                ("groups_id", "in", self.env.ref("stock.group_stock_manager").ids),
                ("company_ids", "in", picking.company_id.ids),
            ], order="id", limit=1)
            users = (picking.user_id, next(iter(goods))[0].with_company(picking.company_id).responsible_id, self.env.user)
            user = next((user for user in users if user.active and user.has_group("stock.group_stock_user")), managers or self.env.user)
            picking.activity_schedule(
                "dnw_sale_cancel_stock.activity_bring_back", user_id=user.id,
                summary=_("%s was cancelled: bring the goods back", order.name),
                note=order._dnw_goods_text(goods))

    def action_dnw_bring_back(self):
        """Create one internal transfer for each place where goods were left. A person still has to confirm it."""
        self.ensure_one()
        order = self.sudo()
        by_place = defaultdict(list)
        for (product, location), quantity in order._dnw_goods_left().items():
            by_place[location].append((product, quantity))
        if not by_place:
            raise UserError(_("All goods of this order are back in stock or already on their way."))
        pickings = self.env["stock.picking"].sudo(False)
        for location, goods in by_place.items():
            warehouse = location.warehouse_id
            pickings |= pickings.create({
                "picking_type_id": warehouse.int_type_id.id,
                "location_id": location.id,
                "location_dest_id": warehouse.lot_stock_id.id,
                "origin": order.name,
                "dnw_cancelled_order_id": order.id,
                "move_ids": [fields.Command.create({
                    "name": product.display_name,
                    "product_id": product.id,
                    "product_uom_qty": quantity,
                    "product_uom": product.uom_id.id,
                    "location_id": location.id,
                    "location_dest_id": warehouse.lot_stock_id.id,
                }) for product, quantity in goods],
            })
        pickings.action_confirm()
        pickings.action_assign()
        action = self.env["ir.actions.act_window"]._for_xml_id("stock.action_picking_tree_all")
        if len(pickings) == 1:
            return {**action, "res_id": pickings.id, "view_mode": "form", "views": [(False, "form")]}
        return {**action, "domain": [("id", "in", pickings.ids)]}
