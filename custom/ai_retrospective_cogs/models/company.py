# -*- coding: utf-8 -*-

from odoo import models, fields


class Company(models.Model):
    _inherit = "res.company"
    
    day_val_product_ids = fields.Many2many('product.product', 'res_company_daily_stock_val_products_rel', 'company_id', 'product_id', 'Products To Evaluate', domain="[('type','=','consu'),('company_id','in',(id, False))]", help='If set, only the selected products will be the target of the daily valuation and COGS rerun. If not set, all company tangible products will be evaluated.')
    last_prd_val_date = fields.Date('Last Product Valuation Update Date', readonly=True)
    