# -*- coding: utf-8 -*-

from odoo import models, fields, _
from odoo.exceptions import ValidationError


class Picking(models.Model):
    _inherit = "stock.picking"
    
    can_user_validate = fields.Boolean('Can User Validate', compute='_compute_can_user_validate')
    
    avoid_ts_validation = fields.Boolean('Non-Truck Shipment', copy=False, tracking=True)
    show_avoid_ts_validation = fields.Boolean(compute='_compute_show_avoid_ts_validation')
    
    def _compute_show_avoid_ts_validation(self):
        for picking in self:
            picking.show_avoid_ts_validation = bool( (picking.sale_id.truck_shipment_ids | picking.purchase_id.truck_shipment_ids).filtered(lambda ts: ts.state != 'cancel') )
    
    def _compute_can_user_validate(self):
        for picking in self:  # has a sale with any unpaid downpayments
            if sum(picking.sale_id.order_line.filtered(lambda sol: sol.is_downpayment).mapped('invoice_lines.move_id').filtered(lambda inv: inv.state == 'posted').mapped('amount_residual')):
                picking.can_user_validate = False
            else:
                picking.can_user_validate = True
    
    def button_validate_check(self):
        return self.button_validate()
    
    def _validate_incoming_po_so_link(self):
        valid = super()._validate_incoming_po_so_link()
        
        if valid != True:
            valid = bool(self.sale_id)
        
        return valid
    
    def _action_done(self):
        for pick in self:
            if not pick.avoid_ts_validation:
                if pick.sale_id.truck_shipment_ids and pick.sale_id.truck_shipment_ids.mapped('state') != ['cancel'] and not self._context.get('avoid_pick_truck_shipment_check'):
                    raise ValidationError(_("The delivery is linked to a sale order being managed by truck shipments! This delivery can't be validated by this process, needs to be validated through the truck shipment process."))
                if pick.purchase_id.truck_shipment_ids and pick.purchase_id.truck_shipment_ids.mapped('state') != ['cancel'] and not self._context.get('avoid_pick_truck_shipment_check'):
                    raise ValidationError(_("The delivery is linked to a purchase order being managed by truck shipments! This delivery can't be validated by this process, needs to be validated through the truck shipment process."))
        
        return super()._action_done()
    