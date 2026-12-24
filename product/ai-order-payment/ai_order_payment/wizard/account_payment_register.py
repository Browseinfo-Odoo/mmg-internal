# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError

from odoo.addons.account.wizard.account_payment_register import AccountPaymentRegister as BaseAccountPaymentRegister


class AccountPaymentRegister(models.TransientModel):
    _inherit = 'account.payment.register'
    
    sale_order_id = fields.Many2one('sale.order', 'Sale Order', readonly=True)
    purchase_order_id = fields.Many2one('purchase.order', 'Purchase Order', readonly=True)
    
    def _compute_communication(self):
        for wizard in self:
            if wizard.sale_order_id:
                wizard.communication = wizard.sale_order_id.name
            elif wizard.purchase_order_id:
                wizard.communication = wizard.purchase_order_id.name
            else:
                super(AccountPaymentRegister, wizard)._compute_communication()
    
    def _compute_group_payment(self):
        for wizard in self:
            if wizard.sale_order_id or wizard.purchase_order_id:
                wizard.group_payment = False
            else:
                super(AccountPaymentRegister, wizard)._compute_group_payment()
    
    def _get_total_amounts_to_pay(self, batch_results):
        self.ensure_one()
        
        if self.sale_order_id:
            def convert_amount(amt):
                if self.sale_order_id.currency_id != self.currency_id:
                    return self.sale_order_id.currency_id._convert(amt, self.currency_id, self.company_id, self.payment_date)
                else:
                    return amt
            
            return {
                'amount_by_default': convert_amount(self.sale_order_id.amount_residual),
                'full_amount': convert_amount(self.sale_order_id.amount_total),
                'amount_for_difference': convert_amount(self.sale_order_id.amount_residual),
                'full_amount_for_difference': convert_amount(self.sale_order_id.amount_residual),
                'epd_applied': False,
                'installment_mode': False,
                'lines': self.env['account.move.line'],
            }
        
        elif self.purchase_order_id:
            def convert_amount(amt):
                if self.purchase_order_id.currency_id != self.currency_id:
                    return self.purchase_order_id.currency_id._convert(amt, self.currency_id, self.company_id, self.payment_date)
                else:
                    return amt
            
            return {
                'amount_by_default': convert_amount(self.purchase_order_id.amount_residual),
                'full_amount': convert_amount(self.purchase_order_id.amount_total),
                'amount_for_difference': convert_amount(self.purchase_order_id.amount_residual),
                'full_amount_for_difference': convert_amount(self.purchase_order_id.amount_residual),
                'epd_applied': False,
                'installment_mode': False,
                'lines': self.env['account.move.line'],
            }
        
        else:
            return super()._get_total_amounts_to_pay(batch_results)
    
    def _compute_batches(self):
        for wizard in self:
            if wizard.sale_order_id:
                partner = self.sale_order_id.partner_id
                
                wizard.batches = [{
                    'lines': self.sale_order_id,
                    'payment_values': {
                        'partner_id': partner.id,
                        'account_id': partner.property_account_receivable_id.id,
                        'currency_id': self.sale_order_id.currency_id.id,
                        'partner_bank_id': False,
                        'partner_type': 'customer',
                        'payment_type': 'inbound',
                    }
                }]
            
            elif wizard.purchase_order_id:
                partner = self.purchase_order_id.partner_id
                
                wizard.batches = [{
                    'lines': self.purchase_order_id,
                    'payment_values': {
                        'partner_id': partner.id,
                        'account_id': partner.property_account_payable_id.id,
                        'currency_id': self.purchase_order_id.currency_id.id,
                        'partner_bank_id': False,
                        'partner_type': 'supplier',
                        'payment_type': 'outbound',
                    }
                }]
            
            else:
                super(AccountPaymentRegister, wizard)._compute_batches()
    
    def action_create_payments(self):
        self.ensure_one()
        
        if self.sale_order_id:
            #if self.payment_difference < 0.0:
            #    raise UserError(_("The payment can't be bigger than the residual amount of the sale"))
            
            if 'dont_redirect_to_payments' not in self._context:
                self = self.with_context(dont_redirect_to_payments=True, default_sale_order_id=self.sale_order_id.id)
            else:
                self = self.with_context(default_sale_order_id=self.sale_order_id.id)
        
        elif self.purchase_order_id:
            if 'dont_redirect_to_payments' not in self._context:
                self = self.with_context(dont_redirect_to_payments=True, default_purchase_order_id=self.purchase_order_id.id)
            else:
                self = self.with_context(default_purchase_order_id=self.purchase_order_id.id)
        
        user = self.env.user
        
        if not self.env.su and (user.has_group('ai_order_payment.group_register_sale_payment') or user.has_group('ai_order_payment.group_register_purchase_payment')):
            self = self.sudo()
        
        return super(AccountPaymentRegister, self).action_create_payments()
    
    def _create_payment_vals_from_wizard(self, batch_result):
        if self.sale_order_id:
            partner = self.sale_order_id.partner_id
            payment_vals = {
                'date': self.payment_date,
                'amount': self.amount,
                'partner_type': 'customer',
                'payment_type': 'inbound',
                'memo': self.communication,
                'journal_id': self.journal_id.id,
                'company_id': self.company_id.id,
                'currency_id': self.currency_id.id,
                'partner_id': partner.id,
                'partner_bank_id': self.partner_bank_id.id,
                'payment_method_line_id': self.payment_method_line_id.id,
                'destination_account_id': partner.property_account_receivable_id.id,
                'write_off_line_vals': [],
                'sale_order_id': self.sale_order_id.id,
            }
            return payment_vals
        
        elif self.purchase_order_id:
            partner = self.purchase_order_id.partner_id
            payment_vals = {
                'date': self.payment_date,
                'amount': self.amount,
                'partner_type': 'supplier',
                'payment_type': 'outbound',
                'memo': self.communication,
                'journal_id': self.journal_id.id,
                'company_id': self.company_id.id,
                'currency_id': self.currency_id.id,
                'partner_id': partner.id,
                'partner_bank_id': self.partner_bank_id.id,
                'payment_method_line_id': self.payment_method_line_id.id,
                'destination_account_id': partner.property_account_payable_id.id,
                'write_off_line_vals': [],
                'purchase_order_id': self.purchase_order_id.id,
            }
            return payment_vals
        
        else:
            return super()._create_payment_vals_from_wizard(batch_result)
    
    def _init_payments(self, to_process, edit_mode=False):
        if self.sale_order_id or self.purchase_order_id:
            to_process[0]['batch']['lines'] = to_process[0]['to_reconcile'] = self.env['account.move.line']
        return super()._init_payments(to_process, edit_mode=edit_mode)
    
    def _reconcile_payments(self, to_process, edit_mode=False):
        if not self.sale_order_id or not self.purchase_order_id:
            return super()._reconcile_payments(to_process, edit_mode=edit_mode)
    
    def _create_payments(self):
        return super(AccountPaymentRegister, self.with_context(avoid_aml_po_so_recordset_merge_crash=True))._create_payments()
    

