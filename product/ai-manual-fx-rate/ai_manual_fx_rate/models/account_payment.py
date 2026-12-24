# -*- coding: utf-8 -*-

from odoo import models


class AccountPayment(models.Model):
    _name = "account.payment"
    _inherit = ["manual.exchange.rate.mixin", "account.payment"]
    
    def action_post(self, *args, **kwargs):
        self.validate_manual_fx_rate()
        return super().action_post(*args, **kwargs)
    
    def _generate_journal_entry(self, *args, **kwargs):
        for payment in self:
            if payment.apply_manual_exchange and payment.manual_exchange_rate:
                payment = payment.with_context(manual_exchange_rate={'rate': payment.manual_exchange_rate, 'from_currency': payment.company_id.currency_id.id, 'to_currency': payment.currency_id.id}, default_apply_manual_exchange=True, default_manual_exchange_rate=payment.manual_exchange_rate, default_base_per_unit=payment.base_per_unit)
            super(AccountPayment, payment)._generate_journal_entry(*args, **kwargs)
    