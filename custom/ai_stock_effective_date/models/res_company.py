# -*- coding: utf-8 -*-

from odoo import models, api


class ResCompany(models.Model):
    _inherit = 'res.company'
    
    def _auto_init(self):
        self._cr.execute("""
            SELECT comp.id
            FROM res_company comp
            LEFT JOIN journal_setup_effective jse ON jse.company_id = comp.id
            WHERE jse.id IS NULL
        """)
        for company_id, in self._cr.fetchall():
            self.env['journal.setup.effective'].sudo().create({
                'name': 'Default Effective Stock Journal',
                'company_id': company_id,
            })
        
        return super()._auto_init()
    
    @api.model_create_multi
    def create(self, vals_list):
        companies_created = super().create(vals_list)
        
        for company_created in companies_created:
            self.env['journal.setup.effective'].sudo().create({
                'name': 'Default Effective Stock Journal',
                'company_id': company_created.id,
            })
        
        return companies_created
    