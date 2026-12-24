# -*- coding: utf-8 -*-

from odoo import api, models


class PurchaseRequestLineMakePurchaseOrder(models.TransientModel):
    _inherit = "purchase.request.line.make.purchase.order"
    
    @api.model
    def _prepare_purchase_order(self, *args, **kwargs):
        data = super()._prepare_purchase_order(*args, **kwargs) 
        
        active_model = self.env.context.get("active_model", False)
        request_ids = self.env.context.get("active_ids", False)
        
        if active_model == "purchase.request" and len(request_ids) == 1:
            purchase_request = self.env[active_model].browse(request_ids)
            data.update({
                'currency_id': purchase_request.currency_id.id,
                'apply_manual_exchange': purchase_request.apply_manual_exchange,
                'manual_exchange_rate': purchase_request.manual_exchange_rate,
                'base_per_unit': purchase_request.base_per_unit,
            })
        
        return data
    