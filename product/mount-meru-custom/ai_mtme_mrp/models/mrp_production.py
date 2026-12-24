# -*- coding: utf-8 -*-

from odoo import models


class MrpProduction(models.Model):
    _name = "mrp.production"
    _inherit = ["mrp.production", "stock.actual.date.mixin"]
    
    def _get_actual_date_update_triggers(self):
        return super()._get_actual_date_update_triggers() + ["date_finished", "all_move_raw_ids", "all_move_ids"]
    
    def _get_stock_moves(self):
        self.ensure_one()
        return self.all_move_raw_ids + self.all_move_ids
    