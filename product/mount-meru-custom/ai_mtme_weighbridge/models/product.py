# -*- coding: utf-8 -*-

from odoo import models, fields, api, _

import logging

_logger = logging.getLogger(__name__)
_FIELDS_TO_UPDATE_WEIGHTBRIDGE = ('name', 'uom_id', 'categ_id', 'weight', 'company_ids', 'product_template_variant_value_ids')


class ProductTemplate(models.Model):
    _inherit = "product.template"
    
    weighbridge_active = fields.Boolean('Weighbridge Active', compute='_compute_weighbridge_active')
    weighbridge_sync = fields.Boolean('Weighbridge Sync', inverse='_inverse_weighbridge_sync', copy=False, default=False, tracking=True, help='If record to be sent to weighbridge or not.')
    
    @api.depends('company_ids')
    def _compute_weighbridge_active(self):
        all_active_weighbridge_accounts = self.env['weighbridge.account'].sudo().search([('state','=','active')])
        
        for prd in self:
            if prd.company_ids:
                prd.weighbridge_active = bool(all_active_weighbridge_accounts.filtered(lambda wacc: wacc.company_id.id in prd.company_ids.ids))
            else:
                prd.weighbridge_active = bool(all_active_weighbridge_accounts)
    
    def _inverse_weighbridge_sync(self):
        for prd_var in self.product_variant_ids:
            if prd_var.weighbridge_sync:
                prd_var._update_to_weighbridge()
            else:
                prd_var._remove_from_weighbridge()
    
    @api.model_create_multi
    def create(self, vals_list):
        product_templates = super().create(vals_list)
        self._cr.precommit.add(product_templates.product_variant_ids._update_to_weighbridge_no_error_raise)
        return product_templates
    
    def write(self, vals):
        res = super(ProductTemplate, self.with_context(avoid_write_product_weighbridge_sync=True)).write(vals)
        
        if not self._context.get('avoid_write_product_weighbridge_sync') and any(fn in _FIELDS_TO_UPDATE_WEIGHTBRIDGE for fn in vals.keys()):
            self._cr.precommit.add(self.product_variant_ids.with_context(avoid_write_product_weighbridge_sync=True)._update_to_weighbridge_no_error_raise)
        
        return res
    
    def btn_force_report_to_weighbridge(self):
        return self.product_variant_ids.btn_force_report_to_weighbridge()
    

class Product(models.Model):
    _inherit = "product.product"
    
    weighbridge_uuid = fields.Char('Weighbridge UUID', readonly=True, copy=False)
    
    #===========================================================================
    # @api.model_create_multi
    # def create(self, vals_list):
    #     products = super().create(vals_list)
    #     products._update_to_weighbridge(raise_exception=False)
    #     return products
    #===========================================================================
    
    def write(self, vals):
        res = super().write(vals)
        
        if not self._context.get('avoid_write_product_weighbridge_sync') and any(fn in _FIELDS_TO_UPDATE_WEIGHTBRIDGE for fn in vals.keys()):
            self._cr.precommit.add(self._update_to_weighbridge_no_error_raise)
        
        return res
    
    def btn_force_report_to_weighbridge(self):
        products_sent_to_weighbridge = self._update_to_weighbridge()
        
        if products_sent_to_weighbridge:
            notification_type = 'success'
            notification_message = _('Product reported to weighbridge successfully')
        else:
            notification_type = 'warning'
            notification_message = _('Product not reported to weighbridge. Check if any of the product companies have any weighbridge account active.')
        
        return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': 'Weighbridge API',
                    'message': notification_message,
                    'type': notification_type,
                    'sticky': False,
                    'next': {'type': 'ir.actions.act_window_close'},
                }
            }
    
    def _update_to_weighbridge(self, raise_exception=True):
        products_sent_to_weighbridge = self.env['product.product']
        products_to_sync_with_weighbridge = self.filtered(lambda prd: prd.weighbridge_sync)
        
        if products_to_sync_with_weighbridge:
            all_active_weighbridge_accounts = self.env['weighbridge.account'].sudo().search([('state','=','active')])
            
            if all_active_weighbridge_accounts:
                for product in products_to_sync_with_weighbridge:
                    if product.company_ids:
                        weighbridge_accounts = all_active_weighbridge_accounts.filtered(lambda wacc: wacc.company_id in product.company_ids)
                    else:
                        weighbridge_accounts = all_active_weighbridge_accounts
                    
                    for weighbridge_account in weighbridge_accounts:
                        try:
                            weighbridge_account._update_product(product)
                            products_sent_to_weighbridge |= product
                            
                        except:
                            if raise_exception:
                                raise
                            else:
                                _logger.exception('Exception caught updating product to weighbridge')
        
        return products_sent_to_weighbridge
    
    def _update_to_weighbridge_no_error_raise(self):
        return self._update_to_weighbridge(raise_exception=False)
    
    def _remove_from_weighbridge(self, raise_exception=True):
        products_removed_from_weighbridge = self.env['product.product']
        
        if self:
            all_active_weighbridge_accounts = self.env['weighbridge.account'].sudo().search([('state','=','active')])
            
            if all_active_weighbridge_accounts:
                for product in self:
                    if product.company_ids:
                        weighbridge_accounts = all_active_weighbridge_accounts.filtered(lambda wacc: wacc.company_id in product.company_ids)
                    else:
                        weighbridge_accounts = all_active_weighbridge_accounts
                    
                    for weighbridge_account in weighbridge_accounts:
                        try:
                            weighbridge_account._remove_product(product)
                            products_removed_from_weighbridge |= product
                            
                        except:
                            if raise_exception:
                                raise
                            else:
                                _logger.exception('Exception caught updating product to weighbridge')
        
        return products_removed_from_weighbridge
    