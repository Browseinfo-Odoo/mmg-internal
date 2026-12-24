# -*- coding: utf-8 -*-

from odoo import models, fields, api, _

from datetime import timedelta


class StockLandedCost(models.Model):
    _inherit = 'stock.landed.cost'
    
    def button_validate(self):
        ret = super().button_validate()
        
        for land_cost in self.filtered(lambda lc: lc.state == 'done'):
            lots = self.env['stock.lot']
            
            if land_cost.target_model == 'picking':
                for picking in land_cost.picking_ids:
                    lots |= picking.move_line_ids.lot_id
            
            for lot in lots:
                if lot.standard_price:
                    lc_filter_datetime = land_cost.date + timedelta(days=1)
                    valuations = self.env['stock.valuation.layer'].search([
                        ('lot_id','=',lot.id),
                        ('company_id','=',land_cost.company_id.id),
                        ('create_date','<',lc_filter_datetime),
                        ('quantity','!=',0.0),
                    ])
                    sale_order_lines_to_update_margin = valuations.stock_move_id.picking_id.sale_id.order_line.filtered(lambda sol: sol.product_id == lot.product_id)
                    if sale_order_lines_to_update_margin:
                        sale_order_lines_to_update_margin.write({'purchase_price': lot.standard_price})
                
        return ret
    