# -*- coding: utf-8 -*-

from odoo import models, fields


class Journal(models.Model):
    _inherit = 'account.journal'
    
    hos_code = fields.Char('HOS Code', copy=False)
    
    _sql_constraints = [
        ('journal_hos_code_uniq', 'unique(hos_code)', 'HOS code needs to be unique!'),
    ]
