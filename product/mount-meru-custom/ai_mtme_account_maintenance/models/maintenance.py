# -*- coding: utf-8 -*-

from odoo import models, fields


class MaintenanceRequest(models.Model):
    _inherit = 'maintenance.request'
    
    expense_move_ids = fields.Many2many('account.move', compute='_compute_expense_move_ids', compute_sudo=True, string='Expense Entries')
    expense_moves_count = fields.Integer(compute='_compute_expense_move_ids', compute_sudo=True, string='# Expense Entries')
    
    def _compute_expense_move_ids(self):
        purc_req_env = self.env['purchase.requisition']
        acc_mvs_env = self.env['account.move']
        stk_pick_env = self.env['stock.picking']
        
        for maint_req in self:
            maint_req.expense_move_ids = purc_req_env.search([('custom_equipment_request_id','=',maint_req.id)]).purchase_ids.invoice_ids
            maint_req.expense_move_ids |= maint_req.production_id.move_raw_ids.account_move_ids
            maint_req.expense_move_ids |= stk_pick_env.search([('custom_equipment_request_id','=',maint_req.id)]).move_ids.account_move_ids
            maint_req.expense_moves_count = len(maint_req.expense_move_ids)
    
    def btn_view_cost_overview(self):
        self.ensure_one()
        action = self.env["ir.actions.actions"]._for_xml_id("ai_mtme_account_maintenance.maintenance_action_move_journal_line")
        action['domain'] = [('id','in',self.expense_move_ids.ids)]
        return action
    

class EquipmentPartsLine(models.Model):
    _inherit = 'equipment.parts.line'
    
    qty = fields.Float(default=1.0)
    