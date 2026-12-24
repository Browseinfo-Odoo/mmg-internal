# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

from markupsafe import Markup


class AccountAsset(models.Model):
    _inherit = 'account.asset'
    _rec_names_search = ['name', 'code']
    
    display_name = fields.Char("Title", compute="_compute_display_name", store=True)
    
    code = fields.Char('Asset Code', copy=False, tracking=True)
    
    equipment_id = fields.Many2one('maintenance.equipment', 'Equipment', copy=False, readonly=True)
    employee_id = fields.Many2one(related='equipment_id.employee_id', readonly=False)
    location = fields.Char(related='equipment_id.location', readonly=False)
    
    _sql_constraints = [
        ('unique_code_company_id', 'UNIQUE(code, company_id)', 'Asset code needs to be unique per entity!'),
    ]
    
    @api.depends('code', 'name')
    def _compute_display_name(self):
        for asset in self:
            if asset.code:
                asset.display_name = f'[{asset.code}] {asset.name}'
            else:
                asset.display_name = asset.name
    
    def btn_create_equipment(self):
        equipment = self._create_equipment()
        
        return {
            'name': _(f"Asset '{self.name}' Equipment"),
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'maintenance.equipment',
            'res_id': equipment.id,
            'target': 'current',
        }
    
    def _create_equipment(self):
        self.ensure_one()
        
        if self.equipment_id:
            raise ValidationError(_('The asset already has a linked equipment!'))
        
        vendor = self.original_move_line_ids.mapped('partner_id')
        
        equipment = self.env['maintenance.equipment'].with_context(mail_create_nolog=True).create({
            'name': self.name,
            'cost': self.original_value,
            'assign_date': self.acquisition_date or fields.Date.context_today(self),
            'partner_id': len(vendor) == 1 and vendor.id or False,
        })
        
        equipment.message_post(body=Markup(f'Equiment created by the fixed asset: {self._get_html_link()}'))
        self.equipment_id = equipment
        
        return equipment
    