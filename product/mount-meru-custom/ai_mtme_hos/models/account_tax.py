# -*- coding: utf-8 -*-

from odoo import models, fields


class AccountTax(models.Model):
    _inherit = 'account.tax'
    
    hos_code = fields.Char('API VAT Code', tracking=True, copy=False)
    