# -*- coding: utf-8 -*-

from odoo import models, fields, api


class HrExpense(models.Model):
    _inherit = "hr.expense"
    
    department_id = fields.Many2one(related='employee_id.department_id', string='Department', store=True, readonly=True)
    