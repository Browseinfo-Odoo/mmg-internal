# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.api import call_kw

from markupsafe import Markup


class AiValidatorMessageWizard(models.TransientModel):
    _name = 'ai.validator.message.wizard'
    _description = 'AI Validator Message Wizard'
    
    message = fields.Html('Message', readonly=True)
    blocker = fields.Boolean('Blocker', readonly=True)
    action_data = fields.Json('Action Data', readonly=True)
    
    @api.model
    def open_message_wizard(self, message, blocker, action_data):
        action_context = dict(self.env.context)
        action_context.update({
            'default_message': message,
            'default_blocker': blocker,
            'default_action_data': action_data,
        })
        return {
            'name': _('AI Validation Warning'),
            'view_mode': 'form',
            'res_model': 'ai.validator.message.wizard',
            'type': 'ir.actions.act_window',
            'target': 'new',
            'context': action_context,
        }
    
    def btn_proceed_warning(self):
        self.ensure_one()
        
        action_context = self.action_data['kwargs'].get('context') or {}
        ai_validation_log_level = action_context.pop('ai_validation_log_level', None)
        ai_validation_record = action_context.pop('ai_validation_record', None)
        
        if ai_validation_log_level in ('short', 'detailed') and ai_validation_record:
            rec_model, rec_id = ai_validation_record
            
            if ai_validation_log_level == 'short':
                message = _('AI validation bypassed')
            else:
                message = "<p style='font-size:14px;'>%s</p>%s" % (_('AI validation bypassed:'), self.message)
            
            self.env[rec_model].browse(rec_id).message_post(body=Markup(message))
        
        ret = call_kw(self.env[self.action_data['model']], self.action_data['method'], self.action_data['args'], self.action_data['kwargs'])
        
        self.env.flush_all()
        
        return ret
    