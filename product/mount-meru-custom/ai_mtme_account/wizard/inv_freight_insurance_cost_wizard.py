# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from odoo.tools.misc import format_amount
from odoo.tools import float_round, float_compare


class InvFreightInsuranceCostWizard(models.TransientModel):
    _name = 'inv.freight.insurance.cost.wizard'
    _inherit = ['manual.exchange.rate.mixin']
    _description = "Invoice Freight & Insurance Costs Wizard"
    
    move_id = fields.Many2one('account.move', 'Invoice', readonly=True, required=True, ondelete='cascade')
    move_line_ids = fields.Many2many('account.move.line', string='Invoice Lines', required=True)
    
    freight_cost = fields.Float('Freight Cost', digits=(16, 4))
    insurance_cost = fields.Float('Insurance Cost', digits=(16, 4))
    
    freight_cost_comp = fields.Float('Freight Cost In Sale Currency', compute="_compute_freight_cost_comp", digits=(16, 4))
    insurance_cost_comp = fields.Float('Insurance Cost In Sale Currency', compute="_compute_insurance_cost_comp", digits=(16, 4))
    
    currency_id = fields.Many2one('res.currency', 'Costs Currency', required=True, ondelete='cascade')
    base_currency_id = fields.Many2one(related='move_id.currency_id', readonly=True)
    company_id = fields.Many2one(related='move_id.company_id', readonly=True)
    
    @api.depends('freight_cost', 'base_per_unit')
    def _compute_freight_cost_comp(self):
        for wiz in self:
            if wiz.currency_id == wiz.base_currency_id:
                wiz.freight_cost_comp = wiz.freight_cost
            else:
                wiz.freight_cost_comp = wiz.freight_cost * wiz.base_per_unit
    
    @api.depends('insurance_cost', 'base_per_unit')
    def _compute_insurance_cost_comp(self):
        for wiz in self:
            if wiz.currency_id == wiz.base_currency_id:
                wiz.insurance_cost_comp = wiz.insurance_cost
            else:
                wiz.insurance_cost_comp = wiz.insurance_cost * wiz.base_per_unit
    
    @api.onchange("apply_manual_exchange", "currency_id")
    def _onchange_currency_checks(self):
        if self.currency_id and self.currency_id != self.base_currency_id:
            self.manual_exchange_rate = self.env['res.currency']._get_conversion_rate(self.base_currency_id, self.currency_id, company=self.company_id, date=fields.Date.context_today(self))
    
    @api.onchange("freight_cost_comp", "currency_id")
    def _onchange_freight_cost_comp(self):
        lines_total = sum(self.move_line_ids.mapped('price_total'))
        if self.currency_id:
            lines_total = self.currency_id.round(lines_total)
        
        remaining_amount = self.freight_cost_comp
        for idx, line in enumerate(self.move_line_ids, start=1):
            if lines_total:
                if idx != len(self.move_line_ids):
                    line.freight_cost_aux = float_round(line.price_total / lines_total * self.freight_cost_comp, 4)
                    remaining_amount -= line.freight_cost_aux
                else:
                    line.freight_cost_aux = remaining_amount
            else:
                line.freight_cost_aux = 0.0
    
    @api.onchange("insurance_cost_comp", "currency_id")
    def _onchange_insurance_cost_comp(self):
        lines_total = sum(self.move_line_ids.mapped('price_total'))
        if self.currency_id:
            lines_total = self.currency_id.round(lines_total)
        
        remaining_amount = self.insurance_cost_comp
        for idx, line in enumerate(self.move_line_ids, start=1):
            if lines_total:
                if idx != len(self.move_line_ids):
                    line.insurance_cost_aux = float_round(line.price_total / lines_total * self.insurance_cost_comp, 4)
                    remaining_amount -= line.insurance_cost_aux
                else:
                    line.insurance_cost_aux = remaining_amount
            else:
                line.insurance_cost_aux = 0.0
    
    @api.model
    def default_get(self, default_fields):
        ret = super().default_get(default_fields)
        invoice = None
        
        if 'move_id' in default_fields and not ret.get('move_id'):
            if self._context.get('active_model') == 'account.move' and self._context.get('active_id'):
                ret['move_id'] = self._context['active_id']
            else:
                raise ValidationError(_('Invoice not supplied!'))
        
        if 'currency_id' in default_fields and ret.get('move_id'):
            if not invoice: invoice = self.env['account.move'].browse(ret['move_id'])
            ret['currency_id'] = invoice.currency_id.id
        
        if 'move_line_ids' in default_fields and ret.get('move_id'):
            if not invoice: invoice = self.env['account.move'].browse(ret['move_id'])
            move_lines = invoice.invoice_line_ids.filtered(lambda inv_ln: inv_ln.display_type == 'product' and inv_ln.product_id.type == 'consu' and inv_ln.quantity)
            if not move_lines:
                raise ValidationError(_('The invoice has no line with a consumable/tangible type product!'))
            ret['move_line_ids'] = [(6,0,move_lines.ids)]
            
            for inv_ln in move_lines.sudo():
                inv_ln.original_price_unit = inv_ln.price_unit
        
        return ret
    
    def btn_add_costs(self):
        if self.move_id.state != 'draft':
            raise ValidationError(_('The invoice needs to be in draft status to apply the freight/insurance costs!'))
        
        if self.freight_cost_comp < 0.0:
            raise ValidationError(_("Freight cost can't be negative"))
        
        if self.insurance_cost_comp < 0.0:
            raise ValidationError(_("Insurance cost can't be negative"))
        
        if float_compare(sum(self.move_line_ids.mapped('freight_cost_aux')), self.freight_cost_comp, 4) != 0:
            raise ValidationError(_('The total amount of freight cost on the product lines (%s) needs to be the same as the total freight cost defined  (%s)!') % (round(sum(self.move_line_ids.mapped('freight_cost_aux')), 4), self.freight_cost_comp))
        
        if float_compare(sum(self.move_line_ids.mapped('insurance_cost_aux')), self.insurance_cost_comp, 4) != 0:
            raise ValidationError(_('The total amount of insurance cost on the product lines (%s) needs to be the same as the total insurance cost defined  (%s)!') % (round(sum(self.move_line_ids.mapped('insurance_cost_aux')), 4), self.insurance_cost_comp))
        
        self.move_id.sudo().write({
            'freight_cost': self.freight_cost_comp,
            'insurance_cost': self.insurance_cost_comp
        })
        
        for inv_ln in self.move_line_ids:
            inv_ln.write({
                'freight_cost': inv_ln.freight_cost_aux,
                'insurance_cost': inv_ln.insurance_cost_aux,
                'freight_cost_aux': 0.0,
                'insurance_cost_aux': 0.0,
                'price_unit': inv_ln.original_price_unit + ((inv_ln.freight_cost_aux + inv_ln.insurance_cost_aux) / inv_ln.quantity),
            })
        
        log_message = _('Invoice updated with')
        if self.freight_cost_comp:
            log_message += _(' freight cost: %s') % format_amount(self.env, self.freight_cost_comp, self.base_currency_id)
            if self.insurance_cost_comp:
                log_message += ', '
        if self.insurance_cost_comp:
            log_message += _(' insurance cost: %s') % format_amount(self.env, self.insurance_cost_comp, self.base_currency_id)
        log_message += '.'
        
        self.move_id.message_post(body=log_message)
    