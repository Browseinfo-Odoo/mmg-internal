# -*- coding: utf-8 -*-

from odoo import models, fields


class Warehouse(models.Model):
    _inherit = "stock.warehouse"
    
    weighbridge_account_id = fields.Many2one('weighbridge.account', 'Weighbridge Account', ondelete='set null', copy=False)
    