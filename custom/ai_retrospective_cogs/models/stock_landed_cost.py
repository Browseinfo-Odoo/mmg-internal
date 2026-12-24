# -*- coding: utf-8 -*-

from odoo import models, fields


class AdjustmentLines(models.Model):
    _inherit = "stock.valuation.adjustment.lines"
    
    date = fields.Date(related='cost_id.date')
    

class StockLandedCost(models.Model):
    _inherit = 'stock.landed.cost'
    
    def button_validate(self):
        ret = super().button_validate()
        
        dpv_env = self.env['daily.product.valuation'].sudo()
        
        for lc in self.sorted('date'):
            for lcl in lc.valuation_adjustment_lines:
                dpv = dpv_env.search([
                    ('company_id','=',lc.company_id.id),
                    ('product_id','=',lcl.product_id.id),
                    ('date','=',lc.date),
                ], limit=1)
                
                if dpv:
                    dpv.write({
                        'landaded_cost_line_ids': [(4,lcl.id)],
                        'in_landed_cost': dpv.in_landed_cost + lcl.additional_landed_cost,
                    })
                
        return ret
    