# -*- coding: utf-8 -*-
from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    po_standard_terms = fields.Html(
        string="Default Purchase Order Terms",
        help="Default Standard Terms & Conditions that will prefill new Purchase Orders.",
    )
