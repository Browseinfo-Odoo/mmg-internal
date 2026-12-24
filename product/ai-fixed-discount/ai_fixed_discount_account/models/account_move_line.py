# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class SaleOrderLine(models.Model):
    _inherit = "account.move.line"
    
    discount_fixed = fields.Monetary('Discount Fixed', help="Fixed discount amount applied on the unit price * quantity")
    discount_percent = fields.Float("Discount (%)", help="Percentage discount", compute='_compute_discount_percent', digits='Discount', store=True, readonly=False, precompute=True)
    discount = fields.Float(digits=(3, 16), readonly=True, string="Discount (%) [Computed]", compute='_compute_discount', store=True)
    
    def _compute_discount_percent(self):
        for line in self:
            line.discount_percent = line.discount
    
    @api.depends('discount_fixed', 'discount_percent', 'quantity', 'price_unit')
    def _compute_discount(self):
        for line in self:
            if line.discount_percent:
                line.discount = line.discount_percent
            elif line.discount_fixed and line.quantity and line.price_unit:
                line.discount = line.discount_fixed / (line.quantity * line.price_unit) * 100
            else:
                line.discount = 0.0
    
    @api.constrains('discount_fixed', 'discount_percent')
    def _check_both_discounts_set(self):
        for line in self:
            if line.discount_fixed and line.discount_percent:
                raise ValidationError(_("Only 1 discount is allowed per line, either set the fixed discount or the percentage discount, not both!"))
    