base_default_get = BaseAccountPaymentRegister.default_get

def changed_default_get(self, fields_list):
    if self._context.get('active_model') == 'sale.order':
        res = super(BaseAccountPaymentRegister, self).default_get(fields_list)
        
        if 'line_ids' in fields_list and 'line_ids' not in res:
            res['line_ids'] = [(6, 0, [])]
        
        if 'sale_order_id' in fields_list and not res.get('sale_order_id'):
            if len(self._context.get('active_ids', [])) != 1:
                raise UserError(_('Payments can only be recorded 1 sale order at a time.'))
            
            res.update({
                'sale_order_id': self._context['active_ids'][0],
            })
        
        return res
    
    elif self._context.get('active_model') == 'purchase.order':
        res = super(BaseAccountPaymentRegister, self).default_get(fields_list)
        
        if 'line_ids' in fields_list and 'line_ids' not in res:
            res['line_ids'] = [(6, 0, [])]
        
        if 'purchase_order_id' in fields_list and not res.get('purchase_order_id'):
            if len(self._context.get('active_ids', [])) != 1:
                raise UserError(_('Payments can only be recorded 1 purchase order at a time.'))
            
            res.update({
                'purchase_order_id': self._context['active_ids'][0],
            })
        
        return res
    
    else:
        return base_default_get(self, fields_list)

BaseAccountPaymentRegister.default_get = changed_default_get
