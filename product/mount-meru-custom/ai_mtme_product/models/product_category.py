# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class ProductCategory(models.Model):
    _inherit = "product.category"
    
    product_type = fields.Selection([('Fuel','Fuel'),('Cylinder','Cylinder'),('Bitumen','Bitumen')], 'Products Type', inverse='_inverse_product_type')
    division = fields.Selection([('Petro','Petro'),('LPG','LPG'),('Lubes','Lubes'),('Bitumen','Bitumen')], inverse='_inverse_division')
    
    generate_code = fields.Boolean('Generate Product Codes', inverse='_inverse_generate_code')
    generate_code_prefix = fields.Char('Code Prefix', size=10)
    generate_code_counter = fields.Integer('Code Counter', readonly=True, copy=False)
    generate_code_start = fields.Integer('Code Start', default=1)
    generate_code_end = fields.Integer('Code End', default=9999)
    
    parent_generate_code = fields.Boolean('Generate Parent Product Code', inverse='_inverse_parent_generate_code', help='If selected, this category will generate the parent/s defined code')
    
    generates_code = fields.Boolean('Generates Codes', compute='_compute_generates_code', recursive=True, store=True)
    parent_generates_code = fields.Boolean(related='parent_id.generates_code', string='Parent Generates Codes')
    
    company_ids = fields.Many2many('res.company', 'product_category_companies_rel', 'category_id', 'company_id', 'Companies', default=lambda self: self.env.company)
    
    @api.depends('generate_code', 'parent_generate_code', 'parent_id.generates_code')
    def _compute_generates_code(self):
        for prd_categ in self:
            prd_categ.generates_code = prd_categ.generate_code or (prd_categ.parent_generate_code and prd_categ.parent_id.generates_code)
    
    def _inverse_generate_code(self):
        for prd_categ in self:
            for prd_categ_child in prd_categ.child_id:
                if not prd_categ_child.generate_code:
                    prd_categ_child.parent_generate_code = prd_categ.generate_code
    
    def _inverse_parent_generate_code(self):
        for prd_categ in self:
            for prd_categ_child in prd_categ.child_id:
                if not prd_categ_child.generate_code:
                    prd_categ_child.parent_generate_code = prd_categ.parent_generate_code
    
    def _inverse_product_type(self):
        for prd_categ in self:
            for prd_categ_child in prd_categ.child_id:
                prd_categ_child.product_type = prd_categ.product_type
    
    def _inverse_division(self):
        for prd_categ in self:
            for prd_categ_child in prd_categ.child_id:
                prd_categ_child.division = prd_categ.division
    
    def _generate_new_product_code(self):
        self.ensure_one()
        
        if self.parent_generate_code:
            categ = self.parent_id
            while True:
                if categ.generate_code or not categ.parent_generate_code:
                    break
                categ = categ.parent_id
        
        elif self.generate_code:
            categ = self
        
        else:
            return None
        
        if categ.generate_code:
            self._cr.execute('SELECT generate_code_prefix, COALESCE(generate_code_counter, 0), generate_code_start, generate_code_end FROM product_category WHERE id = %s FOR UPDATE;', (categ.id,))
            
            code_prefix, code_counter, code_start, code_end = self._cr.fetchone()
            
            next_code_counter = code_counter + code_start
            if next_code_counter > code_end:
                raise ValidationError(_("The product category %s reached its maximum counter of %s and can't generate more sequences!") % (categ.display_name, code_end))
            
            self._cr.execute('UPDATE product_category SET generate_code_counter=COALESCE(generate_code_counter,0)+1 WHERE id = %s', (categ.id,))
            
            return f"{code_prefix}{next_code_counter}"
        