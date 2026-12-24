# -*- coding: utf-8 -*-

from odoo import models, fields


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"
    
    manufual_fx_warning_threshold_perc = fields.Float(related='company_id.manufual_fx_warning_threshold_perc', readonly=False)
    manufual_fx_error_threshold_perc = fields.Float(related='company_id.manufual_fx_error_threshold_perc', readonly=False)
    