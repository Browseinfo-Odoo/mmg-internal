# -*- coding: utf-8 -*-

from odoo import models, fields, api


class AccountMove(models.Model):
    _inherit = 'account.move'
    
    retail_sale = fields.Boolean('Retail Sale Invoice', copy=False, readonly=True)
    block_sale_localization_report = fields.Boolean('Block Sales Localization Report', readonly=True, copy=False)
    delivery_code = fields.Char('Delivery Code', copy=False, tracking=True)
    payment_reference = fields.Char('Payment Reference', copy=False, tracking=True)
    po_code = fields.Char('PO Code', copy=False, tracking=True)
    
    def _reverse_moves(self, default_values_list=None, cancel=False):
        if default_values_list:
            for move, default_values in zip(self, default_values_list):
                default_values.update({
                    'block_sale_localization_report': move.block_sale_localization_report,
                })
        return super()._reverse_moves(default_values_list=default_values_list, cancel=cancel)
    
    @api.depends('retail_sale')
    def _compute_delivery_date(self):
        acc_mvs_to_super = self.env['account.move']
        
        for acc_mv in self:
            retail_sales = acc_mv.line_ids.sale_line_ids.order_id.retail_sale_ids
            
            if retail_sales and retail_sales.mapped('source') == ['Fuelize']:
                acc_mv.delivery_date = max(retail_sales.mapped('date'))
            else:
                acc_mvs_to_super += acc_mv
        
        if acc_mvs_to_super:
            super(AccountMove, acc_mvs_to_super)._compute_delivery_date()
    