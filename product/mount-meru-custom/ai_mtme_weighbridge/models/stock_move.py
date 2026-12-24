# -*- coding: utf-8 -*-

from odoo import models, fields, api, _


class StockMove(models.Model):
    _inherit = 'stock.move'

    def _get_new_picking_values(self):
        ret = super()._get_new_picking_values()
        
        if self.sale_line_id.order_id:
            ret['weighbridge_sync'] = self.sale_line_id.order_id.weighbridge_sync
        
        return ret
    