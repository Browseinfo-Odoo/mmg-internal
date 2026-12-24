# -*- coding: utf-8 -*-

from odoo import models, fields


class PurchaseRequest(models.Model):
    _name = 'purchase.request'
    _inherit = ["purchase.request", "manual.exchange.rate.mixin"]
    
    currency_id = fields.Many2one(related=None, readonly=False)
    company_currency_id = fields.Many2one(related='company_id.currency_id', readonly=True, string='Company Currency')
    
    def button_to_approve(self, *args, **kwargs):
        self.validate_manual_fx_rate()
        return super().button_to_approve(*args, **kwargs)
    

class PurchaseRequestLine(models.Model):
    _inherit = 'purchase.request.line'
    
    currency_id = fields.Many2one(related="request_id.currency_id", readonly=True)
    