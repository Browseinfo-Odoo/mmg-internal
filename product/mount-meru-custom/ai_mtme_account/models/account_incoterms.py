# -*- coding: utf-8 -*-

from odoo import api, fields, models


class AccountIncoterms(models.Model):
    _inherit = 'account.incoterms'
    
    add_transport_cost = fields.Boolean('Add Transport Cost', help='Add cost of transport to Invoice?')
    