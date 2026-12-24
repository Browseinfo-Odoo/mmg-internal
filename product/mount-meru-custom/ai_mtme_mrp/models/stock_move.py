# -*- coding: utf-8 -*-

from odoo import models


class StockMove(models.Model):
    _inherit = "stock.move"
    
    def _get_source_document_actual_date(self):
        return super()._get_source_document_actual_date() \
            or self.production_id.actual_date \
            or self.raw_material_production_id.actual_date \
            or self.unbuild_id.actual_date
    