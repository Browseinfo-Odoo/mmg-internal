# -*- coding: utf-8 -*-

from odoo import models, fields, api


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'
    
    source = fields.Char(related='move_id.source', readonly=True, store=True, index=True)
    
    vendor_bill_id = fields.Many2one('account.move', 'Vendor Bill', check_company=True)
    cost_of_goods_report = fields.Float('Cost Of Goods', compute='_compute_cost_of_goods_report')
    divison_analytic_account_id = fields.Many2one('account.analytic.account', 'Division Analytic Account', readonly=True)
    
    division = fields.Selection(related='partner_id.division', store=True, readonly=True)
    segment = fields.Selection(related='partner_id.segment', store=True, readonly=True)
    
    total_volume = fields.Float('Total Volume', compute='_compute_total_volume', store=True)
    
    original_price_unit = fields.Float('FOB Unit Price', digits='Product Price', readonly=True, copy=False)
    freight_cost = fields.Float('Freight Cost', copy=False, digits=(16, 4), readonly=True)
    insurance_cost = fields.Float('Insurance Cost', copy=False, digits=(16, 4), readonly=True)
    
    freight_cost_aux = fields.Float('Freight Cost (Aux)', copy=False, digits=(16, 4), help='Freight cost auxiliary field')
    insurance_cost_aux = fields.Float('Insurance Cost (Aux)', copy=False, digits=(16, 4), help='Freight cost auxiliary field')
    price_total_aux = fields.Monetary('Total Amount (Aux)', compute='_compute_price_total_aux')
    
    can_change_tax = fields.Boolean(compute='_compute_can_change_tax', default=lambda self: self.env.user.has_group('ai_mtme_account.change_line_tax_group'))
    
    repo_name = fields.Char('Report Name', compute='_compute_repo_name')
    
    def _compute_repo_name(self):
        for aml in self:
            if not aml.product_id:
                aml.repo_name = aml.name
            else:
                product_name = aml.product_id.name.strip()
                if aml.product_id.product_template_attribute_value_ids:
                    product_name += f" ({', '.join(v.name for v in aml.product_id.product_template_attribute_value_ids)})"
                aml.repo_name = product_name
    
    def _compute_can_change_tax(self):
        user_can_change_tax = self.env.user.has_group('ai_mtme_account.change_line_tax_group')
        for aml in self:
            aml.can_change_tax = user_can_change_tax
    
    def _compute_account_id(self):
        ret = super()._compute_account_id()
        
        for line in self:
            move = line.move_id
            company = move.company_id
            
            if move.partner_id.is_mm_group and line.product_id.type == 'consu':
                if move.move_type.startswith('out_') and company.intercompany_goods_transit_out_id:
                    line.account_id = company.intercompany_goods_transit_out_id
                
                elif move.move_type.startswith('in_') and company.intercompany_goods_transit_in_id:
                    line.account_id = company.intercompany_goods_transit_in_id
        
        return ret
    
    @api.depends('price_total', 'freight_cost_aux', 'insurance_cost_aux')
    def _compute_price_total_aux(self):
        for aml in self:
            aml.price_total_aux = aml.price_total + aml.freight_cost_aux + aml.insurance_cost_aux
    
    @api.depends('freight_cost', 'insurance_cost')
    def _compute_totals(self):
        return super()._compute_totals()
    
    @api.depends('quantity', 'move_id.move_type')
    def _compute_total_volume(self):
        for aml in self:
            sign = -1 if aml.move_id.move_type in ('out_refund', 'in_refund') else 1
            aml.total_volume = (aml.product_id.volume or 0.0) * aml.quantity * sign
    
    def _compute_cost_of_goods_report(self):
        for aml in self:
            if aml.product_id and aml.vendor_bill_id:
                total_cost = qty = 0.0
                
                for bill_line in aml.vendor_bill_id.invoice_line_ids.filtered(lambda il: il.display_type == 'product'):
                    if bill_line.product_id == aml.product_id:
                        total_cost += bill_line.price_total
                        qty += bill_line.quantity
                
                unit_cost = total_cost / qty if qty else 0.0
                aml.cost_of_goods_report = unit_cost * aml.quantity
                
            else:
                aml.cost_of_goods_report = aml.product_id.standard_price * aml.quantity
    
    def _inverse_analytic_distribution(self):
        super()._inverse_analytic_distribution()
        self.move_id._compute_lines_divison_analytic_account_id()
    
    @api.onchange('product_id')
    def _onchange_product_id_for_vendor_bill(self):
        if self.move_id.country_code == 'IN' and self.product_id and self.move_id.move_type == 'out_invoice':
            related_bill = self.sale_line_ids.purchase_line_ids.invoice_lines.move_id
            if related_bill and related_bill.move_type == 'in_invoice' and related_bill.state == 'posted':
                self.vendor_bill_id = related_bill[0]
            else:
                last_bill_line = self.env['account.move.line'].search([
                    ('product_id','=',self.product_id.id),
                    ('move_id.move_type','=','in_invoice'),
                    ('move_id.state','=','posted'),
                    ('company_id','=',(self.move_id.company_id or self.env.company).id),
                ], order='invoice_date DESC', limit=1)
                if last_bill_line:
                    self.vendor_bill_id = last_bill_line.move_id
    
    @api.onchange("freight_cost", "insurance_cost")
    def _onchange_freight_insurance_costs(self):
        if self.original_price_unit and self.quantity:
            self.price_unit = self.original_price_unit + ((self.freight_cost + self.insurance_cost) / self.quantity)
        