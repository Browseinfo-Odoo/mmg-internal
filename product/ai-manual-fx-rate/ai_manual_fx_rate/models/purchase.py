# -*- coding: utf-8 -*-

from odoo import models, api


class PurchaseOrder(models.Model):
    _name = "purchase.order"
    _inherit = ["manual.exchange.rate.mixin", "purchase.order"]
    
    def button_confirm(self, *args, **kwargs):
        self.validate_manual_fx_rate()
        return super().button_confirm(*args, **kwargs)
    
    @api.depends('apply_manual_exchange', 'manual_exchange_rate')
    def _compute_currency_rate(self):
        purchases_with_manual_fx = self.filtered(lambda so: so.apply_manual_exchange and so.manual_exchange_rate)
        
        for purchase_with_manual_fx in purchases_with_manual_fx:
            purchase_with_manual_fx.currency_rate = purchase_with_manual_fx.manual_exchange_rate
        
        super(PurchaseOrder, (self - purchases_with_manual_fx))._compute_currency_rate()
    
    def _prepare_invoice(self):
        res = super()._prepare_invoice()
        
        if self.apply_manual_exchange:
            res.update({
                "apply_manual_exchange": self.apply_manual_exchange,
                "manual_exchange_rate": self.manual_exchange_rate,
                "base_per_unit": self.base_per_unit,
            })
        
        return res
    

class PurchaseOrderLine(models.Model):
    _inherit = "purchase.order.line"
    
    def _compute_price_unit_and_date_planned_and_name(self):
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
            super(PurchaseOrderLine, lines)._compute_price_unit_and_date_planned_and_name()
    
    def _get_stock_move_price_unit(self):
        self.ensure_one()
        
        manual_fx_lines = {}
        
        if self.order_id.apply_manual_exchange and self.order_id.manual_exchange_rate:
            fx_rate = self.order_id.manual_exchange_rate
            from_currency = self.order_id.company_id.currency_id.id
            to_currency = self.order_id.currency_id.id
            self = self.with_context(manual_exchange_rate={'rate': fx_rate, 'from_currency': from_currency, 'to_currency': to_currency})
        
        return super(PurchaseOrderLine, self)._get_stock_move_price_unit()
    
    def _prepare_account_move_line(self, move=False):
        if self.order_id.apply_manual_exchange and self.order_id.manual_exchange_rate:
            self = self.with_context(manual_exchange_rate={'rate': self.order_id.manual_exchange_rate, 'from_currency': self.order_id.company_id.currency_id.id, 'to_currency': self.order_id.currency_id.id})
        return super(PurchaseOrderLine, self)._prepare_account_move_line(move=move)
    