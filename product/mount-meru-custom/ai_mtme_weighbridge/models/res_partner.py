# -*- coding: utf-8 -*-

from odoo import models, fields, api, _

import logging

_logger = logging.getLogger(__name__)


class Partner(models.Model):
    _inherit = "res.partner"
    
    weighbridge_active = fields.Boolean('Weighbridge Active', compute='_compute_weighbridge_active')
    weighbridge_uuid = fields.Char('Weighbridge UUID', readonly=True, copy=False)
    
    @api.depends('company_ids')
    def _compute_weighbridge_active(self):
        all_active_weighbridge_accounts = self.env['weighbridge.account'].sudo().search([('state','=','active')])
        
        for ptn in self:
            if ptn.company_ids:
                ptn.weighbridge_active = bool(all_active_weighbridge_accounts.filtered(lambda wacc: wacc.company_id.id in ptn.company_ids.ids))
            else:
                ptn.weighbridge_active = bool(all_active_weighbridge_accounts)
    
    @api.model_create_multi
    def create(self, vals_list):
        partners = super().create(vals_list)
        self._cr.precommit.add(partners._update_to_weighbridge_no_error_raise)
        return partners
    
    def write(self, vals):
        res = super().write(vals)
        
        if any(fn in ('name', 'street', 'street2', 'phone', 'mobile', 'email', 'country_id', 'state_id', 'parent_id', 'company_ids') for fn in vals.keys()):
            self._cr.precommit.add(self._update_to_weighbridge_no_error_raise)
        
        return res
    
    def btn_force_report_to_weighbridge(self):
        partners_sent_to_weighbridge = self._update_to_weighbridge()
        
        if partners_sent_to_weighbridge:
            notification_type = 'success'
            notification_message = _('Contact reported to weighbridge successfully')
        else:
            notification_type = 'warning'
            notification_message = _('Contact not reported to weighbridge. Check if any of the contact companies have any weighbridge account active.')
        
        return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': 'Weighbridge API',
                    'message': notification_message,
                    'type': notification_type,
                    'sticky': False,
                    'next': {'type': 'ir.actions.act_window_close'},
                }
            }
    
    def _update_to_weighbridge(self, raise_exception=True):
        partners_sent_to_weighbridge = self.env['res.partner']
        
        if self:
            all_active_weighbridge_accounts = self.env['weighbridge.account'].sudo().search([('state','=','active')])
            
            if all_active_weighbridge_accounts:
                for partner in self:
                    if partner.company_ids:
                        weighbridge_accounts = all_active_weighbridge_accounts.filtered(lambda wacc: wacc.company_id in partner.company_ids)
                    else:
                        weighbridge_accounts = all_active_weighbridge_accounts
                        
                    for weighbridge_account in weighbridge_accounts:
                        try:
                            weighbridge_account._update_customer(partner)
                            partners_sent_to_weighbridge |= partner
                            
                        except:
                            if raise_exception:
                                raise
                            else:
                                _logger.exception('Exception caught updating customer to weighbridge')
        
        return partners_sent_to_weighbridge
    
    def _update_to_weighbridge_no_error_raise(self):
        return self._update_to_weighbridge(raise_exception=False)
    