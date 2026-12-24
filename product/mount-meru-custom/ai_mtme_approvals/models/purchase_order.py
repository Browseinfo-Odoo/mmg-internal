# -*- coding: utf-8 -*-

from odoo import models, fields, api


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'
    
    department_id = fields.Many2one('hr.department', 'Department', compute='_compute_department_id', store=True)
    
    @api.depends('user_id')
    def _compute_department_id(self):
        for so in self:
            so.department_id = so.user_id.employee_id.department_id
    