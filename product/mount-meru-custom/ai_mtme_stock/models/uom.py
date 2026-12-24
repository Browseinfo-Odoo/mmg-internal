# -*- coding: utf-8 -*-

from odoo import models, api


class Uom(models.Model):
    _inherit = "uom.uom"
    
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
        if self._context.get('filter_uom_weights_only'):
            weights_category = self.env.ref('uom.product_uom_categ_kgm', raise_if_not_found=False)
            if weights_category:
                domain = [('category_id','=',weights_category.id)] + (pre_domain or [])
            else:
                domain = pre_domain
        else:
            domain = pre_domain
        return domain
    