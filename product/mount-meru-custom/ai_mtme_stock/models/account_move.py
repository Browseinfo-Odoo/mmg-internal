# -*- coding: utf-8 -*-

from odoo import models, fields


class AccountMove(models.Model):
    _inherit = 'account.move'
    
    picking_20d_id = fields.Many2one('stock.picking', 'Transfer Reference', copy=False, readonly=True, index=True)
    
    def _stock_account_prepare_anglo_saxon_out_lines_vals(self):
        lines_vals_list = []
        
        for partner, moves in self.grouped('partner_id').items():
            moves = moves.with_context(move_partner=partner)
            lines_vals_list += super(AccountMove, moves)._stock_account_prepare_anglo_saxon_out_lines_vals()
        
        return lines_vals_list
    
    def _stock_account_anglo_saxon_reconcile_valuation(self, *args, **kwargs):
        for partner, moves in self.grouped('partner_id').items():
            moves = moves.with_context(move_partner=partner)
            super(AccountMove, moves)._stock_account_anglo_saxon_reconcile_valuation(*args, **kwargs)
    

class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'
    
    picking_20d_id = fields.Many2one(related='move_id.picking_20d_id')
    
    def _compute_account_id(self):
        ret = super()._compute_account_id()
        
        for line in self:
            if line.partner_id.is_intercompany and line.product_id.categ_id.property_intercomp_stock_account_input_id and line.account_id == line.product_id.categ_id.property_stock_account_input_categ_id:
                line.account_id = line.product_id.categ_id.property_intercomp_stock_account_input_id
        
        return ret
    