# -*- coding: utf-8 -*-

from odoo import models, fields, api, _


class AccountAccount(models.Model):
    _inherit = 'account.account'
    
    super_admin_user = fields.Boolean(compute='_compute_super_admin_user')
    
    def _compute_super_admin_user(self):
        super_admin_user = self.env.user.has_group('ai_mtme_product.super_admin_group')
        for acc in self:
            acc.super_admin_user = super_admin_user
    