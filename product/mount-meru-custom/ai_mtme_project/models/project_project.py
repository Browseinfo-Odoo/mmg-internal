# -*- coding: utf-8 -*-

import json

from odoo import models, fields, api, _


class ProjectProject(models.Model):
    _inherit = "project.project"
    
    stock_transfers_count = fields.Integer(compute='_compute_stock_transfers_count', export_string_translation=False)
    
    def _compute_stock_transfers_count(self):
        for record in self:
            record.stock_transfers_count = self.env['stock.move.line'].search_count([('picking_id.project_id', '=', record.id)])
    
    @api.model_create_multi
    def create(self, vals_list):
        projects = super().create(vals_list)
        
        for project in projects:
            if not project.account_id:
                project._create_analytic_account()
        
        return projects
    
    def action_view_stock_transfers(self):
        self.ensure_one()
        
        action = self.env["ir.actions.actions"]._for_xml_id("stock.stock_move_line_action")
        action['domain'] = [('picking_id.project_id', '=', self.id)]
        action['display_name'] = _(f"{self.name}'s Inventory")
        action['context'] = {'default_project_id': self.id, 'default_origin': self.name}
        
        return action
    
    def _get_stat_buttons(self):
        buttons = super(ProjectProject, self)._get_stat_buttons()
        buttons.append({
            'icon': 'file-text-o',
            'text': self.env._('Inventory'),
            'number': self.stock_transfers_count,
            'action_type': 'object',
            'action': 'action_view_stock_transfers',
            'additional_context': json.dumps({
                'active_id': self.id,
            }),
            'show': True,
            'sequence': 25,
        })
        return buttons
    