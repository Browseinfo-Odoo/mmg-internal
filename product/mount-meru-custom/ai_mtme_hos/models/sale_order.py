# -*- coding: utf-8 -*-

from odoo import models, fields, api


class SaleOrder(models.Model):
    _inherit = 'sale.order'
    
    retail_sale = fields.Boolean('Retail Sale Invoice', compute='_compute_retail_sale', store=True)
    retail_sale_ids = fields.One2many('retail.sale', 'sale_order_id', 'Retail Sales', readonly=True)
    block_sale_localization_report = fields.Boolean('Block Sales Localization Report', readonly=True, copy=False)
    
    duplicate_rs_flag = fields.Boolean('Duplicate Retail Sales Flag', copy=False, readonly=True) # flag to find duplicate SO #25058
    
    @api.depends('retail_sale_ids')
    def _compute_retail_sale(self):
        for so in self:
            so.retail_sale = bool(so.retail_sale_ids)
    
    def _prepare_confirmation_values(self):
        ret = super()._prepare_confirmation_values()
        
        if self._context.get('no_sale_date_update') and 'date_order' in ret:
            del ret['date_order']
        
        return ret
    
    def _prepare_invoice(self):
        values = super()._prepare_invoice()
        
        values.update({
            'retail_sale': self.retail_sale,
            'block_sale_localization_report': self.block_sale_localization_report,
        })
        
        if retail_sales := self.retail_sale_ids:
            if retail_sales.mapped('source') == ['Fuelize']:
                values['delivery_date'] = max(retail_sales.mapped('date'))
            
            if retail_sales.order_id:
                retail_order = retail_sales.order_id[0]
                if retail_order.po_code:
                    values.update({
                        'delivery_code': retail_order.delivery_code,
                        'payment_reference': retail_order.payment_reference,
                        'po_code': retail_order.po_code,
                        'ref': ' / '.join(f for f in [self.retail_sale_ids[0].location_name, retail_order.delivery_code, retail_order.po_code] if f),
                    })
        
        return values
    