# -*- coding: utf-8 -*-

from odoo import models, fields, api


class AccountAnalyticAccount(models.Model):
    _inherit = 'account.analytic.account'
    
    account_role = fields.Selection([('parent', 'Parent (Entity)'), ('child', 'Child (Sub-Account)')], 'Account Role', default='child',
        help='Parent = Entity level account. Child = Sub-account (product level) that can be linked to parent accounts.',
    )
    sub_account_ids = fields.Many2many('account.analytic.account', 'analytic_account_parent_child_rel', 'parent_account_id', 'child_account_id',
        string='Sub-Accounts', domain="[('account_role', '=', 'child'), ('plan_id', '=', plan_id), ('id', '!=', id)]",
        help='Link child/sub-accounts to this parent entity account.',
    )
    parent_account_ids = fields.Many2many('account.analytic.account', 'analytic_account_parent_child_rel', 'child_account_id', 'parent_account_id',
        string='Parent Accounts', domain="[('account_role', '=', 'parent'), ('id', '!=', id)]",
        help='Parent entity accounts this sub-account belongs to.',
    )
    parent_id = fields.Many2one('account.analytic.account', 'Parent Analytic Account', ondelete='set null', index=True)
    child_ids = fields.One2many('account.analytic.account', 'parent_id', 'Child Analytic Accounts',
    )
    hierarchy_level = fields.Integer('Hierarchy Level', compute='_compute_hierarchy_level', store=True)
    
    @api.depends('account_role')
    def _compute_hierarchy_level(self):
        for account in self:
            account.hierarchy_level = 0 if account.account_role == 'parent' else 1
    