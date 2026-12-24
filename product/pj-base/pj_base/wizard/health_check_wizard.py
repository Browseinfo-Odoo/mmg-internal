# -*- coding: utf-8 -*-

from odoo import models, fields, api, _, tools
from odoo.exceptions import UserError
from odoo.tools import format_datetime


class HealthCheckWizard(models.TransientModel):
    _name = 'health.check.wizard'
    _description = 'Database Health Check Wizard'

    state = fields.Selection([('draft', 'Draft'), ('done', 'Done')], 'State', readonly=True, required=True, default='draft')
    message = fields.Html('Health Check Message', readonly=True, compute='_compute_message')
    message_data = fields.Json("Message Data", readonly=True)

    def _compute_message(self):
        for hc_wiz in self:
            if hc_wiz.message_data:
                hc_wiz.message = self._process_health_check_messages_data(hc_wiz.message_data)
            else:
                hc_wiz.message = False

    def btn_run_health_check(self):
        self.ensure_one()

        health_check_data = self.get_health_check_data()

        self.write({
            'message_data': health_check_data,
            'state': 'done',
        })

        return {
            'name': _('Database Health Check On %s') % format_datetime(self.env, fields.Datetime.now(), tz=self.env.user.tz, dt_format='medium'),
            'view_mode': 'form',
            'res_model': 'health.check.wizard',
            'type': 'ir.actions.act_window',
            'target': 'new',
            'res_id': self.id,
            'context': dict(self.env.context),
        }

    def btn_run_again(self):
        return self.btn_run_health_check()

    @api.model
    def get_health_check_data(self):
        return []

    def _get_health_check_section_labels(self):
        return {
            'purchase': _('Purchase'),
            'manufacturing': _('Manufacturing'),
            'inventory': _('Inventory'),
            'sales': _('Sales'),
            'point_of_sale': _('Point of Sale'),
            'accounting': _('Accounting'),
            'other': _('Other'),
        }

    def _render_health_check_block(self, message_block, container_lines_limit):
        if not (message_block.get('lines') or message_block.get('exception')):
            return None

        title = message_block.get('title') or _('Validation')
        description = message_block.get('description')
        lines = message_block.get('lines') or []
        count = len(lines)

        html = (
            '<div style="margin-bottom:12px;border:1px solid #dee2e6;border-radius:6px;overflow:hidden;">'
            '<div style="background:#f8f9fa;padding:8px 12px;border-bottom:1px solid #dee2e6;display:flex;align-items:center;gap:8px;">'
            f'<strong style="flex:1;">{title}</strong>'
            f'<span style="background:#dc3545;color:#fff;border-radius:10px;padding:1px 8px;font-size:11px;font-weight:600;">{count}</span>'
            '</div>'
        )

        if description:
            html += f'<div style="padding:6px 12px;color:#6c757d;font-size:13px;border-bottom:1px solid #f0f0f0;">{description}</div>'

        if lines:
            db_base_url = self.env['ir.config_parameter'].sudo().get_param('web.base.url')
            visible = lines[:container_lines_limit]
            hidden = lines[container_lines_limit:]

            def render_li(line_data):
                msg = line_data.get('message')
                if not msg:
                    return ''
                link = self.__get_record_link(db_base_url, line_data['record']) if line_data.get('record') else ''
                return f'<li style="padding:3px 0;font-size:13px;">{msg}{link}</li>'

            html += '<ul style="margin:0;padding:8px 12px 0px 28px;">'
            html += ''.join(filter(None, (render_li(l) for l in visible)))
            html += '</ul>'

            if hidden:
                html += (
                    '<details style="display:flex;flex-direction:column;padding:0 12px 8px;">'
                    '<ul style="order:1;margin:4px 0 0;padding-left:16px;">'
                )
                html += ''.join(filter(None, (render_li(l) for l in hidden)))
                html += (
                    '</ul>'
                    f'<summary style="order:2;cursor:pointer;color:#0d6efd;font-size:13px;'
                    f'padding:6px 0 2px;list-style:none;border-top:1px solid #f0f0f0;margin-top:4px;">'
                    f'<i class="fa fa-ellipsis-h" style="font-size:11px;margin-right:4px;"></i>'
                    f'{len(hidden)} more records</summary>'
                    '</details>'
                )

        elif message_block.get('exception'):
            exc = message_block['exception']
            html += f'<div style="padding:8px 12px;color:#dc3545;font-size:13px;"><i class="fa fa-exclamation-triangle"/> {exc}</div>'

        html += '</div>'
        return html

    def _process_health_check_messages_data(self, health_check_messages_data):
        container_lines_limit = self.env.context.get('health_check_cont_lines_limit', 5)
        section_labels = self._get_health_check_section_labels()
        section_order = list(section_labels.keys())
        total_time_taken = 0.0
        grouped = {}

        for message_block in health_check_messages_data:
            total_time_taken += message_block.get('time_taken', 0.0)

            block_html = self._render_health_check_block(message_block, container_lines_limit)
            if not block_html:
                continue

            section_key = message_block.get('section') or 'other'
            grouped.setdefault(section_key, []).append(block_html)

        ordered_keys = [k for k in section_order if k in grouped]
        ordered_keys += [k for k in grouped if k not in section_order]

        sections = []
        for section_key in ordered_keys:
            label = section_labels.get(section_key, section_key)
            sections.append(
                '<div style="margin:16px 0 8px;padding:6px 10px;background:#0d6efd;color:#fff;'
                'border-radius:6px;font-size:14px;font-weight:600;">'
                f'{label}'
                '</div>'
            )
            sections.extend(grouped[section_key])

        footer = (
            '<div style="margin-top:8px;padding:6px 10px;background:#f8f9fa;border:1px solid #dee2e6;'
            'border-radius:6px;color:#6c757d;font-size:12px;text-align:right;">'
            f'<i class="fa fa-clock-o" style="margin-right:4px;"></i>'
            f'{_("Completed in")} {total_time_taken:.2f}s'
            '</div>'
        )

        if not sections:
            body = (
                '<div style="text-align:center;padding:32px 16px;">'
                '<i class="fa fa-check-circle" style="font-size:48px;color:#198754;display:block;margin-bottom:12px;"></i>'
                f'<strong style="font-size:16px;color:#198754;">{_("All checks passed!")}</strong>'
                f'<p style="color:#6c757d;font-size:13px;margin-top:6px;">{_("No issues or inconsistencies were found in the database.")}</p>'
                '</div>'
            )
        else:
            body = ''.join(sections)

        return f'<div style="font-family:inherit;">{body}{footer}</div>'

    def __get_record_link(self, db_base_url, record_details):
        url = f"{db_base_url}/web#model={record_details[0]}&id={record_details[1]}&view_type=form"
        return f' <a href="{url}" target="_blank" title="Open record" style="color:#6c757d;margin-left:4px;"><i class="fa fa-external-link"></i></a>'

    @tools.ormcache('self.env.uid')
    def __is_multicompany(self):
        self.env.cr.execute("SELECT COUNT(*) FROM res_company;")
        return self.env.cr.fetchone()[0] > 1
