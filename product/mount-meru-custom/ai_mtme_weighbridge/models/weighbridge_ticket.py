# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.tools import index_exists
from odoo.exceptions import ValidationError

from markupsafe import Markup


class WeighbridgeTicket(models.Model):
    _name = "weighbridge.ticket"
    _description = "Weighbridge Ticket"
    
    actual_date = fields.Date(copy=False)
    weighbridge_account_id = fields.Many2one('weighbridge.account', 'Weighbridge Account', required=True, ondelete='cascade')
    name = fields.Char('Ticket Number', required=True)
    type = fields.Selection([('sale', 'Sale'), ('purchase', 'Purchase')], 'Transaction Type')
    order_number = fields.Char('Order ID')
    partner_name = fields.Char('Customer/Vendor Name')
    truck = fields.Char('Truck Plate')
    gross_weight = fields.Float('Gross Weight', digits='Product Unit of Measure', help="Total gross weight recorded in kg")
    tare_weight = fields.Float('Tare Weight', digits='Product Unit of Measure', help="Tare weight of truck in kg")
    net_weight = fields.Float('Net Weight', digits='Product Unit of Measure', help="Gross weight minus tare in kg")
    deduction_weight = fields.Float('Deduction Weight', digits='Product Unit of Measure', help="Any additional weight deduction in kg")
    final_weight = fields.Float('Final Weight', digits='Product Unit of Measure', help="Final calculated weight after deductions in kg")
    picking_id = fields.Many2one('stock.picking', 'Delivery', required=True, ondelete='cascade', index=True)
    processed = fields.Boolean('Processed', copy=False)
    
    line_ids = fields.One2many('weighbridge.ticket.line', 'weighbridge_ticket_id', 'Line Items')
    company_id = fields.Many2one(related='picking_id.company_id', store=True)
    
    def _auto_init(self):
        super()._auto_init()
        if not index_exists(self._cr, 'weighbridge_ticket_tn_wbacc_idx'):
            self._cr.execute("""
                CREATE INDEX weighbridge_ticket_tn_wbacc_idx
                ON weighbridge_ticket(weighbridge_account_id, name, picking_id)
            """)
    
    def process(self):
        self.ensure_one()
        
        if self.processed:
            raise ValidationError(_('Ticket already processed!'))
        
        pick = self.picking_id
        
        if pick.state == 'done':
            raise ValidationError(_('The delivery is already set as delivered/done!'))
        elif pick.state == 'draft':
            raise ValidationError(_('The delivery is draft status!'))
        elif pick.state == 'cancel':
            raise ValidationError(_('The delivery has been cancelled!'))
        
        if sum(self.line_ids.mapped('quantity')) > 0.0:
            pick_moves = pick.move_ids_without_package.filtered(lambda stk_mv: stk_mv.state not in ('done','cancel'))
            pick_moves.write({'quantity': 0.0})
            
            for ticket_line in self.line_ids:
                if not ticket_line.quantity:
                    continue
                
                line = pick_moves.filtered(lambda stk_mv: stk_mv.product_id == ticket_line.product_id)
                
                if not line:
                    raise ValidationError(_("The product '%s' is not found on the delivery '%s'") % (ticket_line.product_id.display_name, self.display_name))
                
                if len(line) > 1:
                    raise ValidationError(_("The product '%s' on the delivery '%s' is found on multiple delivery lines! Expected to just appear on 1 line!") % (ticket_line.product_id.display_name, self.display_name))
                
                line.quantity = ticket_line.quantity
                line.move_line_ids.write({'picked': True})
            
            pick.actual_date = (self.actual_date or fields.Date.today())
            
            pick.with_context(cancel_backorder=pick.sale_id.sudo().number_of_trucks > 1)._action_done() # deliveries split by trucks don't create backorders, the remaining quantity is cancelled
            
            pick_done_vals = {}
            
            if self.truck:
                vehicle = self.env['fleet.vehicle'].search([('company_id','in',(False, pick.company_id.id)), ('license_plate','=ilike',self.truck)], limit=1)
                if vehicle:
                    pick_done_vals['x_studio_vehicle_no'] = vehicle.id
            
            if pick_done_vals:
                pick.write(pick_done_vals)
            
            pick.backorder_ids.filtered(lambda pick_backorder: pick_backorder.weighbridge_active and not pick_backorder.weighbridge_code)._schedule_weighbridge_sync()
            
            pick.message_post(body=Markup(_('Confirmed by weighbridge ticket: %s') % self._get_html_link()))
        
        self.processed = True
    

class WeighbridgeTicketLine(models.Model):
    _name = "weighbridge.ticket.line"
    _description = "Weighbridge Ticket Line"
    
    weighbridge_ticket_id = fields.Many2one('weighbridge.ticket', 'Weighbridge Ticket', required=True, ondelete='cascade', index=True)
    product_number = fields.Char('Product ID', required=True)
    product_name = fields.Char('Product Name', required=True)
    price_unit = fields.Monetary('Rate', help='Unit price in local currency')
    amount_total = fields.Monetary('Amount', help='Total monetary value in local currency')
    
    quantity_total = fields.Float('Total Quantity', digits='Product Unit of Measure', help="Total quantity expected")
    quantity_balance = fields.Float('Balance Quantity', digits='Product Unit of Measure', help="Remaining quantity pending")
    quantity = fields.Float('Entered Quantity', digits='Product Unit of Measure', help="Actual quantity weighed")
    
    product_id = fields.Many2one('product.product', required=True, ondelete='cascade')
    currency_id = fields.Many2one(related='weighbridge_ticket_id.company_id.currency_id')
    