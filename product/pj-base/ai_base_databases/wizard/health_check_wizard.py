# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.tools import format_datetime


class HealthCheckWizard(models.TransientModel):
    _inherit = 'health.check.wizard'

    project_id = fields.Many2one('project.project', 'Remote Database', readonly=True)

    @api.model
    def show_remote_health_check(self, health_check_data, project, title=None):
        wiz = self.create({
            'state': 'done',
            'message_data': health_check_data,
            'project_id': project.id,
        })

        return {
            'name': title or (_('Database Health Check On %s') % format_datetime(self.env, fields.Datetime.now(), tz=self.env.user.tz, dt_format='medium')),
            'view_mode': 'form',
            'res_model': 'health.check.wizard',
            'type': 'ir.actions.act_window',
            'target': 'new',
            'res_id': wiz.id,
            'context': dict(self.env.context),
        }

    def btn_run_again(self):
        self.ensure_one()

        if self.project_id:
            return self.project_id.action_get_db_health_check()
        else:
            return super().btn_run_again()

    def __get_record_link(self, db_base_url, record_details):
        if self.project_id:
            db_base_url = self.project_id.database_url
        return super().__get_record_link(db_base_url, record_details)
