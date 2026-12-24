# -*- coding: utf-8 -*-

from odoo import fields, models, api, _
from odoo.exceptions import ValidationError


class AccountPaymentRegister(models.TransientModel):
    _inherit = "account.payment.register"
    
    apply_manual_exchange = fields.Boolean("Apply Manual Exchange", compute='_compute_manual_exchange_rates', precompute=True, store=True, readonly=False)
    manual_exchange_rate = fields.Float("Per Company Currency", digits=(12, 11), compute='_compute_manual_exchange_rates', precompute=True, store=True, readonly=False)
    base_per_unit = fields.Float("Per Unit Currency", digits=(12, 11), compute='_compute_manual_exchange_rates', precompute=True, store=True, readonly=False)
    base_currency_id = fields.Many2one(related='company_id.currency_id', string="Base Currency")
    transaction_currency_id = fields.Many2one(related='currency_id', string="Transaction Currency")
    
    @api.depends('line_ids')
    def _compute_manual_exchange_rates(self):
        for wizard in self:
            invoice = wizard.line_ids.mapped('move_id')
            
            if len(invoice) == 1:
                wizard.apply_manual_exchange = invoice.apply_manual_exchange
                wizard.manual_exchange_rate = invoice.manual_exchange_rate
                wizard.base_per_unit = invoice.base_per_unit
            
            else:
                wizard.apply_manual_exchange = wizard.manual_exchange_rate = wizard.base_per_unit = False
    
    @api.constrains("manual_exchange_rate")
    def _check_manual_exchange_rate(self):
        for record in self:
            if record.apply_manual_exchange and not record.manual_exchange_rate:
                raise UserError(_("Exchange Rate field requires to be set!"))
    
    @api.onchange("apply_manual_exchange", "currency_id", "company_id")
    def _onchange_currency_checks(self):
        if self.apply_manual_exchange and self.company_id and self.currency_id and self.currency_id != self.company_id.currency_id and not self.manual_exchange_rate:
            self.manual_exchange_rate = self.env['res.currency']._get_conversion_rate(self.company_id.currency_id, self.currency_id, company=self.company_id, date=fields.Date.context_today(self))
    
    def _should_update_value(self, current_value, new_value):
        """Compute %ge change between two values to see if we should skip onchange update"""
        if not current_value:
            return True
        change = abs(current_value - new_value)*100/current_value
        return change > 0.01
    
    @api.onchange('base_per_unit')
    def onchange_base_per_unit(self):
        for record in self:
            if record.base_per_unit:
                new_value = 1.0 / record.base_per_unit
                if self._should_update_value(record.manual_exchange_rate, new_value):
                    record.manual_exchange_rate = new_value
    
    @api.onchange('manual_exchange_rate')
    def onchange_manual_exchange_rate(self):
        for record in self:
            if record.manual_exchange_rate:
                new_value = 1.0 / record.manual_exchange_rate
                if self._should_update_value(record.base_per_unit, new_value):
                    record.base_per_unit = new_value
    
    # -----------------------------------------------------------------------
    
    @api.depends('apply_manual_exchange', 'manual_exchange_rate')
    def _compute_payment_difference(self):
        return super()._compute_payment_difference()
    
    @api.onchange('apply_manual_exchange', 'manual_exchange_rate')
    def _compute_amount(self):
        return super()._compute_amount()
    
    def _onchange_currency_id(self):
        if self.apply_manual_exchange and self.manual_exchange_rate:
            self = self.with_context(manual_exchange_rate={'rate': self.manual_exchange_rate, 'from_currency': self.company_id.currency_id.id, 'to_currency': self.currency_id.id})
        return super(AccountPaymentRegister, self)._onchange_currency_id()
    
    def _create_payment_vals_from_wizard(self, batch_result):
        if self.apply_manual_exchange and self.manual_exchange_rate:
            self = self.with_context(manual_exchange_rate={'rate': self.manual_exchange_rate, 'from_currency': self.company_id.currency_id.id, 'to_currency': self.currency_id.id})
        return super(AccountPaymentRegister, self)._create_payment_vals_from_wizard(batch_result)
    
    def _convert_to_wizard_currency(self, installments):
        if self.apply_manual_exchange and self.manual_exchange_rate:
            for installment in installments:
                installment['line'] = installment['line'].with_context(manual_exchange_rate={'rate': self.manual_exchange_rate, 'from_currency': self.company_id.currency_id.id, 'to_currency': installment['line'].currency_id.id})
            self = self.with_context(manual_exchange_rate={'rate': self.manual_exchange_rate, 'from_currency': self.company_id.currency_id.id, 'to_currency': self.currency_id.id})
        return super(AccountPaymentRegister, self)._convert_to_wizard_currency(installments)
    
    def _init_payments(self, to_process, edit_mode=False):
        if self.apply_manual_exchange and self.manual_exchange_rate:
            for to_process_ind in to_process:
                to_process_ind['create_vals'].update({
                    'apply_manual_exchange': self.apply_manual_exchange,
                    'manual_exchange_rate': self.manual_exchange_rate,
                    'base_per_unit': self.base_per_unit,
                })
        return super()._init_payments(to_process, edit_mode=edit_mode)
    