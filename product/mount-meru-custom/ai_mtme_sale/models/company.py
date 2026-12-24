# -*- coding: utf-8 -*-

from odoo import models, fields


class Company(models.Model):
    _inherit = 'res.company'
    
    dropship_sale_markup = fields.Float('Dropshipping Price Markup')
    