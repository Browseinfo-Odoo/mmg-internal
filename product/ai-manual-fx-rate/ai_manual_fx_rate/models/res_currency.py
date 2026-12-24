# -*- coding: utf-8 -*-

from odoo import models, api


class Currency(models.Model):
    _inherit = "res.currency"
    
    @api.model
    def _get_conversion_rate(self, from_currency, to_currency, company=None, date=None):
        if from_currency != to_currency and self._context.get('manual_exchange_rate'):
            manual_rate = self._context['manual_exchange_rate'].get('rate')
            manual_from_currency = self._context['manual_exchange_rate'].get('from_currency')
            manual_to_currency = self._context['manual_exchange_rate'].get('to_currency')
            
            if manual_rate and manual_from_currency and manual_to_currency and from_currency and to_currency:
                if from_currency.id == manual_from_currency and to_currency.id == manual_to_currency:
                    return manual_rate
                
                if from_currency.id == manual_to_currency and to_currency.id == manual_from_currency:
                    return 1 / manual_rate
        
        return super()._get_conversion_rate(from_currency, to_currency, company=company, date=date)
    