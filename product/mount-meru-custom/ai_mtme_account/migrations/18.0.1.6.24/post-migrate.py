# -*- coding: utf-8 -*-

from odoo import api, SUPERUSER_ID


def migrate(cr, version):  # 27551
    env = api.Environment(cr, SUPERUSER_ID, {})
    acc_mvs_env = env['account.move'].with_context(avoid_inter_company_create_invoice=True, validate_analytic=False).sudo()
    
    invoices = acc_mvs_env.search([('name','in',['INTS/2026/02082','INTS/2026/02085']), ('state','=','draft')])
    invoices.write({'invoice_date': '2026-10-21'})
    invoices.action_post()
    
    bills = acc_mvs_env.search([('name','in',['INTB/2026/10/0026','INTB/2026/10/0027']), ('state','=','posted')])
    bills.with_context(skip_readonly_check=True).write({'invoice_date': '2026-10-21'})
    