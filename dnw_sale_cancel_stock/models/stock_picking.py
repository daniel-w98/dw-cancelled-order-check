from odoo import api, fields, models


class StockPicking(models.Model):
    _inherit = "stock.picking"

    # copied on purpose: backorders and returns of this transfer belong to the same order
    dnw_cancelled_order_id = fields.Many2one("sale.order", "Brings Back Goods Of", readonly=True, index="btree_not_null")
    dnw_goods_left_note = fields.Char("Goods Left Behind", compute="_compute_dnw_goods_left_note")

    @api.depends("state", "sale_id.state")
    def _compute_dnw_goods_left_note(self):
        """Only on the transfers that brought the goods to the place where they still are."""
        for picking in self:
            order = picking.sale_id.sudo() if picking.state == "done" else self.env["sale.order"]
            places = picking.move_line_ids.location_dest_id
            goods = {key: quantity for key, quantity in order._dnw_goods_left().items() if key[1] in places} if order else {}
            picking.dnw_goods_left_note = order._dnw_goods_text(goods) if goods else False

    def action_dnw_bring_back(self):
        return self.sale_id.action_dnw_bring_back()

    def _action_done(self):
        """All goods are back: the task is done. A backorder that is still open keeps the task."""
        result = super()._action_done()
        for order in self.sudo().filtered(lambda picking: picking.state == "done").dnw_cancelled_order_id:
            open_back = self.env["stock.picking"].sudo().search_count([("dnw_cancelled_order_id", "=", order.id), ("state", "not in", ("done", "cancel"))], limit=1)
            if not open_back and not order._dnw_goods_left():
                order.picking_ids.activity_feedback(["dnw_sale_cancel_stock.activity_bring_back"])
        return result
