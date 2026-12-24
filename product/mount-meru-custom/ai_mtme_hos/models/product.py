# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError


class Product(models.Model):
    _inherit = 'product.product'
    
    hos_product_code = fields.Char('HOS Product Code', copy=False, tracking=True)
    
    _sql_constraints = [
        ('unique_hos_product_code', 'UNIQUE(hos_product_code)', 'HOS product code needs to be unique!'),
    ]
    

class ProductTemplate(models.Model):
    _inherit = 'product.template'
    
    hos_product_code = fields.Char('HOS Product Code', copy=False, tracking=True, compute='_compute_zm_cis_code_inactive', inverse='_inverse_zm_cis_code_inactive', groups="sales_team.group_sale_manager")
    
    @api.depends('product_variant_ids', 'product_variant_ids.hos_product_code')
    def _compute_zm_cis_code_inactive(self):
        unique_variants = self.filtered(lambda template: len(template.product_variant_ids) == 1)
        for template in unique_variants:
            template.hos_product_code = template.product_variant_ids.hos_product_code
        for template in (self - unique_variants):
            template.hos_product_code = False
    
    def _inverse_zm_cis_code_inactive(self):
        for template in self:
            if len(template.product_variant_ids) == 1:
                template.product_variant_ids.hos_product_code = template.hos_product_code
    

class ProductPricelist(models.Model):
    _inherit = 'product.pricelist'
    
    hos_cash_pricelist = fields.Boolean('Default HOS Cash Pricelist')
    
    @api.constrains('hos_cash_pricelist', 'company_id')
    def _unique_hos_cash_pricelist_check(self):
        for pl in self:
            if pl.hos_cash_pricelist:
                if self.search([('id','!=',pl.id),('hos_cash_pricelist','=',True),('company_id','=',pl.company_id.id)], limit=1):
                    raise UserError(_("Only one 'Default HOS Cash Pricelist' can be set per entity/company!"))
    