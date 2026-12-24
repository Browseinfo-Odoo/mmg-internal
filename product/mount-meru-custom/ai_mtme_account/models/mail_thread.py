# -*- coding: utf-8 -*-

from odoo import models, SUPERUSER_ID


class MailThread(models.AbstractModel):
    _inherit = 'mail.thread'
    
    def _message_log_batch(self, *args, **kwargs):
        if self._context.get('avoid_message_log_batch'):
            return None
        return super()._message_log_batch(*args, **kwargs)
    