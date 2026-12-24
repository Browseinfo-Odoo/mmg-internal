# -*- coding: utf-8 -*-

from odoo import models, fields, api, _


class ProductTemplate(models.Model):
    _inherit = 'product.template'
    
    zm_cis_code = fields.Char('SI Product Code', compute='_compute_zm_cis_vals', inverse='_inverse_zm_cis_code')
    zm_cis_package_code = fields.Char('SI Package Code', compute='_compute_zm_cis_vals', inverse='_inverse_zm_cis_package_code')
    zm_cis_uom_code = fields.Char('SI UoM Code', compute='_compute_zm_cis_vals', inverse='_inverse_zm_cis_uom_code')
    zm_cis_price_factor = fields.Char('SI Price Factor', default='1', compute='_compute_zm_cis_vals', inverse='_inverse_zm_cis_price_factor')
    zm_cis_class_code = fields.Char('SI Category Code', compute='_compute_zm_cis_vals', inverse='_inverse_zm_cis_class_code')
    zm_supp_categ_code = fields.Char('SI Supplied Category', compute='_compute_zm_cis_vals', inverse='_inverse_zm_supp_categ_code')
    
    def _compute_zm_cis_vals(self):
        unique_variants = self.filtered(lambda template: len(template.product_variant_ids) == 1)
        for template in unique_variants:
            template.zm_cis_code = template.product_variant_ids.zm_cis_code
            template.zm_cis_package_code = template.product_variant_ids.zm_cis_package_code
            template.zm_cis_uom_code = template.product_variant_ids.zm_cis_uom_code
            template.zm_cis_price_factor = template.product_variant_ids.zm_cis_price_factor
            template.zm_cis_class_code = template.product_variant_ids.zm_cis_class_code
            template.zm_supp_categ_code = template.product_variant_ids.zm_supp_categ_code
        
        for template in (self - unique_variants):
            template.zm_cis_code = template.zm_cis_package_code = template.zm_cis_uom_code = \
            template.zm_cis_price_factor = template.zm_cis_class_code = template.zm_supp_categ_code = False
    
    def _inverse_zm_cis_code(self):
        for template in self:
            if len(template.product_variant_ids) == 1:
                template.product_variant_ids.zm_cis_code = template.zm_cis_code
    
    def _inverse_zm_cis_package_code(self):
        for template in self:
            if len(template.product_variant_ids) == 1:
                template.product_variant_ids.zm_cis_package_code = template.zm_cis_package_code
    
    def _inverse_zm_cis_uom_code(self):
        for template in self:
            if len(template.product_variant_ids) == 1:
                template.product_variant_ids.zm_cis_uom_code = template.zm_cis_uom_code
    
    def _inverse_zm_cis_price_factor(self):
        for template in self:
            if len(template.product_variant_ids) == 1:
                template.product_variant_ids.zm_cis_price_factor = template.zm_cis_price_factor
    
    def _inverse_zm_cis_class_code(self):
        for template in self:
            if len(template.product_variant_ids) == 1:
                template.product_variant_ids.zm_cis_class_code = template.zm_cis_class_code
    
    def _inverse_zm_supp_categ_code(self):
        for template in self:
            if len(template.product_variant_ids) == 1:
                template.product_variant_ids.zm_supp_categ_code = template.zm_supp_categ_code
    

class Product(models.Model):
    _inherit = 'product.product'
    
    zm_cis_code = fields.Char('SI Product Code')
    zm_cis_package_code = fields.Char('SI Package Code')
    zm_cis_uom_code = fields.Char('SI UoM Code')
    zm_cis_price_factor = fields.Char('SI Price Factor', default='1')
    zm_cis_class_code = fields.Char('SI Category Code')
    zm_supp_categ_code = fields.Char('SI Supplied Category')
    