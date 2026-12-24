# -*- coding: utf-8 -*-

from odoo import models, fields, _
from odoo.exceptions import UserError


class AccountMove(models.Model):
    _inherit = 'account.move'
    
    cha_bill = fields.Boolean('CHA Bill', compute='_compute_cha_bill')
    bl_number = fields.Char('BL Number', tracking=True)
    
    _sql_constraints = [
        ('unique_bl_number', 'UNIQUE(bl_number)', 'BL Number needs to be unique! (Another bill in the system already has the same BL number inserted)')
    ]
    
    def _compute_cha_bill(self):
        for acc_mv in self:
            acc_mv.cha_bill = any(acc_mv.line_ids.purchase_line_id.order_id.mapped('cha_bill'))
    
    def _compute_readonly_draft_fields(self):
        super()._compute_readonly_draft_fields()
        
        for acc_mv in self:
            if not acc_mv.readonly_draft_fields:
                if acc_mv.purchase_order_count and acc_mv.state == 'draft' and acc_mv.move_type != 'in_refund':
                    acc_mv.readonly_draft_fields = True
    
    def _post(self, *args, **kwargs):
        for acc_mv in self:
            if acc_mv.cha_bill and not acc_mv.bl_number:
                raise UserError(_('BL number missing for CHA bill!'))
        return super()._post(*args, **kwargs)
    
    def action_switch_move_type(self, *args, **kwargs):
        in_invoices = self.filtered(lambda acc_mv: acc_mv.move_type == 'in_invoice')
        
        ret = super().action_switch_move_type(*args, **kwargs)
        
        if in_invoices and self._context.get('force_refund_readonly_lines'):
            in_invoices.filtered(lambda acc_mv: acc_mv.move_type == 'in_refund').write({'force_readonly_lines': True})
        
        return ret
    