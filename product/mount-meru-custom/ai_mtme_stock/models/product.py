# -*- coding: utf-8 -*-

from odoo import models, fields, _


class ProductTemplate(models.Model):
    _inherit = "product.template"
    
    transport_limit = fields.Float('Transport Limit', help='If set, that will be the maximum amount, allowed by the system, for each delivery operation.')
    weight_uom_id = fields.Many2one('uom.uom', 'Preferred Weight UoM', default=lambda self: self.env.ref('uom.product_uom_ton', raise_if_not_found=False))
    
    route_ids = fields.Many2many(tracking=True)
    
    def _get_product_accounts(self):
        accounts = super()._get_product_accounts()
        
        if move_partner := self.env.context.get('move_partner'):
            if move_partner.is_intercompany:
                if self.categ_id.property_intercomp_stock_account_input_id:
                    accounts['stock_input'] = self.categ_id.property_intercomp_stock_account_input_id
                
                if self.categ_id.property_intercomp_stock_account_output_id:
                    accounts['stock_output'] = self.categ_id.property_intercomp_stock_account_output_id
        
        return accounts
    

class ProductProduct(models.Model):
    _inherit = "product.product"
    
    def action_revaluation(self):
        self.ensure_one()
        ctx = dict(self._context, default_product_id=self.id, default_company_id=self.env.company.id)
        return {
            'name': _("Product Revaluation"),
            'view_mode': 'form',
            'res_model': 'stock.valuation.layer.revaluation.req',
            'view_id': self.env.ref('ai_mtme_stock.stock_valuation_layer_revaluation_req_form').id,
            'type': 'ir.actions.act_window',
            'context': ctx,
            'target': 'current'
        }
    

class ProductCategory(models.Model):
    _inherit = 'product.category'
    
    property_intercomp_stock_account_input_id = fields.Many2one(
        'account.account', 'Intercompany Stock Input Account', company_dependent=True, ondelete='restrict',
        domain="[('deprecated', '=', False)]", check_company=True,
        help="""Counterpart journal items for all intercompany incoming stock moves will be posted in this account, unless there is a specific valuation account
                set on the source location. This is the default value for all products in this category. It can also directly be set on each product.""")
    property_intercomp_stock_account_output_id = fields.Many2one(
        'account.account', 'Intercompany Stock Output Account', company_dependent=True, ondelete='restrict',
        domain="[('deprecated', '=', False)]", check_company=True,
        help="""When doing automated inventory valuation, counterpart journal items for all intercompany outgoing stock moves will be posted in this account,
                unless there is a specific valuation account set on the destination location. This is the default value for all products in this category.
                It can also directly be set on each product.""")
    