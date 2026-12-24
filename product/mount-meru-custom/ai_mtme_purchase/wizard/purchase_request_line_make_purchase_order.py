# -*- coding: utf-8 -*-

from odoo import api, models


class PurchaseRequestLineMakePurchaseOrder(models.TransientModel):
    _inherit = "purchase.request.line.make.purchase.order"
    
    @api.model
    def _prepare_purchase_order(self, picking_type, group_id, company, origin):
        data = super()._prepare_purchase_order(picking_type, group_id, company, origin) 
        
        active_model = self.env.context.get("active_model", False)
        request_ids = self.env.context.get("active_ids", False)
        
        if active_model == "purchase.request" and request_ids:
            purchase_request = self.env[active_model].browse(request_ids)
            data.update({
                'source_document_pr': ', '.join(purchase_request.mapped('name')),
                'project_id': purchase_request.project_id.id,
            })
        
        return data
    
    def make_purchase_order(self):
        active_model = self.env.context.get("active_model", False)
        request_ids = self.env.context.get("active_ids", False)
        
        if active_model == "purchase.request" and request_ids:
            purchase_request = self.env[active_model].browse(request_ids)
            self = self.with_context(copy_purchase_request_attachements=purchase_request)
        
        ret = super(PurchaseRequestLineMakePurchaseOrder, self).make_purchase_order()
        self.item_ids.request_id.button_done()
        return ret
    