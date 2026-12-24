# -*- coding: utf-8 -*-

from odoo import models, fields


class ProductTemplate(models.Model):
    _inherit = 'product.template'
    
    l10n_in_hsn_code = fields.Char(tracking=True)
    property_account_income_id = fields.Many2one(tracking=True)
    property_account_expense_id = fields.Many2one(tracking=True)
    

class ProductProduct(models.Model):
    _inherit = 'product.product'
    
    volume = fields.Float(inverse='_inverse_volume')
    
    def _inverse_volume(self):
        for product in self:
            self.env.cr.execute('''
                UPDATE account_move_line aml
                SET total_volume = %s * quantity * (CASE WHEN am.move_type IN ('out_refund', 'in_refund') THEN -1 ELSE 1 END)
                FROM account_move am
                WHERE aml.move_id = am.id
                AND aml.product_id = %s;
            ''', (product.volume, product.id))
    