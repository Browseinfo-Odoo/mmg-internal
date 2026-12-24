# -*- coding: utf-8 -*-

from odoo import models, api
from odoo.addons.pj_base.models import pj_api


class SupplierInfo(models.Model):
    _inherit = "product.supplierinfo"
    
    @pj_api.log_changes_on_parent('product_tmpl_id', 'seller_ids')
    def write(self, vals):
        return super().write(vals)
    
    @api.model_create_multi
    @pj_api.log_changes_on_parent('product_tmpl_id', 'seller_ids')
    def create(self, vals_list):
        return super().create(vals_list)
    
    @pj_api.log_changes_on_parent('product_tmpl_id', 'seller_ids')
    def unlink(self):
        return super().unlink()
    