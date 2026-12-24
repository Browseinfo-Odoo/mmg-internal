# -*- coding: utf-8 -*-

from odoo import models, _
from odoo.tools import format_datetime

import time


class HealthCheckWizard(models.TransientModel):
    _inherit = 'health.check.wizard'

    def get_health_check_data(self):
        ret = super().get_health_check_data()

        ret += [
            self._get_open_manufacturing_orders(),
        ]

        return ret

    def _get_open_manufacturing_orders(self):
        ret = {
            "title": _("Manufacturing orders in Draft or Confirmed."),
            "description": _("Manufacturing orders still in Draft or Confirmed that are neither done nor cancelled."),
            "section": "manufacturing",
            "type": "warning",
            "lines": [],
            "exception": None,
            "time_taken": 0.0,
        }

        log_start_time = time.time()

        try:
            self.env.cr.execute("""
                SELECT
                    mo.id,
                    mo.name,
                    mo.state,
                    mo.date_start,
                    comp.name
                FROM mrp_production mo
                INNER JOIN res_company comp ON mo.company_id = comp.id
                WHERE
                    mo.state IN ('draft', 'confirmed')
                ORDER BY comp.id ASC, mo.date_start ASC;
            """)

            data_lines = self.env.cr.fetchall()
            if data_lines:
                is_multicompany = self.__is_multicompany()
                state_labels = dict(self.env['mrp.production']._fields['state']._description_selection(self.env))

                for mo_id, mo_name, state, date_start, comp_name in data_lines:
                    ret["lines"].append({
                        'message': _("Manufacturing order %s - Status: %s - Scheduled: %s%s") % (
                            mo_name or '',
                            state_labels.get(state, state),
                            date_start and format_datetime(self.env, date_start, tz=self.env.user.tz, dt_format='medium') or '',
                            is_multicompany and (_(' - Company: %s') % comp_name) or '',
                        ),
                        'record': ('mrp.production', mo_id),
                    })

        except Exception as exp:
            ret['exception'] = exp

        finally:
            ret['time_taken'] = time.time() - log_start_time

        return ret
