# -*- coding: utf-8 -*-

from odoo import models, fields, api, _

from bs4 import BeautifulSoup


class AccountTax(models.Model):
    _inherit = 'account.tax'
    
    description_txt = fields.Char('Description (txt)', compute='_compute_description_txt')
    
    @api.depends('description')
    def _compute_description_txt(self):
        for tax in self:
            if tax.description:
                tax.description_txt = BeautifulSoup(tax.description, "html.parser").get_text()
            else:
                tax.description_txt = False
    
    def browse(self, ids=()):
        ret = super().browse(ids=ids)
        
        if self._context.get('params', {}).get('action') == 'products':
            ret = ret.with_context(params={}).filtered(lambda tax: tax.company_id == self.env.company)
        
        return ret
    