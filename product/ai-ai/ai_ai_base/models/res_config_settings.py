# -*- coding: utf-8 -*-

from odoo import api, fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    ai_default_ask_agent_id = fields.Many2one('ai.agent', "Default Ask AI Agent", help="Agent used when pressing the 'Ask AI' button. Leave empty to use Odoo's default.")
    
    def set_values(self):
        super().set_values()
        self.env['ir.config_parameter'].sudo().set_param('ai.default_ask_agent_id', str(self.ai_default_ask_agent_id.id) if self.ai_default_ask_agent_id else '0')
    
    @api.model
    def get_values(self):
        res = super().get_values()
        agent_id = int(self.env['ir.config_parameter'].sudo().get_param('ai.default_ask_agent_id', '0'))
        res['ai_default_ask_agent_id'] = agent_id or False
        return res
    