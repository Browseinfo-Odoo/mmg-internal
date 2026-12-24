# -*- coding: utf-8 -*-

from odoo import models, fields, api
from odoo.tools.float_utils import float_compare

from contextlib import contextmanager


class AccountMove(models.Model):
    _name = "account.move"
    _inherit = ["manual.exchange.rate.mixin", "account.move"]
    
    lines_currency_id = fields.Many2one('res.currency', 'Lines Currency', compute='_compute_lines_currency_id')
    
    @api.depends('line_ids.currency_id')
    def _compute_lines_currency_id(self):
        for acc_mv in self:
            if acc_mv.move_type != 'entry':
                acc_mv.lines_currency_id = acc_mv.currency_id
            
            else:
                acc_mv_foreign_currency = None
                
                for aml in acc_mv.line_ids:
                    if aml.currency_id != acc_mv.company_id.currency_id:
                        if not acc_mv_foreign_currency:
                            acc_mv_foreign_currency = aml.currency_id
                        elif aml.currency_id != acc_mv_foreign_currency:
                            acc_mv_foreign_currency = None
                            break
                
                if acc_mv_foreign_currency:
                    acc_mv.lines_currency_id = acc_mv_foreign_currency
                else:
                    acc_mv.lines_currency_id = acc_mv.company_id.currency_id
    
    @api.depends('apply_manual_exchange', 'manual_exchange_rate')
    def _compute_invoice_currency_rate(self):
        moves_with_manual_fx = self.filtered(lambda acc_mv: acc_mv.apply_manual_exchange and acc_mv.manual_exchange_rate)
        
        for move_with_manual_fx in moves_with_manual_fx:
            move_with_manual_fx.invoice_currency_rate = move_with_manual_fx.manual_exchange_rate
        
        super(AccountMove, (self - moves_with_manual_fx))._compute_invoice_currency_rate()
    
    @api.onchange('lines_currency_id')
    def _onchange_lines_currency_id(self):
        if self.lines_currency_id != self.currency_id:
            self.currency_id = self.lines_currency_id
            
            if self.currency_id == self.company_id.currency_id:
                self.apply_manual_exchange = False
    
    @api.onchange('manual_exchange_rate')
    def onchange_manual_exchange_rate(self):
        ret = super().onchange_manual_exchange_rate()
        self._update_entry_lines_with_fx()
        return ret
    
    @api.onchange('base_per_unit')
    def onchange_base_per_unit(self):
        ret = super().onchange_base_per_unit()
        self._update_entry_lines_with_fx()
        return ret
    
    def _update_entry_lines_with_fx(self):
        for acc_mv in self:
            if acc_mv.move_type == 'entry' and acc_mv.apply_manual_exchange:
                for aml in acc_mv.line_ids:
                    if aml.currency_id == aml.move_id.currency_id and aml.amount_currency:
                        if aml.amount_currency > 0.0:
                            aml.debit = aml.currency_id.round(aml.amount_currency * acc_mv.base_per_unit)
                        else:
                            aml.credit = aml.currency_id.round(aml.amount_currency * acc_mv.base_per_unit * -1)
    
    def _post(self, *args, **kwargs):
        self.validate_manual_fx_rate()
        return super()._post(*args, **kwargs)
    

