# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from odoo.tools.misc import format_amount


class SoFreightInsuranceCostWizard(models.TransientModel):
    _name = 'so.freight.insurance.cost.wizard'
    _inherit = ['manual.exchange.rate.mixin']
    _description = "SO Freight & Insurance Costs Wizard"
    
    sale_order_id = fields.Many2one('sale.order', 'Sale', readonly=True, required=True, ondelete='cascade')
    sale_line_ids = fields.Many2many('sale.order.line', string='Sale Lines', required=True)
    
    freight_cost = fields.Monetary('Freight Cost')
    insurance_cost = fields.Monetary('Insurance Cost')
    
    freight_cost_comp = fields.Monetary('Freight Cost In Sale Currency', compute="_compute_freight_cost_comp", currency_field='base_currency_id')
    insurance_cost_comp = fields.Monetary('Insurance Cost In Sale Currency', compute="_compute_insurance_cost_comp", currency_field='base_currency_id')
    
    currency_id = fields.Many2one('res.currency', 'Costs Currency', required=True, ondelete='cascade')
    base_currency_id = fields.Many2one(related='sale_order_id.currency_id', readonly=True)
    company_id = fields.Many2one(related='sale_order_id.company_id', readonly=True)
    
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
    
    @api.onchange("freight_cost_comp")
    def _onchange_freight_cost_comp(self):
        lines_total = sum(self.sale_line_ids.mapped('price_total'))
        
        for line in self.sale_line_ids:
            if lines_total:
                line.freight_cost = self.base_currency_id.round(line.price_total / lines_total * self.freight_cost_comp)
            else:
                line.freight_cost = 0.0
            line._onchange_freight_insurance_costs()
    
    @api.onchange("insurance_cost_comp")
    def _onchange_insurance_cost_comp(self):
        lines_total = sum(self.sale_line_ids.mapped('price_total'))
        
        for line in self.sale_line_ids:
            if lines_total:
                line.insurance_cost = self.base_currency_id.round(line.price_total / lines_total * self.insurance_cost_comp)
            else:
                line.insurance_cost = 0.0
            line._onchange_freight_insurance_costs()
    
    @api.model
    def default_get(self, default_fields):
        ret = super().default_get(default_fields)
        sale_order = None
        
        if 'sale_order_id' in default_fields and not ret.get('sale_order_id'):
            if self._context.get('active_model') == 'sale.order' and self._context.get('active_id'):
                ret['sale_order_id'] = self._context['active_id']
            else:
                raise ValidationError(_('Sale order not supplied!'))
            
        if 'currency_id' in default_fields and ret.get('sale_order_id'):
            if not sale_order: sale_order = self.env['sale.order'].browse(ret['sale_order_id'])
            ret['currency_id'] = sale_order.currency_id.id
        
        if 'sale_line_ids' in default_fields and ret.get('sale_order_id'):
            if not sale_order: sale_order = self.env['sale.order'].browse(ret['sale_order_id'])
            sale_lines = sale_order.order_line.filtered(lambda sol: not sol.display_type and sol.product_id.type == 'consu' and sol.product_uom_qty)
            if not sale_lines:
                raise ValidationError(_('The sale order has no line with a consumable/tangible type product!'))
            ret['sale_line_ids'] = [(6,0,sale_lines.ids)]
            
            for sol in sale_order.order_line.sudo():
                sol.original_price_unit = sol.price_unit
        
        return ret
    
    def btn_add_costs(self):
        if self.sale_order_id.state not in ('draft', 'sent'):
            raise ValidationError(_('The sale needs to be in draft or sent status to apply the freight/insurance costs!'))
        
        if self.freight_cost_comp < 0.0:
            raise ValidationError(_("Freight cost can't be negative"))
        
        if self.insurance_cost_comp < 0.0:
            raise ValidationError(_("Insurance cost can't be negative"))
        
        if sum(self.sale_line_ids.mapped('freight_cost')) != self.freight_cost_comp:
            raise ValidationError(_('The total amount of freight cost on the product lines (%s) needs to be the same as the total freight cost defined  (%s)!') % (format_amount(self.env, sum(self.sale_line_ids.mapped('freight_cost')), self.base_currency_id), format_amount(self.env, self.freight_cost_comp, self.base_currency_id)))
        
        if sum(self.sale_line_ids.mapped('insurance_cost')) != self.insurance_cost_comp:
            raise ValidationError(_('The total amount of insurance cost on the product lines (%s) needs to be the same as the total insurance cost defined  (%s)!') % (format_amount(self.env, sum(self.sale_line_ids.mapped('insurance_cost')), self.base_currency_id), format_amount(self.env, self.insurance_cost_comp, self.base_currency_id)))
        
        self.sale_order_id.sudo().write({
            'freight_cost': self.freight_cost_comp,
            'insurance_cost': self.insurance_cost_comp
        })
        
        for sale_line in self.sale_line_ids:
            sale_line._onchange_freight_insurance_costs()
        
        log_message = _('Sale updated with')
        if self.freight_cost_comp:
            log_message += _(' freight cost: %s') % format_amount(self.env, self.freight_cost_comp, self.base_currency_id)
            if self.insurance_cost_comp:
                log_message += ', '
        if self.insurance_cost_comp:
            log_message += _(' insurance cost: %s') % format_amount(self.env, self.insurance_cost_comp, self.base_currency_id)
        log_message += '.'
        
        self.sale_order_id.message_post(body=log_message)
        