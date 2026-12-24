# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import UserError


class ManualExchangeRateMixin(models.AbstractModel):
    _name = 'manual.exchange.rate.mixin'
    _description = 'Manual Exchange Rate Fields'
    
    company_id = fields.Many2one("res.company", default=lambda self: self.env.company)
    currency_id = fields.Many2one("res.currency", "Currency", default=lambda self: self.env.company.currency_id)
    apply_manual_exchange = fields.Boolean("Apply Manual Exchange")
    manual_exchange_rate = fields.Float("Per Company Currency", digits=(12, 11))
    base_per_unit = fields.Float("Per Unit Currency", digits=(12, 11))
    base_currency_id = fields.Many2one(related='company_id.currency_id', string="Base Currency")
    transaction_currency_id = fields.Many2one(related='currency_id', string="Transaction Currency")
    
    @api.constrains("manual_exchange_rate")
    def _check_manual_exchange_rate(self):
        for record in self:
            if record.apply_manual_exchange and not record.manual_exchange_rate:
                raise UserError(_("Exchange Rate field requires to be set!"))
    
    @api.onchange("apply_manual_exchange", "currency_id", "company_id")
    def _onchange_currency_checks(self):
        if self.apply_manual_exchange and self.base_currency_id and self.currency_id and self.currency_id != self.base_currency_id:
            self.manual_exchange_rate = self.env['res.currency']._get_conversion_rate(self.base_currency_id, self.currency_id, company=self.company_id, date=fields.Date.context_today(self))
    
    def _should_update_value(self, current_value, new_fx_value):
        """Compute %ge change between two values to see if we should skip onchange update"""
        if not current_value:
            return True
        change = abs(current_value - new_fx_value)*100/current_value
        return change > 0.01
    
    @api.onchange('base_per_unit')
    def onchange_base_per_unit(self):
        if self.apply_manual_exchange:
            new_fx_value = self.base_per_unit and (1.0 / self.base_per_unit) or 0.0
            if self._should_update_value(self.manual_exchange_rate, new_fx_value):
                self.manual_exchange_rate = new_fx_value
    
    @api.onchange('manual_exchange_rate')
    def onchange_manual_exchange_rate(self):
        if self.apply_manual_exchange:
            new_fx_value = self.manual_exchange_rate and (1.0 / self.manual_exchange_rate) or 0.0
            if self._should_update_value(self.base_per_unit, new_fx_value):
                self.base_per_unit = new_fx_value
            
            sys_fx = self.env['res.currency']._get_conversion_rate(self.base_currency_id, self.currency_id, company=self.company_id, date=fields.Date.context_today(self))
            if sys_fx and self.manual_exchange_rate and self.company_id:
                fx_diff = abs(self.manual_exchange_rate - sys_fx)
                
                if self.company_id.manufual_fx_error_threshold_perc and fx_diff > (self.manual_exchange_rate * self.company_id.manufual_fx_error_threshold_perc):
                    return {
                        'warning': {
                            'title': _("Error!"),
                            'message': _("The manual FX set (%s %s per %s) bypasses the block threshold of %s%% of the system FX rate (%s)! Please correct this.") % (round(self.manual_exchange_rate, 11), self.currency_id.name, self.base_currency_id.name, f"{self.company_id.manufual_fx_error_threshold_perc*100:g}", round(sys_fx, 11)),
                        }
                    }
                if self.company_id.manufual_fx_warning_threshold_perc and fx_diff > (self.manual_exchange_rate * self.company_id.manufual_fx_warning_threshold_perc):
                    return {
                        'warning': {
                            'title': _("Warning!"),
                            'message': _("The manual FX set (%s %s per %s) bypasses the warning threshold of %s%% of the system FX rate (%s)! Please make sure this value is correct before proceeding.") % (round(self.manual_exchange_rate, 11), self.currency_id.name, self.base_currency_id.name, f"{self.company_id.manufual_fx_warning_threshold_perc*100:g}", round(sys_fx, 11)),
                        }
                    }
    
    def validate_manual_fx_rate(self):
        for record in self:
            if record.apply_manual_exchange and record.currency_id and record.currency_id != record.base_currency_id and record.company_id.manufual_fx_error_threshold_perc:
                sys_fx = self.env['res.currency']._get_conversion_rate(record.base_currency_id, record.currency_id, company=record.company_id, date=fields.Date.context_today(self))
                fx_diff = abs(record.manual_exchange_rate - sys_fx)
                
                if fx_diff > (self.manual_exchange_rate * self.company_id.manufual_fx_error_threshold_perc):
                    raise UserError(_("The %s %s manual FX set (%s %s per %s) bypasses the block threshold of %s%% of the system FX rate (%s)! Please correct this to proceed.") % (
                        record._description or _('record'),
                        f"'{record.display_name}' [ID {record.id}]",
                        round(self.manual_exchange_rate, 11),
                        self.currency_id.name,
                        self.base_currency_id.name,
                        f"{self.company_id.manufual_fx_error_threshold_perc*100:g}",
                        round(sys_fx, 11)
                    ))
        