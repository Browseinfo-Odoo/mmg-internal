# -*- coding: utf-8 -*-

from odoo import models, fields


class ProductTemplate(models.Model):
    _inherit = "product.template"
    
    can_be_expensed = fields.Boolean(tracking=True)
    