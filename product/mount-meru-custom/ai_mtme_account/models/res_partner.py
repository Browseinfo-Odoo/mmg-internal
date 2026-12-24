# -*- coding: utf-8 -*-

from odoo import models, fields, _

from markupsafe import Markup
from datetime import date


class Partner(models.Model):
    _inherit = 'res.partner'
    
    open_interest_invoice_ids = fields.One2many('account.move', compute='_compute_open_interest_invoice', string='Open Interest Invoice')
    interest_overdue_amount = fields.Monetary('Interest Overdue Amount', compute='_compute_open_interest_invoice')
    
    def _compute_open_interest_invoice(self):
        acc_mvs_env = self.env['account.move'].sudo()
        today = date.today()
        
        for contact in self:
            contact.open_interest_invoice_ids = acc_mvs_env.search([
                ('interest_charged','=',True),
                ('partner_id','in',self.ids),
                ('invoice_date_due','<',today),
            ])
            contact.interest_overdue_amount = sum(contact.open_interest_invoice_ids.mapped('interest_amount'))
    
    def _get_interest_charges_html_table(self):
        self.ensure_one()
        
        rows = [_("<tr><td>Invoice Number</td><td>Total Amount</td><td>Days Overdue</td><td>Interest Charge Rate</td><td>Interest Charges</td></tr>")]
        today = date.today()
        total_interest_amount = 0.0
        
        currency = self.company_id.currency_id
        
        for interest_invoice in self.open_interest_invoice_ids:
            curr_symbol = interest_invoice.currency_id.symbol or interest_invoice.currency_id.name
            interest_amount = interest_invoice.interest_amount
            
            rows.append(f"""
                <tr>
                    <td>{interest_invoice.name}</td>
                    <td>{'%g' % interest_invoice.amount_total} {curr_symbol}</td>
                    <td>{max((today - interest_invoice.invoice_date_due).days, 0)}</td>
                    <td>{interest_invoice.invoice_payment_term_id.interest_description}</td>
                    <td>{'%g' % interest_amount} {curr_symbol}</td>
                </tr>
            """)
            
            if not currency:
                currency = interest_invoice.company_id.currency_id
            
            if interest_invoice.currency_id != currency:
                interest_amount = interest_invoice.currency_id._convert(interest_amount, currency, company=interest_invoice.company_id, date=interest_invoice.invoice_date, round=True)
            
            total_interest_amount += interest_amount
        
        if not currency:
            currency = self.env.company.currency_id
        
        rows.append(f"<tr><td><b>{_('Total Interest Charges to Pay')}</b></td><td colspan='3'></td><td>{'%g' % total_interest_amount} {currency.symbol or currency.name}</td></tr>")
        
        table = f"<table class='table table-bordered o_table'><tbody>{''.join(rows)}</tbody></table>"
        return Markup(table)
    