# -*- coding: utf-8 -*-

from odoo import models, fields


class Company(models.Model):
    _inherit = 'res.company'
    
    hos_code = fields.Char('API Entity Code', tracking=True, copy=False)
    
    _sql_constraints = [
        ('unique_hos_code', 'UNIQUE(hos_code)', 'API entity code needs to be unique!')
    ]
    