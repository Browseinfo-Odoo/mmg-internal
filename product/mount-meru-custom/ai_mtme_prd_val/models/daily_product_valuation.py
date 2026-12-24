# -*- coding: utf-8 -*-

from odoo import models, api


class DailyProductValuation(models.Model):
    _inherit = "daily.product.valuation"
    
    @api.model
    def _get_products(self, company):
        company.ensure_one()
        
        if company.day_val_product_ids:
            return company.day_val_product_ids
        else:
            return self.env['product.product'].with_company(company).search([('type','=','consu'), ('company_ids','in',[company.id, False])])
    