# -*- coding: utf-8 -*-

from odoo import models, fields, api
from odoo.tools.sql import create_index
from .retail_sale import _SALES_SOURCES, _SALES_TYPES


class BlockSaleLocalizationReport(models.Model):
    _name = 'block.sale.localization.report'
    _description = 'Block Sales Localization Report'
    
    company_id = fields.Many2one('res.company', 'Company', required=True, default=lambda self: self.env.company)
    source = fields.Selection(_SALES_SOURCES, 'Source', required=True)
    sale_type = fields.Selection(_SALES_TYPES, 'Sale Type', required=True)
    
    _sql_constraints = [
        ('unique_company_source_sale_type', 'UNIQUE(company_id, source, sale_type)', 'Same company / source /sale type already exists!')
    ]
    
    def init(self):
        create_index(self._cr, 'block_sale_localization_report_full_idx', 'block_sale_localization_report', ["company_id", "source", "sale_type"])
    
    @api.model
    def check_if_blocked(self, company, source, sale_type):
        return bool(self.sudo().search([('company_id','=',company.id),('source','=',source),('sale_type','=',sale_type)]))
    