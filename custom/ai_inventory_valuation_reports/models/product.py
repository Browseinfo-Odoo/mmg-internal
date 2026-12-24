# -*- coding: utf-8 -*-

from odoo import models, fields

from collections import defaultdict


class ProductProduct(models.Model):
    _inherit = "product.product"
    
    def _get_actual_date_stock_level(self, from_date=False, to_date=False):
        domain_quant_loc, domain_move_in_loc, domain_move_out_loc = self._get_domain_locations()
        
        to_date = fields.Date.to_date(to_date)
        
        domain_move_in = [('state', '=', 'done'),('product_id', 'in', self.ids)] + domain_move_in_loc
        domain_move_out = [('state', '=', 'done'),('product_id', 'in', self.ids)] + domain_move_out_loc
        if from_date:
            date_date_expected_domain_from = [('actual_date', '>=', from_date)]
            domain_move_in += date_date_expected_domain_from
            domain_move_out += date_date_expected_domain_from
        if to_date:
            date_date_expected_domain_to = [('actual_date', '<=', to_date)]
            domain_move_in += date_date_expected_domain_to
            domain_move_out += date_date_expected_domain_to
        
        Move = self.env['stock.move'].with_context(active_test=False)
        
        moves_in_res = defaultdict(float)
        moves_out_res = defaultdict(float)
        groupby = ['product_id', 'product_uom']
        for product, uom, quantity in Move._read_group(domain_move_in, groupby, ['quantity:sum']):
            moves_in_res[product.id] += uom._compute_quantity(quantity, product.uom_id)
        for product, uom, quantity in Move._read_group(domain_move_out, groupby, ['quantity:sum']):
            moves_out_res[product.id] += uom._compute_quantity(quantity, product.uom_id)
        
        res = dict()
        for product in self:
            res[product.id] = moves_in_res.get(product.id, 0.0) - moves_out_res.get(product.id, 0.0)
        
        return res
    