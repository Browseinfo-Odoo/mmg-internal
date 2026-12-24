# -*- coding: utf-8 -*-

from odoo import models, fields, _
from odoo.exceptions import UserError

import logging

_logger = logging.getLogger(__name__)


class DeleteLog(models.Model):
    _name = 'delete.log'
    _description = 'Delete Log'
    _order = 'model_id, res_id DESC'
    _log_access = False
    
    model_id = fields.Many2one('ir.model', 'Model', required=True, index=True, ondelete='cascade')
    res_id = fields.Integer('Record', required=True, index=True)
    user_id = fields.Many2one('res.users', 'User', required=True, index=True)
    date_time = fields.Datetime('Date/Time', required=True, index=True)
    display_name = fields.Char('Record Reference', index=True)
    
    def record_delete(self, records):
        if records and records._name != 'delete.log':
            try:
                logs_env = self.env['delete.log'].sudo()
                model_id = self.env['ir.model']._get_id(records._name)
                user = self.env.user
                
                for record in records:
                    logs_env.create({
                        'model_id': model_id,
                        'res_id': record.id,
                        'user_id': user.id,
                        'date_time': fields.Datetime.now(),
                        'display_name': record.display_name,
                    })
            except:
                _logger.exception(f'ERROR creating delete log for {records}!')
    
    def unlink(self):
        if self and self.env.user.id not in (1, 2):
            raise UserError(_('You are not allowed to delete these records!'))
        return super().unlink()
    