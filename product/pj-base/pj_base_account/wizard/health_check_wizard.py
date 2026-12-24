# -*- coding: utf-8 -*-

from odoo import models, fields, _
from odoo.tools import format_date, format_amount

import time


class HealthCheckWizard(models.TransientModel):
    _inherit = 'health.check.wizard'

    def get_health_check_data(self):
        ret = super().get_health_check_data()

        ret += [
            self._get_customer_invoices_to_validate(),
            self._get_customer_invoices_unpaid(),
            self._get_customer_invoices_late(),
            self._get_customer_invoices_to_review(),
            self._get_vendor_bills_to_validate(),
            self._get_vendor_bills_to_pay(),
            self._get_vendor_bills_late(),
            self._get_vendor_bills_to_review(),
            self._get_vendor_bills_sequence_gaps(),
            self._get_receivable_payable_totals(),
            self._get_profit_check(),
            self._get_unreconciled_bank_cash_items(),
        ]

        return ret

    def _collect_invoice_lines(self, ret, extra_where, params=()):
        log_start_time = time.time()

        try:
            is_multicompany = self.__is_multicompany()
            companies = {c.id: c.currency_id for c in self.env['res.company'].search([])}

            self.env.cr.execute("""
                SELECT
                    am.id,
                    am.name,
                    rp.name AS partner_name,
                    am.invoice_date_due,
                    am.amount_total_signed,
                    comp.name,
                    comp.id
                FROM account_move am
                INNER JOIN res_company comp ON am.company_id = comp.id
                LEFT JOIN res_partner rp ON rp.id = am.partner_id
                WHERE %s
                ORDER BY comp.id ASC, am.invoice_date_due ASC NULLS LAST, am.name ASC;
            """ % extra_where, params)

            data_lines = self.env.cr.fetchall()
            for am_id, am_name, partner_name, date_due, amount_total_signed, comp_name, comp_id in data_lines:
                currency = companies.get(comp_id)
                amount_label = currency and format_amount(self.env, amount_total_signed or 0.0, currency) or (amount_total_signed or 0.0)
                ret["lines"].append({
                    'message': _("%s - Partner: %s - Due: %s - Amount: %s%s") % (
                        am_name or '',
                        partner_name or '',
                        date_due and format_date(self.env, date_due, lang_code=self.env.user.lang) or _('n/a'),
                        amount_label,
                        is_multicompany and (_(' - Company: %s') % comp_name) or '',
                    ),
                    'record': ('account.move', am_id),
                })

        except Exception as exp:
            ret['exception'] = exp

        finally:
            ret['time_taken'] = time.time() - log_start_time

        return ret

    def _get_customer_invoices_to_validate(self):
        ret = {
            "title": _("Customer invoices to validate."),
            "description": _("Draft customer invoices that still need to be validated."),
            "section": "accounting",
            "type": "warning",
            "lines": [],
            "exception": None,
            "time_taken": 0.0,
        }
        return self._collect_invoice_lines(ret, "am.move_type = 'out_invoice' AND am.state = 'draft'")

    def _get_customer_invoices_unpaid(self):
        ret = {
            "title": _("Customer invoices unpaid."),
            "description": _("Posted customer invoices that are not paid or only partially paid."),
            "section": "accounting",
            "type": "warning",
            "lines": [],
            "exception": None,
            "time_taken": 0.0,
        }
        return self._collect_invoice_lines(ret, "am.move_type = 'out_invoice' AND am.state = 'posted' AND am.payment_state IN ('not_paid', 'partial')")

    def _get_customer_invoices_late(self):
        ret = {
            "title": _("Customer invoices overdue."),
            "description": _("Posted customer invoices that are unpaid and past their due date."),
            "section": "accounting",
            "type": "warning",
            "lines": [],
            "exception": None,
            "time_taken": 0.0,
        }
        return self._collect_invoice_lines(ret, "am.move_type = 'out_invoice' AND am.state = 'posted' AND am.payment_state IN ('not_paid', 'partial') AND am.invoice_date_due < CURRENT_DATE")

    def _get_customer_invoices_to_review(self):
        ret = {
            "title": _("Customer invoices to review."),
            "description": _("Posted customer invoices flagged as not reviewed yet."),
            "section": "accounting",
            "type": "warning",
            "lines": [],
            "exception": None,
            "time_taken": 0.0,
        }
        return self._collect_invoice_lines(ret, "am.move_type = 'out_invoice' AND am.state = 'posted' AND am.checked = FALSE")

    def _get_vendor_bills_to_validate(self):
        ret = {
            "title": _("Vendor bills to validate."),
            "description": _("Draft vendor bills that still need to be validated."),
            "section": "accounting",
            "type": "warning",
            "lines": [],
            "exception": None,
            "time_taken": 0.0,
        }
        return self._collect_invoice_lines(ret, "am.move_type = 'in_invoice' AND am.state = 'draft'")

    def _get_vendor_bills_to_pay(self):
        ret = {
            "title": _("Vendor bills to pay."),
            "description": _("Posted vendor bills that are not paid or only partially paid."),
            "section": "accounting",
            "type": "warning",
            "lines": [],
            "exception": None,
            "time_taken": 0.0,
        }
        return self._collect_invoice_lines(ret, "am.move_type = 'in_invoice' AND am.state = 'posted' AND am.payment_state IN ('not_paid', 'partial')")

    def _get_vendor_bills_late(self):
        ret = {
            "title": _("Vendor bills overdue."),
            "description": _("Posted vendor bills that are unpaid and past their due date."),
            "section": "accounting",
            "type": "warning",
            "lines": [],
            "exception": None,
            "time_taken": 0.0,
        }
        return self._collect_invoice_lines(ret, "am.move_type = 'in_invoice' AND am.state = 'posted' AND am.payment_state IN ('not_paid', 'partial') AND am.invoice_date_due < CURRENT_DATE")

    def _get_vendor_bills_to_review(self):
        ret = {
            "title": _("Vendor bills to review."),
            "description": _("Posted vendor bills flagged as not reviewed yet."),
            "section": "accounting",
            "type": "warning",
            "lines": [],
            "exception": None,
            "time_taken": 0.0,
        }
        return self._collect_invoice_lines(ret, "am.move_type = 'in_invoice' AND am.state = 'posted' AND am.checked = FALSE")

    def _get_vendor_bills_sequence_gaps(self):
        ret = {
            "title": _("Vendor bills with a sequence gap."),
            "description": _("Posted vendor bills that break the natural numbering sequence of their journal."),
            "section": "accounting",
            "type": "warning",
            "lines": [],
            "exception": None,
            "time_taken": 0.0,
        }
        return self._collect_invoice_lines(ret, "am.move_type = 'in_invoice' AND am.state = 'posted' AND am.made_sequence_gap = TRUE")

    def _get_receivable_payable_totals(self):
        ret = {
            "title": _("Accounts Receivable and Payable balances."),
            "description": _("Outstanding receivable and payable balances. Review for duplicate entries or unmatched payments."),
            "section": "accounting",
            "type": "info",
            "lines": [],
            "exception": None,
            "time_taken": 0.0,
        }

        log_start_time = time.time()

        try:
            is_multicompany = self.__is_multicompany()
            companies = {c.id: c for c in self.env['res.company'].search([])}

            self.env.cr.execute("""
                SELECT
                    aml.company_id,
                    aa.account_type,
                    SUM(aml.amount_residual)
                FROM account_move_line aml
                INNER JOIN account_account aa ON aa.id = aml.account_id
                INNER JOIN account_move am ON am.id = aml.move_id
                WHERE
                    am.state = 'posted'
                    AND aa.account_type IN ('asset_receivable', 'liability_payable')
                GROUP BY aml.company_id, aa.account_type;
            """)

            totals = {}
            for company_id, account_type, balance in self.env.cr.fetchall():
                totals.setdefault(company_id, {})[account_type] = balance or 0.0

            for company_id, by_type in totals.items():
                company = companies.get(company_id)
                currency = company and company.currency_id
                comp_name = company and company.name or ''
                receivable = by_type.get('asset_receivable', 0.0)
                payable = -by_type.get('liability_payable', 0.0)
                ret["lines"].append({
                    'message': _("Accounts Receivable: %s - Accounts Payable: %s%s") % (
                        currency and format_amount(self.env, receivable, currency) or receivable,
                        currency and format_amount(self.env, payable, currency) or payable,
                        is_multicompany and (_(' - Company: %s') % comp_name) or '',
                    ),
                })

        except Exception as exp:
            ret['exception'] = exp

        finally:
            ret['time_taken'] = time.time() - log_start_time

        return ret

    def _get_profit_check(self):
        ret = {
            "title": _("Negative Gross or Net Profit."),
            "description": _("Gross Profit or Net Profit for the current fiscal year to date is negative."),
            "section": "accounting",
            "type": "warning",
            "lines": [],
            "exception": None,
            "time_taken": 0.0,
        }

        log_start_time = time.time()

        try:
            is_multicompany = self.__is_multicompany()
            today = fields.Date.context_today(self)
            gross_types = ('income', 'income_other', 'expense_direct_cost')
            net_types = ('income', 'income_other', 'expense', 'expense_other', 'expense_depreciation', 'expense_direct_cost')

            for company in self.env['res.company'].search([]):
                dates = company.compute_fiscalyear_dates(today)
                date_from = dates['date_from']
                currency = company.currency_id

                self.env.cr.execute("""
                    SELECT aa.account_type, SUM(aml.balance)
                    FROM account_move_line aml
                    INNER JOIN account_account aa ON aa.id = aml.account_id
                    INNER JOIN account_move am ON am.id = aml.move_id
                    WHERE
                        aml.company_id = %s
                        AND am.state = 'posted'
                        AND aml.date >= %s
                        AND aml.date <= %s
                        AND aa.account_type IN ('income', 'income_other', 'expense', 'expense_other', 'expense_depreciation', 'expense_direct_cost')
                    GROUP BY aa.account_type;
                """, (company.id, date_from, today))

                balance_by_type = {account_type: balance or 0.0 for account_type, balance in self.env.cr.fetchall()}
                gross_profit = -sum(balance_by_type.get(t, 0.0) for t in gross_types)
                net_profit = -sum(balance_by_type.get(t, 0.0) for t in net_types)

                if currency.compare_amounts(gross_profit, 0.0) < 0 or currency.compare_amounts(net_profit, 0.0) < 0:
                    ret["lines"].append({
                        'message': _("Gross Profit: %s - Net Profit: %s%s") % (
                            format_amount(self.env, gross_profit, currency),
                            format_amount(self.env, net_profit, currency),
                            is_multicompany and (_(' - Company: %s') % company.name) or '',
                        ),
                    })

        except Exception as exp:
            ret['exception'] = exp

        finally:
            ret['time_taken'] = time.time() - log_start_time

        return ret

    def _get_unreconciled_bank_cash_items(self):
        ret = {
            "title": _("Bank/Cash unreconciled items older than 1 month."),
            "description": _("Bank/Cash journal items that have not been reconciled for more than 1 month."),
            "section": "accounting",
            "type": "warning",
            "lines": [],
            "exception": None,
            "time_taken": 0.0,
        }

        log_start_time = time.time()

        try:
            user_lang = self.env.user.lang or 'en_US'
            self.env.cr.execute("""
                SELECT
                    bsl.id,
                    am.name,
                    am.date,
                    COALESCE(j.name->>%s, j.name->>'en_US') AS journal_name,
                    comp.name
                FROM account_bank_statement_line bsl
                INNER JOIN account_move am ON am.id = bsl.move_id
                INNER JOIN account_journal j ON j.id = bsl.journal_id
                INNER JOIN res_company comp ON bsl.company_id = comp.id
                WHERE
                    j.type IN ('bank', 'cash')
                    AND bsl.is_reconciled = FALSE
                    AND am.state = 'posted'
                    AND am.date <= (NOW() - INTERVAL '1 month')::date
                ORDER BY comp.id ASC, am.date ASC;
            """, (user_lang,))

            data_lines = self.env.cr.fetchall()
            if data_lines:
                is_multicompany = self.__is_multicompany()

                for bsl_id, am_name, bsl_date, journal_name, comp_name in data_lines:
                    ret["lines"].append({
                        'message': _("Statement line %s - Date: %s - Journal: %s%s") % (am_name or '', format_date(self.env, bsl_date, lang_code=self.env.user.lang), journal_name, is_multicompany and (_(' - Company: %s') % comp_name) or ''),
                        'record': ('account.bank.statement.line', bsl_id),
                    })

        except Exception as exp:
            ret['exception'] = exp

        finally:
            ret['time_taken'] = time.time() - log_start_time

        return ret
