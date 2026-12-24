# -*- coding: utf-8 -*-

from odoo import models, fields, api, _

from datetime import date


class AccountPaymentRegister(models.TransientModel):
    _inherit = 'account.payment.register'
    
    post_dated_check = fields.Boolean('Post Dated Check', compute='_compute_post_dated_check', help="Odoo will send an email reminder to the client, on the payment date defined, for the check to be deposited.")
    
    @api.depends('payment_date')
    def _compute_post_dated_check(self):
        today = date.today()
        for wiz in self:
            if not wiz.payment_date or wiz.payment_date <= today or wiz.payment_type != 'inbound':
                wiz.post_dated_check = False
            else:
                wiz.post_dated_check = True
    
    def _compute_available_journal_ids(self):
        ret = super()._compute_available_journal_ids()
        
        if 'in_receipt' in self.line_ids.move_id.mapped('move_type'):
            for wiz in self:
                wiz.available_journal_ids = wiz.available_journal_ids.filtered(lambda journal: journal.type == 'cash')
        
        return ret
    