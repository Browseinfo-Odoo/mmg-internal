# -*- coding: utf-8 -*-

from odoo import fields, models, api


class AccountAnalyticDistributionModel(models.Model):
    _inherit = 'account.analytic.distribution.model'

    user_id = fields.Many2one(
        'res.users',
        string='Salesperson',
        ondelete='cascade',
    )

    @api.model
    def _get_default_search_domain_vals(self):
        vals = super()._get_default_search_domain_vals()
        vals['user_id'] = False
        return vals
