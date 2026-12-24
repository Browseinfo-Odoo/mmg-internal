# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError


class Warehouse(models.Model):
    _inherit = "stock.warehouse"
    
    inv_approver_user_ids = fields.Many2many('res.users', 'stock_warehouse_inv_approver_users_rel', 'warehouse_id', 'user_id', 'Inventory Approvers')
    inv_apply_user_ids = fields.Many2many('res.users', 'stock_warehouse_inv_apply_users_rel', 'warehouse_id', 'user_id', 'Inventory Appliers')
    analytic_account_id = fields.Many2one('account.analytic.account', 'Analytic Account', domain=[('plan_id.name','in',('Stations','Depots'))], help="Location analytic account to be used on retail sales.")
    third_party_management = fields.Boolean('Third Party Management')
    user_id = fields.Many2one('res.users', 'Warehouse Manager')
    
    @api.constrains('analytic_account_id')
    def _unique_analytic_account_id_check(self):
        for wh in self:
            if wh.analytic_account_id:
                other_wh_with_same_aa = self.search([('id','!=',wh.id),('analytic_account_id','=',wh.analytic_account_id.id)], limit=1)
                if other_wh_with_same_aa:
                    raise UserError(_("The warehouse '%s' already has the analytic account '%s' set! Each analytic account can only be set on one warehouse/location!") % (other_wh_with_same_aa.display_name, wh.analytic_account_id.name))
    
    @api.model_create_multi
    def create(self, vals_list):
        plan = self.env['account.analytic.plan'].sudo().search([('name','=','Stations')], limit=1)
        if plan:
            for vals in vals_list:
                if not vals.get('analytic_account_id'):
                    vals['analytic_account_id'] = self.env['account.analytic.account'].sudo().create({'name': vals.get('name','-'), 'plan_id': plan.id}).id
        return super().create(vals_list)
    
    def write(self, vals):
        ret = super().write(vals)
        
        if vals.get('name'):
            for wh in self.sudo():
                if wh.analytic_account_id:
                    wh.analytic_account_id.name = wh.name
        
        return ret
    