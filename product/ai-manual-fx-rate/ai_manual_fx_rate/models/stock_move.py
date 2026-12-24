# -*- coding: utf-8 -*-

from odoo import models, api


class StockMove(models.Model):
    _inherit = "stock.move"
    
    def _get_price_unit(self):
        self.ensure_one()
        
        po = self.picking_id.purchase_id
        if po:
            if po.apply_manual_exchange and po.manual_exchange_rate:
                self = self.with_context(manual_exchange_rate={'rate': po.manual_exchange_rate, 'from_currency': po.company_id.currency_id.id, 'to_currency': po.currency_id.id})
        
        else:
            so = self.picking_id.sale_id
            if so and so.apply_manual_exchange and so.manual_exchange_rate:
                self = self.with_context(manual_exchange_rate={'rate': so.manual_exchange_rate, 'from_currency': so.company_id.currency_id.id, 'to_currency': so.currency_id.id})
        
        return super(StockMove, self)._get_price_unit()
    
    def _generate_valuation_lines_data(self, partner_id, qty, debit_value, credit_value, debit_account_id, credit_account_id, svl_id, description):
        self.ensure_one()
        
        po = self.picking_id.purchase_id
        if po:
            if po.apply_manual_exchange and po.manual_exchange_rate:
                self = self.with_context(manual_exchange_rate={'rate': po.manual_exchange_rate, 'from_currency': po.company_id.currency_id.id, 'to_currency': po.currency_id.id})
        
        else:
            so = self.picking_id.sale_id
            if so and so.apply_manual_exchange and so.manual_exchange_rate:
                self = self.with_context(manual_exchange_rate={'rate': so.manual_exchange_rate, 'from_currency': so.company_id.currency_id.id, 'to_currency': so.currency_id.id})
        
        return super(StockMove, self)._generate_valuation_lines_data(partner_id, qty, debit_value, credit_value, debit_account_id, credit_account_id, svl_id, description)
    