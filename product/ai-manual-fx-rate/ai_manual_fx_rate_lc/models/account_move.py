# -*- coding: utf-8 -*-

from odoo import models, fields


class AccountMove(models.Model):
    _inherit = 'account.move'
    
    def button_create_landed_costs(self):
        self.ensure_one()
        
        if self.currency_id != self.company_id.currency_id:
            if self.apply_manual_exchange:
                fx = self.base_per_unit
            else:
                fx = self.currency_id._get_conversion_rate(self.currency_id, self.company_id.currency_id, company=self.company_id, date=fields.Date.today())
        else:
            fx = 1.0
        
        landed_costs_lines = self.line_ids.filtered(lambda line: line.is_landed_costs_line)
        
        sign = -1 if self.move_type in ['in_refund'] else 1
        landed_costs = self.env['stock.landed.cost'].with_company(self.company_id).create({
            'vendor_bill_id': self.id,
            'cost_lines': [(0, 0, {
                'product_id': l.product_id.id,
                'name': l.product_id.name,
                'account_id': l.product_id.product_tmpl_id.get_product_accounts()['stock_input'].id,
                'price_unit': self.company_id.currency_id.round(sign * l.price_subtotal * fx),
                'split_method': l.product_id.split_method_landed_cost or 'equal',
            }) for l in landed_costs_lines],
        })
        action = self.env["ir.actions.actions"]._for_xml_id("stock_landed_costs.action_stock_landed_cost")
        return dict(action, view_mode='form', res_id=landed_costs.id, views=[(False, 'form')])
    