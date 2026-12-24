# -*- coding: utf-8 -*-

from odoo import models, tools
from .templates import parse_know_statement_template
from odoo.addons.account_bank_statement_import_csv.models.account_journal import AccountJournal as BaseAccountJournal


class AccountJournal(models.Model):
    _inherit = 'account.journal'

    def _get_bank_statements_available_import_formats(self):
        rslt = super(AccountJournal, self)._get_bank_statements_available_import_formats()
        rslt += ['XLSX', 'XLS', 'CSV']
        return rslt
    
    def _import_bank_statement(self, attachments):
        if tools.config.get('limit_time_real_cron') is None:
            tools.config['limit_time_real_cron'] = -1
        return super()._import_bank_statement(attachments)
    
    def _parse_bank_statement_file(self, attachment):
        computed_statement = parse_know_statement_template(self, attachment)
        if computed_statement:
            return computed_statement
        else:
            return super()._parse_bank_statement_file(attachment)


base_import_bank_statement_method = BaseAccountJournal._import_bank_statement

def _replace_import_bank_statement(self, attachments):
    try:
        return super(BaseAccountJournal, self)._import_bank_statement(attachments)
    except:
        return base_import_bank_statement_method(self, attachments)

BaseAccountJournal._import_bank_statement = _replace_import_bank_statement
