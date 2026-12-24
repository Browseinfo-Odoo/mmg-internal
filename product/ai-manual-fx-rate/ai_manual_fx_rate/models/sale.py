# -*- coding: utf-8 -*-

from odoo import models, fields, api


class SaleOrder(models.Model):
    _name = "sale.order"
    _inherit = ["manual.exchange.rate.mixin", "sale.order"]
    
    company_currency_id = fields.Many2one(string='Company Currency', related='company_id.currency_id', readonly=True)
    
    @api.depends('apply_manual_exchange', 'manual_exchange_rate')
    def _compute_currency_rate(self):
        sales_with_manual_fx = self.filtered(lambda so: so.apply_manual_exchange and so.manual_exchange_rate)
        
        for sale_with_manual_fx in sales_with_manual_fx:
            sale_with_manual_fx.currency_rate = sale_with_manual_fx.manual_exchange_rate
        
        super(SaleOrder, (self - sales_with_manual_fx))._compute_currency_rate()
    
    def action_confirm(self, *args, **kwargs):
        self.validate_manual_fx_rate()
        return super().action_confirm(*args, **kwargs)
    
    def _prepare_invoice(self):
        res = super()._prepare_invoice()
        res.update({
            "apply_manual_exchange": self.apply_manual_exchange,
            "manual_exchange_rate": self.manual_exchange_rate,
            "base_per_unit": self.base_per_unit,
        })
        return res
    

class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"
    
    def _compute_price_unit(self):
        manual_fx_lines = {}
        
        for line in self:
            if line.order_id.apply_manual_exchange and line.order_id.manual_exchange_rate:
                manual_exchange_rate = line.order_id.manual_exchange_rate
            else:
                manual_exchange_rate = None
            
            key = (manual_exchange_rate, line.order_id.company_id.currency_id.id, line.order_id.currency_id.id)
            
            if key not in manual_fx_lines:
                manual_fx_lines[key] = line
            else:
                manual_fx_lines[key] |= line
        
        for (fx_rate, from_currency, to_currency), lines in manual_fx_lines.items():
            if fx_rate:
                lines = lines.with_context(manual_exchange_rate={'rate': fx_rate, 'from_currency': from_currency, 'to_currency': to_currency})
            super(SaleOrderLine, lines)._compute_price_unit()
    