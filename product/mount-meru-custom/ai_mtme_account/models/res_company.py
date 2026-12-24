# -*- coding: utf-8 -*-

from odoo import models, fields


class Company(models.Model):
    _inherit = 'res.company'
    
    lut_arn_code = fields.Char('LUT ARN No.')
    iec_code = fields.Char('IEC No.')
    
    intercompany_goods_transit_in_id = fields.Many2one('account.account', 'Intercompany Received Goods in Transit')
    intercompany_goods_transit_out_id = fields.Many2one('account.account', 'Intercompany Delivered Goods in Transit')
    