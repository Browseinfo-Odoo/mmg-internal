# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"
    
    discount_fixed = fields.Monetary('Discount Fixed', help="Fixed discount amount applied on the unit price * quantity")
    discount_percent = fields.Float("Discount (%)", help="Percentage discount", compute='_compute_discount_percent', digits='Discount', store=True, readonly=False, precompute=True)
    discount = fields.Float(digits=(3, 16), readonly=True, string="Discount (%) [Computed]",)
    
    def _compute_discount_percent(self):
        discount_enabled = self.env['product.pricelist.item']._is_discount_feature_enabled()
        
        for line in self:
            if line.discount:
                line.discount_percent = line.discount
            else:
                if not line.product_id or line.display_type:
                    line.discount_percent = 0.0
    
                if not (line.order_id.pricelist_id and discount_enabled):
                    continue
    
                line.discount_percent = 0.0
    
                if not line.pricelist_item_id._show_discount():
                    continue
    
                line = line.with_company(line.company_id)
                pricelist_price = line._get_pricelist_price()
                base_price = line._get_pricelist_price_before_discount()
    
                if base_price != 0:  # Avoid division by zero
                    discount = (base_price - pricelist_price) / base_price * 100
                    if (discount > 0 and base_price > 0) or (discount < 0 and base_price < 0):
                        line.discount_percent = discount
    
    @api.depends('discount_fixed', 'discount_percent', 'product_uom_qty', 'price_unit')
    def _compute_discount(self):
        for line in self:
            if not line.product_id or line.display_type:
                line.discount = 0.0
            
            if line.discount_percent:
                line.discount = line.discount_percent
            
            elif line.discount_fixed and line.product_uom_qty and line.price_unit:
                line.discount = line.discount_fixed / (line.product_uom_qty * line.price_unit) * 100
            
            else:
                line.discount = 0.0
    
    @api.constrains('discount_fixed', 'discount_percent')
    def _check_both_discounts_set(self):
        for line in self:
            if line.discount_fixed and line.discount_percent:
                raise ValidationError(_("Only 1 discount is allowed per line, either set the fixed discount or the percentage discount, not both!"))
    
    def _prepare_invoice_line(self, **optional_values):
        res = super()._prepare_invoice_line(**optional_values)
        res.update({
            'discount_fixed': self.discount_fixed,
            'discount_percent': self.discount_percent,
        })
        return res
    