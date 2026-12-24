# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class ProductTemplate(models.Model):
    _inherit = "product.template"
    
    product_type = fields.Selection(related='categ_id.product_type', store=True)
    
    generates_code = fields.Boolean(related='categ_id.generates_code', inverse='_inverse_generates_code', readonly=True)
    code_generated = fields.Boolean(compute='_compute_code_generated')
    down_payment_product = fields.Boolean('Down Payment Product', copy=False, compute='_compute_down_payment_product', inverse='_inverse_down_payment_product')
    allowed_loss_percentage = fields.Float('Allowed Loss Percentage')
    
    company_id = fields.Many2one(inverse="_inverse_company_id")
    company_ids = fields.Many2many('res.company', 'product_template_companies_rel', 'product_id', 'company_id', 'Companies', default=lambda self: self.env.company, tracking=True)
    
    taxes_id = fields.Many2many('account.tax', 'product_taxes_rel', 'prod_id', 'tax_id', tracking=True) # initial declarations needed not to crash on SH
    supplier_taxes_id = fields.Many2many('account.tax', 'product_supplier_taxes_rel', 'prod_id', 'tax_id', tracking=True)  # initial declarations needed not to crash on SH
    standard_price = fields.Float(tracking=True)
    default_code = fields.Char(tracking=True)
    categ_id = fields.Many2one(tracking=True)
    uom_po_id = fields.Many2one(tracking=True)
    sale_ok = fields.Boolean(tracking=True)
    purchase_ok = fields.Boolean(tracking=True)
    
    def _inverse_company_id(self):
        for product in self:
            if product.company_id:
                product.write({'company_ids': [(4,product.company_id.id)]})
    
    @api.depends('product_variant_ids', 'product_variant_ids.down_payment_product')
    def _compute_down_payment_product(self):
        unique_variants = self.filtered(lambda template: len(template.product_variant_ids) == 1)
        for template in unique_variants:
            template.down_payment_product = template.product_variant_ids.down_payment_product
        for template in (self - unique_variants):
            template.down_payment_product = False
    
    def _inverse_down_payment_product(self):
        for template in self:
            if len(template.product_variant_ids) == 1:
                template.product_variant_ids.down_payment_product = template.down_payment_product
    
    def _inverse_generates_code(self):
        for prdt in self:
            prdt.product_variant_ids._inverse_generates_code()
    
    def _compute_code_generated(self):
        for prdt in self:
            prdt.code_generated = any(prdt.product_variant_ids.mapped('code_generated'))
    
    @api.onchange('generates_code')
    def _onchange_generates_code(self):
        if self.generates_code and not self.code_generated:
            self.default_code = False
    
    def _create_variant_ids(self):
        ret = super()._create_variant_ids()
        self.product_variant_ids._inverse_generates_code()
        return ret
    
    def btn_set_draft(self):
        if len(self) == 1:
            prds_to_set_draft = self
        else:
            prds_to_set_draft = self.filtered(lambda prdt: prdt.state != 'draft')
        
        return prds_to_set_draft.product_variant_ids.filtered(lambda prd: prd.state != 'draft').btn_set_draft()
    
    def _prepare_variant_values(self, combination):
        var_vals = super()._prepare_variant_values(combination)
        var_vals['down_payment_product'] = self.down_payment_product
        return var_vals
    

class Product(models.Model):
    _inherit = "product.product"
    
    generates_code = fields.Boolean(related='categ_id.generates_code', inverse='_inverse_generates_code', readonly=True)
    code_generated = fields.Boolean(copy=False)
    down_payment_product = fields.Boolean('Down Payment Product', readonly=True, copy=False)
    
    default_code = fields.Char(tracking=True)
    
    @api.constrains('down_payment_product', 'company_id')
    def _check_down_payment_product_unique(self):
        for product in self:
            if product.down_payment_product:
                if product.company_id:
                    dp_prds = self.with_context(active_test=False).search([('down_payment_product','=',True),('company_id','in',(False, product.company_id.id))])
                else:
                    dp_prds = self.with_context(active_test=False).search([('down_payment_product','=',True)])
                if len(dp_prds) > 1:
                    raise ValidationError(_('Only 1 down payment product can be defined per company/entity!'))
    
    def _inverse_generates_code(self):
        for prd in self:
            if prd.generates_code and prd.categ_id and not prd.code_generated:
                prd.default_code = prd.categ_id._generate_new_product_code()
                prd.code_generated = True
    
    @api.onchange('generates_code')
    def _onchange_generates_code(self):
        if self.generates_code and not self.code_generated:
            self.default_code = False
    
    def btn_set_draft(self):
        for prd in self:
            if prd.state != 'draft':
                prd.state = 'draft'
                prd.message_post(body=_('Product set back to draft'))
                
                if prd.product_tmpl_id.product_variant_count == 1:
                    prd.product_tmpl_id.message_post(body=_('Product set back to draft'))
                else:
                    prd.product_tmpl_id.message_post(body=_('Product variant %s set back to draft') % prd.display_name)
                
            else:
                raise ValidationError(_('Only approved products can be set to draft!'))
    
    def _price_compute(self, price_type, uom=None, currency=None, company=None, date=False):
        if not company and self._context.get('price_compute_company'):
            company = self._context.get('price_compute_company')
        return super()._price_compute(price_type, uom=uom, currency=currency, company=company, date=date)
    
    @api.model
    def name_search(self, name='', args=None, operator='ilike', limit=100):
        args = self._change_dynamic_domain(args)
        return super().name_search(name=name, args=args, operator=operator, limit=limit)
    
    @api.model
    @api.readonly
    def web_search_read(self, domain, specification, offset=0, limit=None, order=None, count_limit=None):
        domain = self._change_dynamic_domain(domain)
        return super().web_search_read(domain, specification, offset=offset, limit=limit, order=order, count_limit=count_limit)
    
    @api.model
    @api.readonly
    def web_read_group(self, domain, fields, groupby, limit=None, offset=0, orderby=False, lazy=True):
        domain = self._change_dynamic_domain(domain)
        return super().web_read_group(domain, fields, groupby, limit=limit, offset=offset, orderby=orderby, lazy=lazy)
    
    @api.model
    def read_group(self, domain, fields, groupby, offset=0, limit=None, orderby=False, lazy=True):
        domain = self._change_dynamic_domain(domain)
        return super().read_group(domain, fields, groupby, offset=offset, limit=limit, orderby=orderby, lazy=lazy)
    
    def _change_dynamic_domain(self, pre_domain=None):
        if pre_domain:
            for domain_cell in pre_domain:
                if isinstance(domain_cell, (list, tuple)):
                    if domain_cell[0] == 'company_id':
                        domain_cell[0] = 'company_ids'
        return pre_domain
    