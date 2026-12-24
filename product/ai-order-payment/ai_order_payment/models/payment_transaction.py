# -*- coding: utf-8 -*-

from odoo import fields, models


class PaymentTransaction(models.Model):
    _inherit = 'payment.transaction'
    
    sale_order_id = fields.Many2one('sale.order', 'Sale Order', readonly=True, copy=False)
    purchase_order_id = fields.Many2one('purchase.order', 'Purchase Order', readonly=True, copy=False)
    
    def _create_payment(self, **extra_create_values):
        if self.sale_order_id:
            extra_create_values['sale_order_id'] = self.sale_order_id.id
        if self.purchase_order_id:
            extra_create_values['purchase_order_id'] = self.purchase_order_id.id
        
        return super()._create_payment(**extra_create_values)
    