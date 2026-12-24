# -*- coding: utf-8 -*-

from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"
    
    po_standard_terms = fields.Html("Default Purchase Order Terms", related="company_id.po_standard_terms", readonly=False,
        help="Company-wide Standard Terms & Conditions for Purchase Orders.",
    )
    