# -*- coding: utf-8 -*-

from odoo import models, fields


class PartnerBank(models.Model):
    _inherit = 'res.partner.bank'
    
    ifsc_code = fields.Char('IFSC Code')
    auth_dealer_code = fields.Char('Authorised Dealer Code')
    