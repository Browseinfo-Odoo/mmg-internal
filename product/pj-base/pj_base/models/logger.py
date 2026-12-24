# -*- coding: utf-8 -*-

from odoo import fields, models, api, SUPERUSER_ID
from odoo.modules.registry import Registry

import traceback
import sys
import logging

_logger = logging.getLogger(__name__)


class Logger(models.Model):
    _name = 'logger'
    _description = 'Logger'
    _order = 'id DESC'
    
    message = fields.Text('Log Message', readonly=True)
    category = fields.Char('Category', required=True, readonly=True, index=True)
    create_date = fields.Datetime('Recorded At', readonly=True)
    active = fields.Boolean('Active', default=True)
    
    def archive_category(self):
        archived_categories = []
        for log in self:
            if log.category not in archived_categories:
                self.search([('category','=',log.category),('id','!=',log.id)]).sudo().unlink()
                log.sudo().write({'active': False})
                archived_categories.append(log.category)
        return self.env['pj.utils'].return_action('pj_base.logger_action')
    
    @api.model
    def log(self, category, message):
        with Registry(self._cr.dbname).cursor() as log_cr:
            log_env = api.Environment(log_cr, SUPERUSER_ID, {})
            log_env['logger'].create({'category': category, 'message': message})
    
    @api.model
    def log_exception(self, category, message=None):
        with Registry(self._cr.dbname).cursor() as log_cr:
            log_env = api.Environment(log_cr, SUPERUSER_ID, {})
            exc_type, exc_value, exc_traceback = sys.exc_info()
            exc_trace = '\n'.join(traceback.format_exception(exc_type, exc_value, exc_traceback))
            error_message = f"{message}\n\n{exc_trace}" if message else exc_trace
            _logger.exception(message or category)
            log_env['logger'].create({'category': category, 'message': error_message})
    