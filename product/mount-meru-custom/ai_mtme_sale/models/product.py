# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError


class ProductTemplate(models.Model):
    _inherit = "product.template"
    
    transport_cost = fields.Boolean('Transport Cost', copy=False, compute='_compute_transport_cost', inverse='_inverse_transport_cost', tracking=True)
    
    @api.depends('product_variant_ids', 'product_variant_ids.transport_cost')
    def _compute_transport_cost(self):
        self = self.with_context(active_test=False)
        unique_variants = self.filtered(lambda template: len(template.product_variant_ids) == 1)
        for template in unique_variants:
            template.transport_cost = template.product_variant_ids.transport_cost
        for template in (self - unique_variants):
            template.transport_cost = False
    
    def _inverse_transport_cost(self):
        for template in self.with_context(active_test=False):
            if len(template.product_variant_ids) == 1:
                template.product_variant_ids.transport_cost = template.transport_cost
    
    @api.depends('transport_cost')
    def _compute_currency_id(self):
        transport_cost_products = self.filtered(lambda prdt: prdt.transport_cost)
        if transport_cost_products:
            transport_cost_products.currency_id = self.env.ref('base.USD')
        
        return super(ProductTemplate, self-transport_cost_products)._compute_currency_id()
    

class Product(models.Model):
    _inherit = "product.product"
    
    transport_cost = fields.Boolean('Transport Cost', copy=False, tracking=True)
    
    @api.constrains('transport_cost', 'type')
    def _check_transport_cost(self):
        for prd in self:
            if prd.transport_cost:
                if prd.type != 'service':
                    raise UserError(_("Transport cost products need to be of type 'service'"))
    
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
        if 'show_consumable_products_of_sale' in self._context:
            if self._context['show_consumable_products_of_sale']:
                domain = [('id','in',self.env['sale.order'].sudo().browse(self._context['show_consumable_products_of_sale']).order_line.product_id.filtered(lambda prd: prd.type == 'consu').mapped('id'))] + (pre_domain or [])
            else:
                domain = [('id','=',0)]
        else:
            domain = pre_domain
        return domain
    