# -*- coding: utf-8 -*-

from odoo import models, fields, api, _


class PurchaseOrder(models.Model):
    _inherit = "purchase.order"
    
    amount_residual = fields.Monetary('Residual Amount', compute='_compute_amount_residual')
    amount_residual_currency = fields.Monetary('Residual Amount in Currency', compute='_compute_amount_residual')
    
    payment_amount = fields.Monetary('Paid Amount', compute='_compute_payment_amount', help='Payments amount in purchase currency')
    payment_ids = fields.One2many('account.payment', 'purchase_order_id', 'Payments', copy=False)
    payment_count = fields.Integer('Payments Count', compute='_compute_payment_count')
    
    transaction_ids = fields.One2many('payment.transaction', 'purchase_order_id', 'Payment Transactions', copy=False)
    transaction_count = fields.Integer('Transactions Count', compute='_compute_transaction_count')
    pending_transaction_ids = fields.Many2many('payment.transaction', string="Pending Transactions", compute='_compute_pending_transaction_ids', readonly=True)
    
    can_register_payment = fields.Boolean(compute='_compute_can_register_payment')
    can_register_payment_message = fields.Char('Register Payment', compute='_compute_can_register_payment')
    
    @api.depends('payment_ids')
    def _compute_payment_amount(self):
        for purchase in self.sudo():
            purchase.payment_amount = 0.0
            
            for posted_payment in purchase.payment_ids.filtered(lambda paym: paym.state in ('in_process', 'paid')):
                if posted_payment.currency_id == purchase.currency_id:
                    purchase.payment_amount += posted_payment.amount
                else:
                    purchase.payment_amount += posted_payment.currency_id._convert(posted_payment.amount, purchase.currency_id, purchase.company_id, purchase.date_order, round=True)
    
    @api.depends('amount_total', 'payment_amount')
    def _compute_amount_residual(self):
        for purchase in self:
            purchase.amount_residual = purchase.amount_total - purchase.payment_amount
            purchase.amount_residual_currency = purchase.amount_residual
    
    @api.depends('payment_ids')
    def _compute_payment_count(self):
        for purchase in self.sudo():
            purchase.payment_count = len(purchase.payment_ids)
    
    def _compute_can_register_payment(self):
        for purchase in self:
            if purchase.state not in ('purchase', 'done'):
                purchase.can_register_payment = False
                purchase.can_register_payment_message = _('Purchase not posted or completed')
            elif purchase.invoice_ids.filtered(lambda inv: inv.state != 'cancel'):
                purchase.can_register_payment = False
                purchase.can_register_payment_message = _('Purchase invoiced, payments to be registered at the invoice')
            elif purchase.payment_amount >= purchase.amount_total:
                purchase.can_register_payment = False
                purchase.can_register_payment_message = _('Purchase already fully paid')
            else:
                purchase.can_register_payment = True
                purchase.can_register_payment_message = False
    
    @api.depends('transaction_ids')
    def _compute_pending_transaction_ids(self):
        for purchase in self.sudo():
            purchase.pending_transaction_ids = purchase.transaction_ids.filtered(lambda tx: tx.state == 'pending')
    
    @api.depends('transaction_ids')
    def _compute_transaction_count(self):
        for purchase in self.sudo():
            purchase.transaction_count = len(purchase.transaction_ids)
        
    def action_register_payment(self):
        return {
            'name': _('Register Payment'),
            'res_model': 'account.payment.register',
            'view_mode': 'form',
            'context': {
                'active_model': 'purchase.order',
                'active_ids': self.ids,
            },
            'target': 'new',
            'type': 'ir.actions.act_window',
        }
    
    def action_view_payment(self):
        self.ensure_one()
        
        action = {
            'name': f"{self.display_name} " + _("Payments"),
            'type': 'ir.actions.act_window',
            'res_model': 'account.payment',
        }
        if len(self.payment_ids) == 1:
            action.update({
                'res_id': self.payment_ids.id,
                'view_mode': 'form',
            })
        else:
            action.update({
                'view_mode': 'list,form',
                'domain': [('id', 'in', self.payment_ids.ids)],
            })
        return action
    
    def action_view_transaction(self):
        self.ensure_one()
        
        action = {
            'name': f"{self.display_name} " + _("Transactions"),
            'type': 'ir.actions.act_window',
            'res_model': 'payment.transaction',
        }
        if len(self.transaction_ids) == 1:
            action.update({
                'res_id': self.transaction_ids.id,
                'view_mode': 'form',
            })
        else:
            action.update({
                'view_mode': 'list,form',
                'domain': [('id', 'in', self.transaction_ids.ids)],
            })
        return action
    