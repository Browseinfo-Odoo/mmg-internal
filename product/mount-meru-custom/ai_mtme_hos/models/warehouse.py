# -*- coding: utf-8 -*-

from odoo import models, fields


class Warehouse(models.Model):
    _inherit = 'stock.warehouse'
    _rec_names_search = ['name', 'hos_code']
    
    hos_code = fields.Char('HOS Code', copy=False)
    cash_journal_id = fields.Many2one('account.journal', 'Cash Journal', domain="[('type','=','cash'),('company_id','=',company_id)]")
    hos_pricelist_id = fields.Many2one('product.pricelist', 'HOS Cash Pricelist')
    
    _sql_constraints = [
        ('warehouse_hos_code_uniq', 'unique(hos_code)', 'HOS code needs to be unique!'),
    ]
    