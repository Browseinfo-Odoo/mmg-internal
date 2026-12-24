# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class ProductTemplate(models.Model):
    _inherit = "product.template"
    
    state = fields.Selection([('draft', 'Draft'),('approved', 'Approved')], 'State', compute='_compute_state', default='draft', store=True)
    
    @api.depends('product_variant_ids.state')
    def _compute_state(self):
        for prdt in self:
            if len(prdt.product_variant_ids) == 1:
                prdt.state = prdt.product_variant_ids.state
            elif not prdt.product_variant_ids:
                prdt.state = 'draft'
            else:
                prdt.state = 'approved' if all(v.state == 'approved' for v in prdt.product_variant_ids) else 'draft'
    
    def btn_approve(self):
        if len(self) == 1:
            prds_to_approve = self
        else:
            prds_to_approve = self.filtered(lambda prdt: prdt.state == 'draft')
        
        return prds_to_approve.product_variant_ids.filtered(lambda prd: prd.state == 'draft').btn_approve()
    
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
        if not self._context.get('show_draft_products'):
            domain = [('state','!=','draft')] + (pre_domain or [])
        else:
            domain = pre_domain
        return domain
    

class Product(models.Model):
    _inherit = "product.product"
    
    state = fields.Selection([('draft', 'Draft'),('approved', 'Approved')], 'State', required=True, default='draft', copy=False, readonly=True)
    
    def btn_approve(self):
        if len(self) == 1:
            prds_to_approve = self
        else:
            prds_to_approve = self.filtered(lambda prd: prd.state == 'draft')
        prds_to_approve.approve()
        prds_approved = prds_to_approve.filtered(lambda prd: prd.state == 'approved')
        
        if len(prds_approved) == 1:
            notif_message = _("The product '%s' was approved!") % prds_approved.display_name
        else:
            notif_message = _("%d products were approved!") % len(prds_approved)
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Operation Completed',
                'message': notif_message,
                'type': 'success',
                'sticky': False,
                'next': {'type': 'ir.actions.act_window_close'},
            }
        }
    
    def approve(self):
        for prd in self:
            if prd.state == 'draft':
                prd.state = 'approved'
                prd.message_post(body=_('Product approved'))
                
                if prd.product_tmpl_id.product_variant_count == 1:
                    prd.product_tmpl_id.message_post(body=_('Product approved'))
                else:
                    prd.product_tmpl_id.message_post(body=_('Product variant %s approved') % prd.display_name)
                
            else:
                raise ValidationError(_('Only draft products can be approved!'))
    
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
        if not self._context.get('show_draft_products'):
            domain = [('state','!=','draft')] + (pre_domain or [])
        else:
            domain = pre_domain
        return domain
    