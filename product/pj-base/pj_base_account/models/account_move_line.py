# -*- coding: utf-8 -*-

from odoo import models, api


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    @api.depends('move_id.invoice_user_id')
    def _compute_analytic_distribution(self):
        return super()._compute_analytic_distribution()

    def _get_analytic_distribution_arguments(self, root_plans):
        arguments = super()._get_analytic_distribution_arguments(root_plans)
        arguments['user_id'] = self.move_id.invoice_user_id.id
        return arguments
