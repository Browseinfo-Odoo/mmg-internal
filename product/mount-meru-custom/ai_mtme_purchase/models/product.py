# -*- coding: utf-8 -*-

from odoo import models, fields, api


class ProductTemplate(models.Model):
    _inherit = 'product.template'
    
    lc_calc_type = fields.Selection([('Quantity','Quantity'),('Receipt','Receipt')], 'Landed Cost Calculation Type')
    lc_currency_id = fields.Many2one('res.currency', 'Landed Cost Currency')
    lc_amount = fields.Monetary('Landed Cost Default Amount', currency_field='lc_currency_id')
    lc_account_id = fields.Many2one('account.account', 'Landed Cost Account', domain=[('deprecated','=',False)], company_dependent=True, ondelete='restrict')
    landed_cost_ids = fields.One2many('product.landed.cost', 'product_tmpl_id', 'Landed Costs Auto Configurations')
    allowed_cost_price_variance = fields.Float('Allowed Cost Price Variance', tracking=True, help="Difference, in percentage of cost price defined, of allowed product purchase cost price. Set as 0 to remove the validation.")
    
    purchase_method = fields.Selection(tracking=True)
    

class ProductProduct(models.Model):
    _inherit = 'product.product'
    
    purchase_line_ids = fields.One2many("purchase.order.line", "product_id", "Last Purchase Order Lines")
    last_purchase_line_id = fields.Many2one("purchase.order.line", "Last Purchase Line", compute="_compute_last_purchase_line_id")
        
    @api.depends_context("company")
    @api.depends("purchase_line_ids.state")
    def _compute_last_purchase_line_id(self):
        for product in self:
            product.last_purchase_line_id = fields.first(
                product.purchase_line_ids.sudo().filtered_domain(
                    [
                        ("state", "in", ["purchase", "done"]),
                        ("company_id", "in", self.env.companies.ids),
                    ]
                )
            )
    

class ProductLandedCost(models.Model):
    _name = 'product.landed.cost'
    _description = 'Product Landed Cost'
    _order = 'company_id, id'
    
    product_tmpl_id = fields.Many2one('product.template', 'Product', required=True, ondelete='cascade')
    lc_product_id = fields.Many2one('product.template', 'LC Product', required=True, ondelete='restrict', domain=[('landed_cost_ok','=',True)])
    calc_type = fields.Selection(related='lc_product_id.lc_calc_type', readonly=True)
    description = fields.Char('Description')
    amount = fields.Monetary('Value', required=True)
    account_id = fields.Many2one('account.account', 'Account', domain="[('deprecated','=',False),('company_ids','=',company_id)]", required=True, ondelete='cascade')
    currency_id = fields.Many2one('res.currency', 'Currency', required=True)
    company_id = fields.Many2one('res.company', 'Company', required=True, default=lambda self: self.env.company)
    
    @api.onchange('company_id')
    def _onchange_company_id(self):
        if self.company_id:
            if not self.currency_id:
                self.currency_id = self.company_id.currency_id
            if self.account_id and self.company_id not in self.account_id.company_ids:
                self.account_id = False
    
    @api.onchange('lc_product_id')
    def _onchange_lc_product_id(self):
        if self.lc_product_id:
            self.account_id = self.lc_product_id.with_company(self.company_id or self.env.company).lc_account_id
            self.amount = self.lc_product_id.lc_amount
            
            if self.lc_product_id.lc_currency_id:
                self.currency_id = self.lc_product_id.lc_currency_id
            