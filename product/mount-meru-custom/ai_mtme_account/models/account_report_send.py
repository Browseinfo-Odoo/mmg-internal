# -*- coding: utf-8 -*-

from odoo import models


class AccountReportSend(models.TransientModel):
    _inherit = 'account.report.send'
    
    def _process_send_and_print(self, *args, **kwargs):
        return super(AccountReportSend, self.sudo())._process_send_and_print(*args, **kwargs)
    