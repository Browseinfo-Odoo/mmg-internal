# -*- coding: utf-8 -*-

from odoo import models, _
from odoo.tools import format_datetime

import time


class HealthCheckWizard(models.TransientModel):
    _inherit = 'health.check.wizard'

    def get_health_check_data(self):
        ret = super().get_health_check_data()

        ret += [
            self._get_late_rfqs(),
            self._get_late_receipt_purchases(),
            self._get_purchases_waiting_bills(),
            self._get_goods_received_not_billed(),
        ]

        return ret

    def _get_goods_received_not_billed(self):
        ret = {
            "title": _("Goods Received Not Billed."),
            "description": _("Untaxed value of purchase order lines already received but not yet billed. This accrual gap understates payables until the bills are posted."),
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
                    SUM((pol.qty_received - pol.qty_invoiced) * pol.price_unit) AS gap_value
                FROM purchase_order_line pol
                INNER JOIN purchase_order po ON po.id = pol.order_id
                INNER JOIN res_company comp ON po.company_id = comp.id
                INNER JOIN res_currency cur ON cur.id = po.currency_id
                WHERE
                    po.state = 'purchase'
                    AND pol.qty_received > pol.qty_invoiced
                GROUP BY comp.id, comp.name, cur.name
                HAVING SUM((pol.qty_received - pol.qty_invoiced) * pol.price_unit) <> 0
                ORDER BY comp.name ASC;
            """)

            for comp_name, currency_name, gap_value in self.env.cr.fetchall():
                ret["lines"].append({
                    'message': _("Goods received not billed: %s %s%s") % (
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

    def _get_late_rfqs(self):
        ret = {
            "title": _("RFQs that are late."),
            "description": _("Requests for quotation past their order deadline that still need to be confirmed or cancelled."),
            "section": "purchase",
            "type": "warning",
            "lines": [],
            "exception": None,
            "time_taken": 0.0,
        }

        log_start_time = time.time()

        try:
            self.env.cr.execute("""
                SELECT
                    po.id,
                    po.name,
                    po.date_order,
                    comp.name
                FROM purchase_order po
                INNER JOIN res_company comp ON po.company_id = comp.id
                WHERE
                    po.state IN ('draft', 'sent', 'to approve')
                    AND po.date_order < NOW()
                ORDER BY comp.id ASC, po.date_order ASC;
            """)

            data_lines = self.env.cr.fetchall()
            if data_lines:
                is_multicompany = self.__is_multicompany()

                for po_id, po_ref, po_date_order, comp_name in data_lines:
                    ret["lines"].append({
                        'message': _("RFQ %s - Order deadline: %s%s") % (
                            po_ref,
                            po_date_order and format_datetime(self.env, po_date_order, tz=self.env.user.tz, dt_format='medium') or '',
                            is_multicompany and (_(' - Company: %s') % comp_name) or '',
                        ),
                        'record': ('purchase.order', po_id),
                    })

        except Exception as exp:
            ret['exception'] = exp

        finally:
            ret['time_taken'] = time.time() - log_start_time

        return ret

    def _get_late_receipt_purchases(self):
        ret = {
            "title": _("Purchase orders with a late receipt."),
            "description": _("Confirmed purchase orders whose expected arrival has passed but still have quantities to receive."),
            "section": "purchase",
            "type": "warning",
            "lines": [],
            "exception": None,
            "time_taken": 0.0,
        }

        log_start_time = time.time()

        try:
            self.env.cr.execute("""
                SELECT
                    po.id,
                    po.name,
                    po.date_planned,
                    comp.name
                FROM purchase_order po
                INNER JOIN res_company comp ON po.company_id = comp.id
                WHERE
                    po.state = 'purchase'
                    AND po.date_planned <= NOW()
                    AND EXISTS (
                        SELECT 1
                        FROM purchase_order_line pol
                        WHERE pol.order_id = po.id
                          AND pol.qty_received < pol.product_qty
                    )
                ORDER BY comp.id ASC, po.date_planned ASC;
            """)

            data_lines = self.env.cr.fetchall()
            if data_lines:
                is_multicompany = self.__is_multicompany()

                for po_id, po_ref, po_date_planned, comp_name in data_lines:
                    ret["lines"].append({
                        'message': _("Purchase %s - Expected arrival: %s%s") % (
                            po_ref,
                            po_date_planned and format_datetime(self.env, po_date_planned, tz=self.env.user.tz, dt_format='medium') or '',
                            is_multicompany and (_(' - Company: %s') % comp_name) or '',
                        ),
                        'record': ('purchase.order', po_id),
                    })

        except Exception as exp:
            ret['exception'] = exp

        finally:
            ret['time_taken'] = time.time() - log_start_time

        return ret

    def _get_purchases_waiting_bills(self):
        ret = {
            "title": _("Purchase orders waiting for bills."),
            "description": _("Confirmed purchase orders with a billing status of Waiting Bills. Create the bill, or close/cancel the order if the goods were never received."),
            "section": "purchase",
            "type": "warning",
            "lines": [],
            "exception": None,
            "time_taken": 0.0,
        }

        log_start_time = time.time()

        try:
            self.env.cr.execute("""
                SELECT
                    po.id,
                    po.name,
                    po.date_approve,
                    comp.name
                FROM purchase_order po
                INNER JOIN res_company comp ON po.company_id = comp.id
                WHERE
                    po.state = 'purchase'
                    AND po.invoice_status = 'to invoice'
                ORDER BY comp.id ASC, po.date_approve ASC;
            """)

            data_lines = self.env.cr.fetchall()
            if data_lines:
                is_multicompany = self.__is_multicompany()

                for po_id, po_ref, po_date_approve, comp_name in data_lines:
                    ret["lines"].append({
                        'message': _("Purchase %s - Confirmation date: %s%s") % (
                            po_ref,
                            po_date_approve and format_datetime(self.env, po_date_approve, tz=self.env.user.tz, dt_format='medium') or '',
                            is_multicompany and (_(' - Company: %s') % comp_name) or '',
                        ),
                        'record': ('purchase.order', po_id),
                    })

        except Exception as exp:
            ret['exception'] = exp

        finally:
            ret['time_taken'] = time.time() - log_start_time

        return ret
