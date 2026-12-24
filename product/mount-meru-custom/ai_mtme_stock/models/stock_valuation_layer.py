# -*- coding: utf-8 -*-

from odoo import models, fields, api


class StockValuationLayer(models.Model):
    _inherit = "stock.valuation.layer"
    
    actual_date_source = fields.Date(compute="_compute_actual_date_source", store=True)
    
    @api.depends("stock_move_id.actual_date_source")
    def _compute_actual_date_source(self):
        for svl in self:
            svl.actual_date_source = svl.stock_move_id.actual_date_source or False
    