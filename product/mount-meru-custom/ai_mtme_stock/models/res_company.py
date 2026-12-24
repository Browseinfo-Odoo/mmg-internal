# -*- coding: utf-8 -*-

from odoo import models, fields


class Company(models.Model):
    _inherit = 'res.company'
    
    fuel_journal_id = fields.Many2one('account.journal', 'Fuel Variances Journal')
    fuel_abnormal_credit_account_id = fields.Many2one('account.account', 'Gain/Loss Abnormal Credit Account')
    fuel_abnormal_debit_account_id = fields.Many2one('account.account', 'Gain/Loss Abnormal Debit Account')
    fuel_normal_credit_account_id = fields.Many2one('account.account', 'Gain/Loss Normal Credit Account')
    fuel_normal_debit_account_id = fields.Many2one('account.account', 'Gain/Loss Normal Debit Account')
    fuel_temp_var_credit_account_id = fields.Many2one('account.account', 'Temperature Variance Credit Account')
    fuel_temp_var_debit_account_id = fields.Many2one('account.account', 'Temperature Variance Debit Account')
    fuel_claim_var_credit_account_id = fields.Many2one('account.account', 'Claimable Variance Credit Account')
    fuel_claim_var_debit_account_id = fields.Many2one('account.account', 'Claimable Variance Debit Account')
    fuel_analytic_acccount_ids = fields.Many2many('account.analytic.account', 'res_company_fuel_analytic_accounts_rel', 'company_id', 'account_id', 'Fuel Analytic Accounts')
    
    # fields bellow inherited by ai_retrospective_cogs module
    day_val_product_ids = fields.Many2many('product.product', domain="[('type','=','consu'),('company_ids','in',(id, False))]")
    last_prd_val_date = fields.Date()
    