# -*- coding: utf-8 -*-

from odoo import models, _
from odoo.tools import format_datetime, format_amount, float_is_zero

import time


class HealthCheckWizard(models.TransientModel):
    _inherit = 'health.check.wizard'

    def get_health_check_data(self):
        ret = super().get_health_check_data()

        ret += [
            self._get_open_pos_sessions(),
            self._get_pos_sessions_cash_difference(),
        ]

        return ret

    def _get_open_pos_sessions(self):
        ret = {
            "title": _("Open Point of Sale sessions."),
            "description": _("Point of Sale sessions that have not been closed and posted yet."),
            "section": "point_of_sale",
            "type": "warning",
            "lines": [],
            "exception": None,
            "time_taken": 0.0,
        }

        log_start_time = time.time()

        try:
            self.env.cr.execute("""
                SELECT
                    ps.id,
                    ps.name,
                    ps.state,
                    ps.start_at,
                    pc.name AS config_name,
                    comp.name
                FROM pos_session ps
                INNER JOIN pos_config pc ON pc.id = ps.config_id
                INNER JOIN res_company comp ON pc.company_id = comp.id
                WHERE
                    ps.state != 'closed'
                ORDER BY comp.id ASC, ps.start_at ASC;
            """)

            data_lines = self.env.cr.fetchall()
            if data_lines:
                is_multicompany = self.__is_multicompany()
                state_labels = dict(self.env['pos.session']._fields['state']._description_selection(self.env))

                for ps_id, ps_name, state, start_at, config_name, comp_name in data_lines:
                    ret["lines"].append({
                        'message': _("Session %s - Point of Sale: %s - Status: %s - Opened: %s%s") % (
                            ps_name or '',
                            config_name or '',
                            state_labels.get(state, state),
                            start_at and format_datetime(self.env, start_at, tz=self.env.user.tz, dt_format='medium') or '',
                            is_multicompany and (_(' - Company: %s') % comp_name) or '',
                        ),
                        'record': ('pos.session', ps_id),
                    })

        except Exception as exp:
            ret['exception'] = exp

        finally:
            ret['time_taken'] = time.time() - log_start_time

        return ret

    def _get_pos_sessions_cash_difference(self):
        ret = {
            "title": _("Closed sessions with a cash difference."),
            "description": _("Closed Point of Sale sessions that ended with a cash gain or loss between the theoretical and the counted balance."),
            "section": "point_of_sale",
            "type": "warning",
            "lines": [],
            "exception": None,
            "time_taken": 0.0,
        }

        log_start_time = time.time()

        try:
            is_multicompany = self.__is_multicompany()
            sessions = self.env['pos.session'].search([('state', '=', 'closed')], order='stop_at asc')

            for session in sessions:
                difference = session.cash_register_difference
                currency = session.currency_id
                if currency and float_is_zero(difference, precision_rounding=currency.rounding):
                    continue
                if not currency and not difference:
                    continue

                ret["lines"].append({
                    'message': _("Session %s - Point of Sale: %s - Cash difference: %s - Closed: %s%s") % (
                        session.name or '',
                        session.config_id.name or '',
                        currency and format_amount(self.env, difference, currency) or difference,
                        session.stop_at and format_datetime(self.env, session.stop_at, tz=self.env.user.tz, dt_format='medium') or '',
                        is_multicompany and (_(' - Company: %s') % session.company_id.name) or '',
                    ),
                    'record': ('pos.session', session.id),
                })

        except Exception as exp:
            ret['exception'] = exp

        finally:
            ret['time_taken'] = time.time() - log_start_time

        return ret
