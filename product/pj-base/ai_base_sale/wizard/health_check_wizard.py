# -*- coding: utf-8 -*-

from odoo import models, _
from odoo.tools import format_datetime

import time


class HealthCheckWizard(models.TransientModel):
    _inherit = 'health.check.wizard'

    def get_health_check_data(self):
        ret = super().get_health_check_data()

        ret += [
            self._get_stale_quotations(),
            self._get_sales_orders_to_invoice(),
            self._get_goods_delivered_not_invoiced(),
        ]

        return ret

    def _get_goods_delivered_not_invoiced(self):
        ret = {
            "title": _("Goods Delivered Not Invoiced."),
            "description": _("Untaxed value of sales order lines already delivered but not yet invoiced. This accrual gap understates revenue until the invoices are posted."),
            "section": "accounting",
            "type": "info",
            "lines": [],
            "exception": None,
            "time_taken": 0.0,
        }

        log_start_time = time.time()

        try:
            is_multicompany = self.__is_multicompany()

            self.env.cr.execute("""
                SELECT
                    comp.name,
                    cur.name,
                    SUM((sol.qty_delivered - sol.qty_invoiced) * sol.price_unit) AS gap_value
                FROM sale_order_line sol
                INNER JOIN sale_order so ON so.id = sol.order_id
                INNER JOIN res_company comp ON so.company_id = comp.id
                INNER JOIN res_currency cur ON cur.id = so.currency_id
                WHERE
                    so.state = 'sale'
                    AND sol.qty_delivered > sol.qty_invoiced
                GROUP BY comp.id, comp.name, cur.name
                HAVING SUM((sol.qty_delivered - sol.qty_invoiced) * sol.price_unit) <> 0
                ORDER BY comp.name ASC;
            """)

            for comp_name, currency_name, gap_value in self.env.cr.fetchall():
                ret["lines"].append({
                    'message': _("Goods delivered not invoiced: %s %s%s") % (
                        round(gap_value or 0.0, 2),
                        currency_name or '',
                        is_multicompany and (_(' - Company: %s') % comp_name) or '',
                    ),
                })

        except Exception as exp:
            ret['exception'] = exp

        finally:
            ret['time_taken'] = time.time() - log_start_time

        return ret

    def _get_stale_quotations(self):
        ret = {
            "title": _("Quotations older than 60 days."),
            "description": _("Quotations still in Quotation or Quotation Sent older than 60 days. They should be confirmed or cancelled as they skew pipeline reports."),
            "section": "sales",
            "type": "warning",
            "lines": [],
            "exception": None,
            "time_taken": 0.0,
        }

        log_start_time = time.time()

        try:
            self.env.cr.execute("""
                SELECT
                    so.id,
                    so.name,
                    so.date_order,
                    comp.name
                FROM sale_order so
                INNER JOIN res_company comp ON so.company_id = comp.id
                WHERE
                    so.state IN ('draft', 'sent')
                    AND so.date_order <= NOW() - INTERVAL '60 days'
                ORDER BY comp.id ASC, so.date_order ASC;
            """)

            data_lines = self.env.cr.fetchall()
            if data_lines:
                is_multicompany = self.__is_multicompany()

                for so_id, so_ref, so_date_order, comp_name in data_lines:
                    ret["lines"].append({
                        'message': _("Quotation %s - Date: %s%s") % (
                            so_ref,
                            so_date_order and format_datetime(self.env, so_date_order, tz=self.env.user.tz, dt_format='medium') or '',
                            is_multicompany and (_(' - Company: %s') % comp_name) or '',
                        ),
                        'record': ('sale.order', so_id),
                    })

        except Exception as exp:
            ret['exception'] = exp

        finally:
            ret['time_taken'] = time.time() - log_start_time

        return ret

    def _get_sales_orders_to_invoice(self):
        ret = {
            "title": _("Sales orders to invoice."),
            "description": _("Confirmed sales orders with an invoicing status of To Invoice. This is unrecognised revenue that should be invoiced."),
            "section": "sales",
            "type": "warning",
            "lines": [],
            "exception": None,
            "time_taken": 0.0,
        }

        log_start_time = time.time()

        try:
            self.env.cr.execute("""
                SELECT
                    so.id,
                    so.name,
                    so.date_order,
                    comp.name
                FROM sale_order so
                INNER JOIN res_company comp ON so.company_id = comp.id
                WHERE
                    so.state = 'sale'
                    AND so.invoice_status = 'to invoice'
                ORDER BY comp.id ASC, so.date_order ASC;
            """)

            data_lines = self.env.cr.fetchall()
            if data_lines:
                is_multicompany = self.__is_multicompany()

                for so_id, so_ref, so_date_order, comp_name in data_lines:
                    ret["lines"].append({
                        'message': _("Sale %s - Date: %s%s") % (
                            so_ref,
                            so_date_order and format_datetime(self.env, so_date_order, tz=self.env.user.tz, dt_format='medium') or '',
                            is_multicompany and (_(' - Company: %s') % comp_name) or '',
                        ),
                        'record': ('sale.order', so_id),
                    })

        except Exception as exp:
            ret['exception'] = exp

        finally:
            ret['time_taken'] = time.time() - log_start_time

        return ret
