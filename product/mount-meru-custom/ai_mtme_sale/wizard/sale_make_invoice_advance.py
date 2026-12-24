# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class SaleAdvancePaymentInv(models.TransientModel):
    _inherit = 'sale.advance.payment.inv'
    
    advance_payment_method_aux = fields.Selection([('delivered', "Regular invoice")], 'Create Invoice', default='delivered')
    advance_payment_method = fields.Selection(string='Create Invoice (Original)')
    
    def _prepare_base_downpayment_line_values(self, order):
        dpl_vals = super()._prepare_base_downpayment_line_values(order)
        
        dp_product = self.env['product.product'].with_context(active_test=False).search([('down_payment_product','=',True),('company_id','=',order.company_id.id)])
        if not dp_product:
            dp_product = self.env['product.product'].with_context(active_test=False).search([('down_payment_product','=',True),('company_id','=', False)])
            
            if not dp_product:
                raise ValidationError(_('No downpayment product defined for the entity %s') % order.company_id.display_name)
        
        dpl_vals['product_id'] = dp_product.id
        return dpl_vals
    
    @api.model
    def default_get(self, fields_list):
        ret = super().default_get(fields_list)
        
        sale_order_ids = ret.get('sale_order_ids') and ret.get('sale_order_ids')[0][2]
        if sale_order_ids:
            if any(so.amount_total == 0.0 for so in self.env['sale.order'].sudo().browse(sale_order_ids)):
                raise ValidationError(_("Only sale orders with a total amount bigger than zero can create invoices!"))
        
        if 'advance_payment_method' in fields_list:
            ret['advance_payment_method'] = 'delivered'
        
        return ret
    