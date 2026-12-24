# -*- coding: utf-8 -*-

from odoo import models, fields, api, _


class PurchaseOrder(models.Model):
    _inherit = "purchase.order"
    
    weighbridge_active = fields.Boolean('Weighbridge Active', compute='_compute_weighbridge_active')
    weighbridge_sync = fields.Boolean('Weighbridge Sync', copy=False, default=True, tracking=True, help='If record to be sent to weighbridge or not.')
    
    @api.depends('picking_type_id')
    def _compute_weighbridge_active(self):
        for po in self:
            po.weighbridge_active = po.picking_type_id.warehouse_id.weighbridge_account_id.state == 'active'
    
    def _prepare_picking(self):
        ret = super()._prepare_picking()
        ret['weighbridge_sync'] = self.weighbridge_sync
        return ret
    