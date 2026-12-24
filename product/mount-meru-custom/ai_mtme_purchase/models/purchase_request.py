# -*- coding: utf-8 -*-

from odoo import models, fields, api


class PurchaseRequest(models.Model):
    _inherit = 'purchase.request'
    
    is_name_editable = fields.Boolean(default=False, compute='_compute_is_name_editable')
    can_reset = fields.Boolean(compute='_compute_button_draft')
    project_id = fields.Many2one('project.project', 'Project')
    
    def _compute_is_name_editable(self):
        for purc_req in self:
            purc_req.is_name_editable = False
    
    def _compute_button_draft(self):
        for purc_req in self:
            if purc_req.state in ('to_approve','approved','rejected','done') and all(po.state not in ('purchase', 'done') for po in purc_req.line_ids.purchase_lines.order_id):
                purc_req.can_reset = True
            else:
                purc_req.can_reset = False
    

class PurchaseRequestLine(models.Model):
    _inherit = 'purchase.request.line'
    
    estimated_lead_time = fields.Integer('Estimated Lead Time', help="Estimated lead time in days based on the last Purchase Order.")
    estimated_unit_cost = fields.Monetary('Unit Cost', compute='_compute_estimated_unit_cost', precompute=True, store=True, readonly=False)
    estimated_cost = fields.Monetary(compute='_compute_estimated_cost', store=True, readonly=True)
    
    @api.depends('product_id', 'currency_id')
    def _compute_estimated_unit_cost(self):
        pol_env = self.env['purchase.order.line']
        
        for prl in self:
            if prl.product_id:
                pr_currency = (prl.currency_id or self.env.company.currency_id)
                
                last_pol = pol_env.search([
                    ('company_id', '=', (prl.company_id or self.env.company).id),
                    ('state', 'in', ('purchase', 'done')),
                    ('product_id', '=', prl.product_id.id),
                ], order='date_order DESC', limit=1)
                
                if last_pol:
                    unit_cost = last_pol.price_unit
                    po_currency = last_pol.currency_id
                else:
                    unit_cost = prl.product_id.standard_price
                    po_currency = (prl.company_id or self.env.company).currency_id
                
                if po_currency != pr_currency and unit_cost:
                    if prl.request_id.apply_manual_exchange and po_currency == prl.company_id.currency_id:
                        unit_cost *= prl.request_id.manual_exchange_rate
                    else:
                        unit_cost = po_currency._convert(unit_cost, pr_currency, company=prl.company_id)
                
                prl.estimated_unit_cost = unit_cost
                
            else:
                prl.estimated_unit_cost = 0.0
    
    @api.depends('estimated_unit_cost', 'product_qty')
    def _compute_estimated_cost(self):
        for prl in self:
            prl.estimated_cost = prl.estimated_unit_cost * prl.product_qty
    
    @api.onchange("product_id")
    def onchange_product_id(self):
        ret = super().onchange_product_id()
        
        if self.product_id:
            last_purchase_line_id = self.product_id.last_purchase_line_id
            lead_time = last_purchase_line_id and (last_purchase_line_id.date_planned - last_purchase_line_id.date_order).days or 0
            self.estimated_lead_time = lead_time
            
            anal_dist = self.env['account.analytic.distribution.model']._get_distribution({
                'product_id': self.product_id.id,
                'product_categ_id': self.product_id.categ_id.id,
                'company_id': self.company_id.id or self.request_id.company_id.id or self.env.company.id,
            })
            if anal_dist:
                self.analytic_distribution = anal_dist
            
        else:
            self.estimated_lead_time = False
        
        return ret
    