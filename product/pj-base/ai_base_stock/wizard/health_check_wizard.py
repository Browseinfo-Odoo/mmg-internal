# -*- coding: utf-8 -*-

from odoo import models, _
from odoo.tools import format_datetime

import time


class HealthCheckWizard(models.TransientModel):
    _inherit = 'health.check.wizard'

    def get_health_check_data(self):
        ret = super().get_health_check_data()

        ret += [
            self._get_negative_stock_quants(),
            self._get_pending_receipts(),
            self._get_pending_deliveries(),
            self._get_pending_internal_transfers(),
        ]

        return ret

    def _get_negative_stock_quants(self):
        ret = {
            "title": _("Negative stock levels."),
            "description": _("Internal stock locations with a negative on-hand quantity."),
            "section": "inventory",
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
                    sq.id,
                    COALESCE(pt.name->>%s, pt.name->>'en_US') AS product_name,
                    pp.default_code,
                    sq.quantity,
                    COALESCE(sl.complete_name, sl.name) AS location_name,
                    comp.name
                FROM stock_quant sq
                INNER JOIN product_product pp ON pp.id = sq.product_id
                INNER JOIN product_template pt ON pt.id = pp.product_tmpl_id AND COALESCE(pt.is_storable, FALSE) = TRUE
                INNER JOIN stock_location sl ON sl.id = sq.location_id
                INNER JOIN res_company comp ON sq.company_id = comp.id
                WHERE
                    sq.quantity < 0
                    AND sl.usage IN ('internal', 'transit')
                ORDER BY comp.id ASC, sq.quantity ASC;
            """, (user_lang,))

            data_lines = self.env.cr.fetchall()
            if data_lines:
                is_multicompany = self.__is_multicompany()

                for sq_id, product_name, default_code, quantity, location_name, comp_name in data_lines:
                    product_label = default_code and ('[%s] %s' % (default_code, product_name or '')) or (product_name or '')
                    ret["lines"].append({
                        'message': _("Product %s - Quantity: %s - Location: %s%s") % (product_label, quantity, location_name or '', is_multicompany and (_(' - Company: %s') % comp_name) or ''),
                        'record': ('stock.quant', sq_id),
                    })

        except Exception as exp:
            ret['exception'] = exp

        finally:
            ret['time_taken'] = time.time() - log_start_time

        return ret

    def _get_pending_pickings(self, ret, picking_code, states):
        log_start_time = time.time()

        try:
            user_lang = self.env.user.lang or 'en_US'
            self.env.cr.execute("""
                SELECT
                    sp.id,
                    sp.name,
                    sp.scheduled_date,
                    sp.state,
                    COALESCE(spt.name->>%s, spt.name->>'en_US') AS picking_type_name,
                    comp.name
                FROM stock_picking sp
                INNER JOIN stock_picking_type spt ON spt.id = sp.picking_type_id
                INNER JOIN res_company comp ON sp.company_id = comp.id
                WHERE
                    spt.code = %s
                    AND sp.state = ANY(%s)
                ORDER BY comp.id ASC, sp.scheduled_date ASC;
            """, (user_lang, picking_code, list(states)))

            data_lines = self.env.cr.fetchall()
            if data_lines:
                is_multicompany = self.__is_multicompany()
                state_labels = dict(self.env['stock.picking']._fields['state']._description_selection(self.env))

                for sp_id, sp_name, scheduled_date, state, picking_type_name, comp_name in data_lines:
                    ret["lines"].append({
                        'message': _("Transfer %s - Status: %s - Scheduled: %s - Operation type: %s%s") % (
                            sp_name or '',
                            state_labels.get(state, state),
                            scheduled_date and format_datetime(self.env, scheduled_date, tz=self.env.user.tz, dt_format='medium') or '',
                            picking_type_name or '',
                            is_multicompany and (_(' - Company: %s') % comp_name) or '',
                        ),
                        'record': ('stock.picking', sp_id),
                    })

        except Exception as exp:
            ret['exception'] = exp

        finally:
            ret['time_taken'] = time.time() - log_start_time

        return ret

    def _get_pending_receipts(self):
        ret = {
            "title": _("Receipts to process."),
            "description": _("Incoming transfers still in Draft or Ready that need to be processed or cancelled."),
            "section": "inventory",
            "type": "warning",
            "lines": [],
            "exception": None,
            "time_taken": 0.0,
        }
        return self._get_pending_pickings(ret, 'incoming', ('draft', 'assigned'))

    def _get_pending_deliveries(self):
        ret = {
            "title": _("Deliveries to process."),
            "description": _("Outgoing transfers still in Draft or Ready that reserve stock and need to be processed or cancelled."),
            "section": "inventory",
            "type": "warning",
            "lines": [],
            "exception": None,
            "time_taken": 0.0,
        }
        return self._get_pending_pickings(ret, 'outgoing', ('draft', 'assigned'))

    def _get_pending_internal_transfers(self):
        ret = {
            "title": _("Internal transfers to process."),
            "description": _("Internal transfers in Draft, Ready, Waiting or Waiting for Another Operation. Waiting transfers require the upstream transfer to be completed first."),
            "section": "inventory",
            "type": "warning",
            "lines": [],
            "exception": None,
            "time_taken": 0.0,
        }
        return self._get_pending_pickings(ret, 'internal', ('draft', 'assigned', 'confirmed', 'waiting'))