class AccountMoveLine(models.Model):
    _inherit = "account.move.line"
    
    def _compute_price_unit(self):
        manual_fx_lines = {}
        
        for line in self:
            if line.move_id.apply_manual_exchange and line.move_id.manual_exchange_rate:
                manual_exchange_rate = line.move_id.manual_exchange_rate
            else:
                manual_exchange_rate = None
            
            key = (manual_exchange_rate, line.move_id.company_id.currency_id.id, line.move_id.currency_id.id)
            
            if key not in manual_fx_lines:
                manual_fx_lines[key] = line
            else:
                manual_fx_lines[key] |= line
        
        for (fx_rate, from_currency, to_currency), lines in manual_fx_lines.items():
            if fx_rate:
                lines = lines.with_context(manual_exchange_rate={'rate': fx_rate, 'from_currency': from_currency, 'to_currency': to_currency})
            super(AccountMoveLine, lines)._compute_price_unit()
    
    @api.depends('move_id.manual_exchange_rate', 'move_id.manual_exchange_rate')
    def _compute_currency_rate(self):
        for line in self:
            if line.move_id.apply_manual_exchange and line.currency_id == line.move_id.currency_id:
                line.currency_rate = round(line.move_id.manual_exchange_rate, 11)
            else:
                super(AccountMoveLine, line)._compute_currency_rate()
    
    @contextmanager
    def _sync_invoice(self, container): # copy from base to fix currency_rate comparison
        if container['records'].env.context.get('skip_invoice_line_sync'):
            yield
            return  # avoid infinite recursion
        
        def existing():
            return {
                line: {
                    'amount_currency': line.currency_id.round(line.amount_currency),
                    'balance': line.company_id.currency_id.round(line.balance),
                    'currency_rate': line.currency_rate,
                    'price_subtotal': line.currency_id.round(line.price_subtotal),
                    'move_type': line.move_id.move_type,
                } for line in container['records'].with_context(
                    skip_invoice_line_sync=True,
                ).filtered(lambda l: l.move_id.is_invoice(True))
            }
        
        def changed(fname):
            return line not in before or before[line][fname] != after[line][fname]
        
        def changed_decimal(fname):
            return line not in before or bool(float_compare(before[line][fname], after[line][fname], precision_digits=11))
        
        before = existing()
        yield
        after = existing()
        for line in after:
            if (
                (changed('balance') or changed('move_type'))
                 and not self.env.is_protected(self._fields['amount_currency'], line)
                 and (not changed('amount_currency') or (line not in before and not line.amount_currency))
                 and line.currency_id == line.company_id.currency_id
            ):
                line.amount_currency = line.balance
            if (
                (changed('amount_currency') or changed_decimal('currency_rate') or changed('move_type'))
                and not self.env.is_protected(self._fields['balance'], line)
                and (not changed('balance') or (line not in before and not line.balance))
            ):
                balance = line.company_id.currency_id.round(line.amount_currency / line.currency_rate)
                line.balance = balance
        
        # Since this method is called during the sync, inside of `create`/`write`, these fields
        # already have been computed and marked as so. But this method should re-trigger it since
        # it changes the dependencies.
        self.env.add_to_compute(self._fields['debit'], container['records'])
        self.env.add_to_compute(self._fields['credit'], container['records'])
    
    def _prepare_move_line_residual_amounts(self, aml_values, counterpart_currency, shadowed_aml_values=None, other_aml_values=None):
        other_aml = (other_aml_values or {}).get('aml')
        
        if other_aml:
            if (other_aml.move_id.apply_manual_exchange and other_aml.move_id.manual_exchange_rate and counterpart_currency == other_aml.move_id.currency_id):
                self = self.with_context(forced_rate_from_register_payment=other_aml.move_id.manual_exchange_rate)
            
            elif not self._context.get('forced_rate_from_register_payment'):
                # Replicate get_odoo_rate (internal closure of the super method) with a guaranteed non-None fallback so the crash can never occur.
                aml = aml_values['aml']
                is_aml_payment = bool(aml.move_id.origin_payment_id or aml.move_id.statement_line_id)
                is_other_payment = bool(other_aml.move_id.origin_payment_id or other_aml.move_id.statement_line_id)
                rate = None
                
                if not is_aml_payment and is_other_payment:
                    balance = other_aml._get_reconciliation_aml_field_value('balance', shadowed_aml_values)
                    amount_currency = other_aml._get_reconciliation_aml_field_value('amount_currency', shadowed_aml_values)
                    if not other_aml.company_currency_id.is_zero(balance) and not counterpart_currency.is_zero(amount_currency):
                        rate = abs(amount_currency / balance)
                
                if not rate:
                    exchange_rate_date = aml.move_id.invoice_date if aml.move_id.is_invoice(include_receipts=True) else aml._get_reconciliation_aml_field_value('date', shadowed_aml_values)
                    rate = counterpart_currency._get_conversion_rate(aml.company_currency_id, counterpart_currency, aml.company_id, exchange_rate_date)
                
                if not rate:
                    rate = 1.0
                
                self = self.with_context(forced_rate_from_register_payment=rate)
        
        return super(AccountMoveLine, self)._prepare_move_line_residual_amounts(aml_values, counterpart_currency, shadowed_aml_values=shadowed_aml_values, other_aml_values=other_aml_values)
    