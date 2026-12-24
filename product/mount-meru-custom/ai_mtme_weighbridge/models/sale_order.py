# -*- coding: utf-8 -*-

from odoo import models, fields, api, _


class SaleOrder(models.Model):
    _inherit = "sale.order"
    
    weighbridge_active = fields.Boolean('Weighbridge Active', compute='_compute_weighbridge_active')
    weighbridge_sync = fields.Boolean('Weighbridge Sync', copy=False, default=True, tracking=True, help='If record to be sent to weighbridge or not.')
    
    number_of_trucks = fields.Integer('No. of Trucks', default=1, tracking=True, groups='ai_mtme_weighbridge.can_change_sale_trucks_group')
    
    @api.depends('warehouse_id')
    def _compute_weighbridge_active(self):
        for so in self:
            so.weighbridge_active = so.warehouse_id.weighbridge_account_id.state == 'active'
    
    def _action_confirm(self):
        return super(SaleOrder, self.with_context(weighbridge_split_by_number_of_trucks=True))._action_confirm()
    