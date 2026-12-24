# -*- coding: utf-8 -*-

from odoo import models, fields


class StockMove(models.Model):
    _inherit = "stock.move"
    
    effective_date_done = fields.Date("Actual Delivered/Received", readonly=True, copy=False, index=True)
    
    def init(self):
        super().init()
        
        self._cr.execute("SELECT 1 FROM stock_move WHERE effective_date_done IS NOT NULL LIMIT 1;")
        if not self._cr.fetchone():
            self._cr.execute("UPDATE stock_move SET effective_date_done=date::DATE WHERE state = 'done';")
    
    def _action_done(self, *args, **kwargs):
        done_moves = super()._action_done(*args, **kwargs)
        
        today = fields.Date.today()
        dpv_env = self.env['daily.product.valuation'].sudo()
        
        for done_move in done_moves:
            if done_move.picking_id:
                done_move.effective_date_done = done_move.picking_id.effective_date_done or today
            else:
                done_move.effective_date_done = today
            
            is_in_move = done_move.location_id.usage not in ('internal', 'transit') and done_move.location_dest_id.usage in ('internal', 'transit')
            is_out_move = not is_in_move and done_move.location_id.usage in ('internal', 'transit') and done_move.location_dest_id.usage not in ('internal', 'transit')
            if is_in_move or is_out_move:
                dpv = dpv_env.search([
                    ('company_id','=',done_move.company_id.id),
                    ('product_id','=',done_move.product_id.id),
                    ('date','=',done_move.effective_date_done),
                ], limit=1)
                
                if dpv:
                    company = done_move.company_id
                    quantity = done_move.quantity
                    
                    dpv_update_values = {'stock_move_ids': [(4,done_move.id)]}
                    
                    if is_in_move:
                        if done_move.purchase_line_id:
                            move_currency = done_move.purchase_line_id.currency_id
                            move_valuation = move_currency.round(done_move.purchase_line_id.price_unit * quantity)
                        else:
                            move_currency = company.currency_id
                            move_valuation = move_currency.round((dpv.in_avg_cost or dpv.in_avg_cost.out_avg_cost or done_move.with_company(company).standard_price) * quantity)
                        
                        if move_currency != company.currency_id:
                            move_valuation = move_currency._convert(move_valuation, company.currency_id, company=company, date=done_move.effective_date_done, round=True)
                        
                        dpv_update_values.update({
                            'in_qty': dpv.in_qty + quantity,
                            'in_valuation': dpv.in_valuation + move_valuation,
                        })
                        
                    else:
                        dpv_update_values.update({
                            'out_qty': dpv.out_qty + quantity,
                        })
                    
                    dpv.write(dpv_update_values)
            
        return done_moves
    