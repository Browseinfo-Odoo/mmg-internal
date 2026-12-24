# -*- coding: utf-8 -*-

from odoo import fields, models, api


class AccountAnalyticDistributionModel(models.Model):
    _inherit = 'account.analytic.distribution.model'

    warehouse_id = fields.Many2one(
        'stock.warehouse',
        string='Warehouse',
        ondelete='cascade',
    )

    @api.model
    def _get_default_search_domain_vals(self):
        vals = super()._get_default_search_domain_vals()
        vals['warehouse_id'] = False
        return vals
