# -*- coding: utf-8 -*-

from odoo import models, fields, api


class PurchaseRequest(models.Model):
    _inherit = "purchase.request"
    
    department_id = fields.Many2one('hr.department', 'Department', compute='_compute_department_id', store=True)
    
    @api.depends('requested_by')
    def _compute_department_id(self):
        for pr in self:
            pr.department_id = pr.requested_by.employee_id.department_id
    