# -*- coding: utf-8 -*-

from odoo import models, fields


class ResCompany(models.Model):
    _inherit = "res.company"
    
    manufual_fx_warning_threshold_perc = fields.Float('Manual FX Warning Threshold', default=0.05)
    manufual_fx_error_threshold_perc = fields.Float('Manual FX Warning Threshold', default=0.2)
    