# -*- coding: utf-8 -*-

from odoo import models, fields, _
from odoo.exceptions import ValidationError


class ChangeActualDateWizard(models.TransientModel):
    _name = "change.actual.date.wizard"
    _description = "Change Actual Date"
    
    actual_date = fields.Date("Actual Date", required=True)
    
    def btn_change_date(self):
        self.ensure_one()
        
        model = self.env.context.get('active_model')
        if not model:
            raise ValidationError(_('Model not found! Please refresh the page and try again.'))
        
        ids = self.env.context.get('active_ids')
        if not ids:
            raise ValidationError(_('IDS not found! Please refresh the page and try again.'))
        
        records = self.env[model].browse(ids)
        records.write({'actual_date': self.actual_date})
    