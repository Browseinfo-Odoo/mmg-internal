# -*- coding: utf-8 -*-

from odoo import models, fields, api

from datetime import date
import logging

_logger = logging.getLogger(__name__)


class AccountPayment(models.Model):
    _inherit = 'account.payment'
    
    post_dated_check = fields.Boolean('Post Dated Check', compute='_compute_post_dated_check', store=True, help="Odoo will send an email reminder to the client, on the payment date defined, for the check to be deposited.")
    post_dated_check_email_sent = fields.Boolean('Post Dated Check Sent', readonly=True, copy=False)
    
    @api.depends('date', 'state', 'post_dated_check_email_sent')
    def _compute_post_dated_check(self):
        for payment in self:
            if payment.state != 'in_process' or payment.payment_type != 'inbound' or not payment.create_date or not payment.date or payment.date <= payment.create_date.date():
                payment.post_dated_check = False
            else:
                payment.post_dated_check = True
    
    @api.model
    def _cron_post_notification_check(self):
        pdc_email_template = self.env.ref('ai_mtme_account.payment_post_notification_check_mail_template', raise_if_not_found=False)
        subtype_id = self.env['ir.model.data']._xmlid_to_res_id('mail.mt_note')
        
        if pdc_email_template:
            payments_to_send_notif = self.sudo().search([
                ('post_dated_check','=',True),
                ('post_dated_check_email_sent','=',False),
                ('date','<=',date.today()),
            ])
            
            for payment in payments_to_send_notif:
                try:
                    payment.with_context(force_send=True).message_post_with_source(
                        pdc_email_template,
                        email_layout_xmlid='mail.mail_notification_light',
                        subtype_id=subtype_id,
                    )
                except:
                    _logger.exception("post_notification_check failed for payment %s" % payment.id)
                
                payment.post_dated_check_email_sent = True
    