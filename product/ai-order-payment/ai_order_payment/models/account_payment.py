# -*- coding: utf-8 -*-

from odoo import models, fields


class AccountPayment(models.Model):
    _inherit = "account.payment"
    
    sale_order_id = fields.Many2one('sale.order', 'Sale Order', readonly=True, copy=False)
    purchase_order_id = fields.Many2one('purchase.order', 'Purchase Order', readonly=True, copy=False)
    