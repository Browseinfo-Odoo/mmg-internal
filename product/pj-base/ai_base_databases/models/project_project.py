# -*- coding: utf-8 -*-

from odoo import models, fields, _
from odoo.exceptions import UserError
from odoo.addons.databases.api import OdooDatabaseApi
from odoo.tools import format_datetime


class ProjectProject(models.Model):
    _inherit = 'project.project'

    database_fetch_health_check = fields.Boolean("Fetch Health Checks", default=False)

    def action_get_db_health_check(self):
        self.ensure_one()

        health_check_data = self._get_get_db_health_check_data()
        if isinstance(health_check_data, Exception):
            raise UserError(_("Error raised when making the request to the database: %s") % health_check_data)

        return self.env['health.check.wizard'].show_remote_health_check(health_check_data, self, title=_('Database %s Health Check On %s') % (self.name, format_datetime(self.env, fields.Datetime.now(), tz=self.env.user.tz, dt_format='medium')))

    def _get_get_db_health_check_data(self):
        ret = {}

        for project in self:
            if project.database_hosting:
                try:
                    odoo_api = OdooDatabaseApi(project.database_url, project.database_name, project.database_api_login, project.sudo().database_api_key_to_use)
                    health_check_data = odoo_api.post_json2('health.check.wizard', 'get_health_check_data', timeout=1000)
                    ret[project.id] = health_check_data

                except Exception as exp:
                    ret[project.id] = exp

            else:
                ret[project.id] = UserError(_("The project '%s' doesn't have the database details set!") % project.display_name)

        if len(ret) == 1 and len(self) == 1:
            ret = list(ret.values())[0]

        return ret
