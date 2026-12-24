# -*- coding: utf-8 -*-

from odoo import models, _
from odoo.tools import format_datetime

import time


class HealthCheckWizard(models.TransientModel):
    _inherit = 'health.check.wizard'

    def get_health_check_data(self):
        ret = super().get_health_check_data()

        ret += [
            self._get_unbilled_purchases_with_receipt(),
        ]

        return ret

    def _get_unbilled_purchases_with_receipt(self):
        ret = {
            "title": _("Purchase orders with a receipt but unbilled."),
            "description": _("Purchase orders that have been approved for more than 1 month and have a receipt done but don't have any bill processed."),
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
                    po.state IN ('purchase', 'done')
                    AND po.invoice_status != 'invoiced'
                    AND po.date_approve <= NOW() - INTERVAL '1 month'

                    AND EXISTS (
                        SELECT 1
                        FROM stock_move sm
                        INNER JOIN stock_picking sp ON sp.id = sm.picking_id
                        INNER JOIN stock_picking_type spt ON spt.id = sp.picking_type_id
                        WHERE sm.purchase_line_id IN (SELECT id FROM purchase_order_line WHERE order_id = po.id)
                          AND sp.state = 'done'
                          AND spt.code = 'incoming'
                    )

                    AND NOT EXISTS (
                        SELECT 1
                        FROM account_move_purchase_order_rel rel
                        INNER JOIN account_move am ON am.id = rel.account_move_id
                        WHERE rel.purchase_order_id = po.id
                          AND am.move_type = 'in_invoice'
                          AND am.state != 'cancel'
                    )

                ORDER BY comp.id ASC, po.date_approve ASC;
            """)

            data_lines = self.env.cr.fetchall()
            if data_lines:
                is_multicompany = self.__is_multicompany()

                for po_id, po_ref, po_date_approve, po_comp in data_lines:
                    ret["lines"].append({
                        'message': _("Purchase %s - Confirmation date/time: %s%s") % (po_ref, format_datetime(self.env, po_date_approve, tz=self.env.user.tz, dt_format='medium'), is_multicompany and (_(' - Company: %s') % po_comp) or ''),
                        'record': ('purchase.order', po_id),
                    })

        except Exception as exp:
            ret['exception'] = exp

        finally:
            ret['time_taken'] = time.time() - log_start_time

        return ret
