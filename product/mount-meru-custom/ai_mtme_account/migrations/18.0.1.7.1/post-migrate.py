# -*- coding: utf-8 -*-

from odoo import api, SUPERUSER_ID


def migrate(cr, version):  # 27690
    env = api.Environment(cr, SUPERUSER_ID, {})
    acc_mvs_env = env['account.move'].with_context(avoid_inter_company_create_invoice=True, validate_analytic=False).sudo()
    invoice = acc_mvs_env.search([('id','=',8971353), ('state','=','draft')])
    if invoice: invoice.action_post()
    