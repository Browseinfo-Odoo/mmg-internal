# -*- coding: utf-8 -*-

from odoo import models


class StockWarehouseOrderpoint(models.Model):
    _inherit = "stock.warehouse.orderpoint"
    
    def _get_qty_to_order(self, force_visibility_days=False, qty_in_progress_by_orderpoint={}):
        self.ensure_one()
        
        if not self.product_uom.rounding:
            return False
        else:
            return super()._get_qty_to_order(force_visibility_days=force_visibility_days, qty_in_progress_by_orderpoint=qty_in_progress_by_orderpoint)
    