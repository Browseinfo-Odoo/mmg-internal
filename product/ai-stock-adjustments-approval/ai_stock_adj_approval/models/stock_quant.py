# -*- coding: utf-8 -*-

from odoo import fields, models, _
from odoo.exceptions import UserError


class StockQuant(models.Model):
    _inherit = 'stock.quant'
    
    is_approve_custom = fields.Boolean('Approved', copy=False, readonly=True)
    approver_user_id = fields.Many2one('res.users', 'Approver', copy=False, readonly=True)
    
    def btn_approve(self):
        self.action_approve()
    
    def btn_approve_all(self):
        self.env['stock.quant'].search(self.env.context['active_domain']).action_approve()
    
    def action_approve(self):
        stk_qts_approved = self._get_quants_to_approve()
        
        for stk_qt in stk_qts_approved:
            self.is_approve_custom = True
            self.approver_user_id = self.env.user
            self.user_id = False
            stk_qts_approved |= stk_qt
        
        return stk_qts_approved
    
    def action_approve_inventory_quantity_custom(self):
        if any(not rec.inventory_quantity_set for rec in self):
            raise UserError(_("Some of the inventory adjustment lines are still not set."))
        return self.action_approve()
    
    def action_apply_inventory(self):
        quants_to_apply = self._get_quants_to_apply()
        return super(StockQuant, quants_to_apply).action_apply_inventory()
    
    def action_clear_inventory_quantity(self):
        ret = super().action_clear_inventory_quantity()
        self.write({'is_approve_custom': False, 'approver_user_id': False})
        return ret
    
    def _apply_inventory(self):
        quants_to_apply = self._get_quants_to_apply()
        ret = super(StockQuant, quants_to_apply)._apply_inventory()
        quants_to_apply.write({'is_approve_custom': False, 'approver_user_id': False})
        return ret
    
    def _get_quants_to_approve(self):
        return self.filtered(lambda stk_qt: not stk_qt.is_approve_custom and stk_qt.inventory_quantity_set)
    
    def _get_quants_to_apply(self):
        return self.filtered(lambda stk_qt: stk_qt.is_approve_custom and stk_qt.inventory_quantity_set)
    