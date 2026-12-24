# -*- coding: utf-8 -*-

from odoo import models


class StockMove(models.Model):
    _inherit = "stock.move"
    
    def _account_entry_move(self, *args, **kwargs):
        entry_data_list = super()._account_entry_move(*args, **kwargs)
        
        if self.purchase_line_id:
            for entry_data in entry_data_list:
                entry_data['source'] = self.purchase_line_id.order_id.name
        
        return entry_data_list
    