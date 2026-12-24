# -*- coding: utf-8 -*-

from odoo import models, fields, api, _

from datetime import timedelta

_DEFAULT_RETENTION_DAYS = 90


class WeighbridgeSyncLog(models.Model):
    _name = 'weighbridge.sync.log'
    _description = 'Weighbridge Sync Log'
    _order = 'id desc'
    _rec_name = 'endpoint'
    
    weighbridge_account_id = fields.Many2one('weighbridge.account', 'Weighbridge Account', required=True, ondelete='cascade', index=True, readonly=True)
    http_method = fields.Char('HTTP Method', readonly=True)
    endpoint = fields.Char('Endpoint', readonly=True)
    res_model = fields.Char('Odoo Model', readonly=True, index=True)
    res_id = fields.Integer('Odoo Record ID', readonly=True, index=True)
    res_name = fields.Char('Odoo Record', readonly=True, help='Record name at the time of the request.')
    record_exists = fields.Boolean('Record Exists in Odoo', compute='_compute_record_exists', help='False if the record was deleted or never committed in Odoo (e.g. its transaction was rolled back after the request was sent).')
    payload = fields.Text('Payload Sent', readonly=True)
    response_status = fields.Integer('HTTP Status', readonly=True)
    response_body = fields.Text('Response', readonly=True)
    api_code = fields.Char('API Code', readonly=True)
    api_description = fields.Char('API Description', readonly=True)
    state = fields.Selection([('success', 'Success'), ('error', 'Error')], 'Result', readonly=True, index=True)
    error_message = fields.Text('Error', readonly=True)
    duration = fields.Float('Duration (s)', digits=(16, 3), readonly=True)
    user_id = fields.Many2one('res.users', 'User', readonly=True)
    
    @api.depends('res_model', 'res_id')
    def _compute_record_exists(self):
        for log in self:
            log.record_exists = bool(log.res_model in self.env and log.res_id and self.env[log.res_model].sudo().browse(log.res_id).exists())
    
    def action_open_record(self):
        self.ensure_one()
        if not self.record_exists:
            return False
        return {
            'type': 'ir.actions.act_window',
            'res_model': self.res_model,
            'res_id': self.res_id,
            'view_mode': 'form',
        }
    
    @api.model
    def _cron_purge_old_logs(self):
        retention_days = int(self.env['ir.config_parameter'].sudo().get_param('ai_mtme_weighbridge.sync_log_retention_days', _DEFAULT_RETENTION_DAYS))
        if retention_days > 0:
            self.sudo().search([('create_date', '<', fields.Datetime.now() - timedelta(days=retention_days))]).unlink()
    