# -*- coding: utf-8 -*-

from odoo import models, fields


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'
    
    claude_key_enabled = fields.Boolean(
        string="Enable custom Anthropic Claude API key",
        compute='_compute_claude_key_enabled',
        readonly=False,
        groups='base.group_system',
        default=lambda self: self.env['ir.config_parameter'].sudo().get_param('ai.claude_key', False),
    )
    claude_key = fields.Char(
        string="Anthropic Claude API key",
        config_parameter='ai.claude_key',
        readonly=False,
        groups='base.group_system',
    )
    
    def _compute_claude_key_enabled(self):
        for record in self:
            record.claude_key_enabled = bool(record.claude_key)
    