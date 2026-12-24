# -*- coding: utf-8 -*-

from odoo import models, _
from odoo.exceptions import ValidationError


class AccountMove(models.Model):
    _inherit = "account.move"
    
    def _post(self, soft=True):
        posted_moves = super()._post(soft=soft)
        
        for posted_move in posted_moves:
            if posted_move.amount_residual > 0.0:
                order_payments = (posted_move.line_ids.sale_line_ids.order_id.payment_ids | posted_move.line_ids.purchase_order_id.payment_ids).filtered(lambda paym: paym.state in ('in_process', 'paid') and not paym.is_reconciled)
                
                for payment in order_payments:
                    if payment.move_id.state != 'posted':
                        raise ValidationError(_("The payment '%s' [ID %s] is posted but its journal entry '%s' [ID %s] is not posted! Please either cancel the payment or post the journal entry to proceed!") % (payment.display_name, payment.id, payment.move_id.display_name, payment.move_id.id))
                    
                    posted_move.reconcile_payment(payment)
                    
                    if posted_move.amount_residual <= 0.0:
                        break
                    
        return posted_moves
    
    def reconcile_payment(self, payment):
        self.ensure_one()
        payment.ensure_one()
        
        acc_mv_lines = self.line_ids.filtered(lambda line: line.account_id.account_type in ('asset_receivable', 'liability_payable') and not line.reconciled)
        if acc_mv_lines:
            payment_lines = payment.move_id.line_ids.filtered(lambda paym_aml: paym_aml.account_id in acc_mv_lines.mapped('account_id') and not paym_aml.reconciled)
            if payment_lines:
                (acc_mv_lines | payment_lines).reconcile()
    

class AccountMoveLine(models.Model):
    _inherit = "account.move.line"
    
    def __add__(self, other):
        if other._name in ('purchase.order', 'sale.order') and self._context.get('avoid_aml_po_so_recordset_merge_crash'):
            return other
        else:
            return super().__add__(other)
    