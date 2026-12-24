# -*- coding: utf-8 -*-

from odoo import models, fields, _

from datetime import date


class AccountPaymentTerm(models.Model):
    _inherit = 'account.payment.term'
    
    interest_charge = fields.Selection([('yearly_percentage', 'Yearly [Percentage]'), ('daily_fixed', 'Daily [Fixed]')], 'Interest Charge')
    yearly_percentage = fields.Float('Interest Yearly Percentage')
    daily_fixed = fields.Monetary('Interest Daily Amount', currency_field='currency_id')
    interest_description = fields.Char(compute='_compute_interest_description')
    
    def _compute_interest_description(self):
        for acc_mv in self:
            if acc_mv.interest_charge == 'yearly_percentage':
                acc_mv.interest_description = (f"{'%g' % acc_mv.yearly_percentage}%" + ' ' + _('Annually'))
            elif acc_mv.interest_charge == 'daily_fixed':
                acc_mv.interest_description = (f"{'%g' % acc_mv.daily_fixed} {acc_mv.currency_id.symbol or acc_mv.currency_id.name}" + ' ' + _('Per Day'))
            else:
                acc_mv.interest_description = ''
    
    def _calc_interest(self, amount, from_date, to_date=date.today()):
        if from_date and to_date:
            days_diff = (to_date - from_date).days
            
            if days_diff > 0:
                if self.interest_charge == 'daily_fixed':
                    return days_diff * self.daily_fixed
                elif self.interest_charge == 'yearly_percentage':
                    return ((amount * (self.yearly_percentage / 100)) / (to_date.year % 4 and 365 or 366)) * days_diff
        
        return 0.0
    