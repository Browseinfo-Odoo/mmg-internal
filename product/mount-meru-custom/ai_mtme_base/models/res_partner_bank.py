# -*- coding: utf-8 -*-

from odoo import models, fields


class BankAccount(models.Model):
    _inherit = "res.partner.bank"
    
    iban = fields.Char('IBAN Number')
    micr = fields.Char('MICR Number')
    nostro = fields.Char('Nostro A/C Number')
    swift = fields.Char('SWIFT Number')
    branch_address = fields.Char('Branch Address')
    branch_code = fields.Char('Branch Code')
    branch_name = fields.Char('Branch Name')
    