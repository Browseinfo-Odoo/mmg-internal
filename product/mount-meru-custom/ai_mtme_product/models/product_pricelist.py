# -*- coding: utf-8 -*-

from odoo import models, fields

from markupsafe import Markup


class ProductPricelist(models.Model):
    _inherit = "product.pricelist"
    
    template = fields.Boolean('Template Pricelist')
    
    def _clone_for_partner(self, partner):
        self.ensure_one()
        
        clean_pricelist_name = partner.name + ' - ' + self.name.replace('Template', '').replace('template', '').replace('  ', ' ').strip()
        
        clone_pricelist = self.with_context(mail_create_nolog=True).copy(default={
            'template': False,
            'name': clean_pricelist_name,
        })
        
        clone_pricelist.message_post(body=Markup(f'Pricelist created for {partner._get_html_link()}'))
        
        return clone_pricelist
    