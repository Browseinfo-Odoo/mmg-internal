# -*- coding: utf-8 -*-

from odoo import models, fields


class Company(models.Model):
    _inherit = 'res.company'
    
    day_val_product_ids = fields.Many2many(domain="[('type','=','consu'),('company_ids','in',(id, False))]")
    