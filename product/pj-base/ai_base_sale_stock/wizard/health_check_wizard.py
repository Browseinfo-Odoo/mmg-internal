# -*- coding: utf-8 -*-

from odoo import models, _
from odoo.tools import format_datetime

import time


class HealthCheckWizard(models.TransientModel):
    _inherit = 'health.check.wizard'

    def get_health_check_data(self):
        ret = super().get_health_check_data()

        ret += [
            self._get_sales_orders_invoiced_but_not_delivered(),
        ]

        return ret

    def _get_sales_orders_invoiced_but_not_delivered(self):
        ret = {
            "title": _("Sale orders invoiced but not delivered."),
            "description": _("Sale orders that have been invoiced but without any delivery done."),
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
                WHERE so.state IN ('sale', 'done')
                    AND EXISTS (
                        SELECT 1
                        FROM sale_order_line sol
                        INNER JOIN sale_order_line_invoice_rel rel ON rel.order_line_id = sol.id
                        INNER JOIN account_move_line aml ON aml.id = rel.invoice_line_id
                        INNER JOIN account_move am ON am.id  = aml.move_id
                        WHERE sol.order_id = so.id
                          AND am.move_type = 'out_invoice'
                          AND am.state = 'posted'
                    )
                    AND EXISTS (
                        SELECT 1
                        FROM stock_picking sp
                        INNER JOIN stock_picking_type spt ON spt.id = sp.picking_type_id
                        WHERE sp.sale_id = so.id
                          AND spt.code = 'outgoing'
                          AND sp.state != 'cancel'
                    )
                    AND NOT EXISTS (
                        SELECT 1
                        FROM stock_picking sp
                        INNER JOIN stock_picking_type spt ON spt.id = sp.picking_type_id
                        WHERE sp.sale_id = so.id
                          AND spt.code = 'outgoing'
                          AND sp.state = 'done'
                    )
                ORDER BY comp.id ASC, so.date_order ASC;
            """)

            data_lines = self.env.cr.fetchall()
            if data_lines:
                is_multicompany = self.__is_multicompany()

                for so_id, so_ref, so_datetime, so_comp in data_lines:
                    ret["lines"].append({
                        'message': _("Sale %s - Sale date/time: %s%s") % (so_ref, format_datetime(self.env, so_datetime, tz=self.env.user.tz, dt_format='medium'), is_multicompany and (_(' - Company: %s') % so_comp) or ''),
                        'record': ('sale.order', so_id),
                    })

        except Exception as exp:
            ret['exception'] = exp

        finally:
            ret['time_taken'] = time.time() - log_start_time

        return ret
