# -*- coding: utf-8 -*-

from odoo import models, fields


class Partner(models.Model):
    _inherit = "res.partner"
    
    pricelist_template = fields.Boolean(related='property_product_pricelist.template', depends=['property_product_pricelist'], readonly=True)
    
    def _inverse_product_pricelist(self):
        for partner in self:
            if partner.pricelist_template:
                partner.property_product_pricelist = partner.property_product_pricelist._clone_for_partner(partner)
        
        return super()._inverse_product_pricelist()
    
    def btn_dummy(self):
        pass  # dummy button just to save the record