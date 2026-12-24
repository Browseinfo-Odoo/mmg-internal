# -*- coding: utf-8 -*-

from odoo import models, fields


class Company(models.Model):
    _inherit = "res.company"
    
    weighbridge_uuid = fields.Char('Weighbridge UUID', readonly=True, copy=False)
    