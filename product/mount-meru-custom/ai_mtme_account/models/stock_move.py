# -*- coding: utf-8 -*-

from odoo import models


class StockMove(models.Model):
    _inherit = 'stock.move'
    
    def _get_src_account(self, accounts_data):
        if self.partner_id.is_mm_group and self.company_id.intercompany_goods_transit_in_id:
            return self.company_id.intercompany_goods_transit_in_id.id
        else:
            return super()._get_src_account(accounts_data)
    
    def _get_dest_account(self, accounts_data):
        if self.partner_id.is_mm_group and self.company_id.intercompany_goods_transit_out_id:
            return self.company_id.intercompany_goods_transit_out_id.id
        else:
            return super()._get_dest_account(accounts_data)
    