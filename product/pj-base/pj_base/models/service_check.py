# -*- coding: utf-8 -*-

from odoo import models, fields, api, _

import requests
from datetime import timedelta
import logging

_logger = logging.getLogger(__name__)


class ServiceCheck(models.Model):
    _name = 'service.check'
    _description = 'Service Check'
    
    name = fields.Char('Service Name', required=True)
    url = fields.Char('Service URL', required=True)
    partner_ids = fields.Many2many('res.partner', 'service_check_partners_rel', 'service_check_id', 'partner_id', 'Contacts To Send Email', help='Contacts that will receive an email when the service is down and it is back again.')
    active = fields.Boolean('Active', default=True)
    log_ids = fields.One2many('service.check.log', 'service_check_id', 'Failure Logs', readonly=True)
    last_log_id = fields.Many2one('service.check.log', 'Last log', compute='_compute_last_log', store=True)
    state = fields.Selection([('active','Active'),('inactive','Inactive')], compute='_compute_last_log', store=True)
    
    @api.depends('log_ids', 'log_ids.end_datetime', 'active')
    def _compute_last_log(self):
        for service_check in self:
            service_check.last_log_id = self.env['service.check.log'].search([('service_check_id','=',service_check.id)], order='start_datetime DESC', limit=1)
            if service_check.active:
                if service_check.last_log_id and not service_check.last_log_id.end_datetime:
                    service_check.state = 'inactive'
                else:
                    service_check.state = 'active'
            else:
                service_check.state = False
    
    def btn_check(self):
        for service_check in self:
            service_check._make_check_request()
        
        active_services = self.filtered(lambda serv: serv.state == 'active')
        inactive_services = self.filtered(lambda serv: serv.state == 'inactive')
        
        if not active_services and not inactive_services:
            return
        
        if active_services and not inactive_services:
            ntype = 'success'
        elif inactive_services and not active_services:
            ntype = 'danger'
        else:
            ntype = 'warning'
        
        messages = []
        for active_service in active_services:
            messages.append(_("The service '%s' is currently active.") % active_service.name)
        for inactive_service in inactive_services:
            messages.append(_("The service '%s' is currently inactive!") % inactive_service.name)
        
        return self.env['pj.utils'].display_notification(_('Service Check'), '\n'.join(messages), ntype=ntype, sticky=False)
    
    def _make_check_request(self):
        self.ensure_one()
        
        check_failed = True
        try:
            response = requests.get(self.url, timeout=90)
            if response.status_code == 200:
                check_failed = False
        except:
            _logger.exception('Service check failure!')
        
        if not check_failed:
            if self.last_log_id and not self.last_log_id.end_datetime:
                self.last_log_id.sudo().write({'end_datetime': fields.Datetime.now()})
                self._send_active_email()
        else:
            if not self.last_log_id or self.last_log_id.end_datetime:
                self.sudo().write({'log_ids': [(0,0,{})]})
                self._send_inactive_email()
    
    def _send_inactive_email(self):
        self.ensure_one()
        
        last_logs = self.env['service.check.log'].search([('service_check_id','=',self.id)], order='start_datetime DESC', limit=2)
        if len(last_logs) > 1 and (last_logs[0].start_datetime - last_logs[1].start_datetime).total_seconds() < 86400: # 1 day
            return
        
        sc_inact_mail_template = self.env.ref('pj_base.service_check_inactive_mail_template', raise_if_not_found=False)
        if not sc_inact_mail_template:
            return
        
        sc_inact_mail_template.sudo().send_mail(self.id, force_send=True, email_layout_xmlid='mail.mail_notification_light')
    
    def _send_active_email(self):
        self.ensure_one()
        
        last_logs = self.env['service.check.log'].search([('service_check_id','=',self.id)], order='start_datetime DESC', limit=2)
        if len(last_logs) > 1 and ((last_logs[0].end_datetime or fields.Datetime.now()) - (last_logs[1].end_datetime or fields.Datetime.now())).total_seconds() < 86400: # 1 day
            return
        
        sc_act_mail_template = self.env.ref('pj_base.service_check_active_mail_template', raise_if_not_found=False)
        if not sc_act_mail_template:
            return
        
        sc_act_mail_template.sudo().send_mail(self.id, force_send=True, email_layout_xmlid='mail.mail_notification_light')
    
    def _cron_service_checks(self):
        for service_check in self.search([('active','=',True)]):
            try:
                service_check._make_check_request()
                self._cr.commit()
            except:
                self._cr.rollback()
                self.env['logger'].log_exception('S.CHECK', f'service check {service_check.display_name} crash')
    

class ServiceCheckLog(models.Model):
    _name = 'service.check.log'
    _description = 'Service Check Log'
    _log_access = False
    _order = 'service_check_id, start_datetime DESC'
    
    service_check_id = fields.Many2one('service.check', 'Service Check', required=True, ondelete='cascade')
    start_datetime = fields.Datetime('Start Date/Time', required=True, default=fields.Datetime.now)
    end_datetime = fields.Datetime('End Date/Time')
    duration = fields.Char('Duration', compute='_compute_duration', store=True)
    
    @api.depends('start_datetime', 'end_datetime')
    def _compute_duration(self):
        for scl in self:
            if scl.end_datetime:
                scl.duration = str(timedelta(seconds=(scl.end_datetime-scl.start_datetime).total_seconds()))
            else:
                scl.duration = False
    