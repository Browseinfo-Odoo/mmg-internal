# -*- coding: utf-8 -*-

from odoo import models


class MrpUnbuild(models.Model):
    _name = "mrp.unbuild"
    _inherit = ["mrp.unbuild", "stock.actual.date.mixin"]
    
    def action_unbuild(self):
        self.ensure_one()
        
        if self.actual_date:
            self = self.with_context(force_period_date=self.actual_date)
        
        return super(MrpUnbuild, self).action_unbuild()
    
    def _get_actual_date_update_triggers(self):
        return super()._get_actual_date_update_triggers() + ["state", "consume_line_ids", "produce_line_ids"]
    
    def _get_stock_moves(self):
        self.ensure_one()
        return self.consume_line_ids + self.produce_line_ids
    