# -*- coding: utf-8 -*-

from odoo import api, models, fields

import pytz
from datetime import datetime
import logging

_logger = logging.getLogger(__name__)


class Utils(models.AbstractModel):
    _name = 'pj.utils'
    _description = 'Utility Functions'
    
    @api.model
    def set_updatable(self, xml_idents):
        if isinstance(xml_idents, str):
            xml_idents = [xml_idents]
        
        for xml_ident in xml_idents:
            assert "." in xml_ident
            module, name = xml_ident.split(".", 1)
            self._cr.execute("UPDATE ir_model_data SET noupdate = FALSE WHERE module = %s AND name = %s;", (module, name))
    
    @api.model
    def set_no_updatable(self, xml_idents):
        if isinstance(xml_idents, str):
            xml_idents = [xml_idents]
        
        for xml_ident in xml_idents:
            assert "." in xml_ident
            module, name = xml_ident.split(".", 1)
            self._cr.execute("UPDATE ir_model_data SET noupdate = TRUE WHERE module = %s AND name = %s;", (module, name))
    
    @api.model
    def delete_if_exists(self, xml_idents):
        if isinstance(xml_idents, str):
            xml_idents = [xml_idents]
        
        for xml_ident in xml_idents:
            assert "." in xml_ident
            module, name = xml_ident.split(".", 1)
            self._cr.execute("SELECT model, res_id FROM ir_model_data WHERE module = %s AND name = %s LIMIT 1;", (module, name))
            record = self._cr.fetchone()
            if record:
                record_model, record_id = record
                record_table = self.env[record_model]._table
                self._cr.execute("DELETE FROM " + record_table + " WHERE id = %s;", (record_id,))
    
    @api.model
    def display_notification(self, title, message, ntype='info', sticky=False):
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': title,
                'message': message,
                'type': ntype,
                'sticky': sticky,
                'next': {'type': 'ir.actions.act_window_close'},
            }
        }
    
    @api.model
    def return_action(self, action_xml_id):
        [action_values] = self.env.ref(action_xml_id).read()
        return action_values
    
    @api.model
    def record_activity_for_financial_managers(self, activity_record, company=None, act_type=None, due_date=None, message_summary=None, message_body=None):
        return self.record_activity_for_group('account.group_account_manager', activity_record, company=company, act_type=act_type, due_date=due_date, message_summary=message_summary, message_body=message_body)
    
    @api.model
    def record_activity_for_supply_chain_managers(self, activity_record, company=None, act_type=None, due_date=None, message_summary=None, message_body=None):
        return self.record_activity_for_group('stock.group_stock_manager', activity_record, company=company, act_type=act_type, due_date=due_date, message_summary=message_summary, message_body=message_body)
    
    @api.model
    def record_activity_for_group(self, group_xmlid, activity_record, company=None, act_type=None, due_date=None, message_summary=None, message_body=None):
        ret = self.env['mail.activity']
        
        security_group = self.env.ref(group_xmlid, raise_if_not_found=False)
        
        if security_group:
            if not company:
                company = self.env.company
            
            users = security_group.users.filtered(lambda usr: company in usr.company_ids)
            
            for user in users:
                ret |= self.record_activity(activity_record, act_type=act_type, user_assigned=user, due_date=due_date, message_summary=message_summary, message_body=message_body)
        
        return ret
    
    @api.model
    def record_activity(self, activity_record, act_type=None, user_assigned=None, due_date=None, message_summary=None, message_body=None):
        activity_record.ensure_one()
        
        if not act_type:
            act_type = self.env.ref('mail.mail_activity_data_todo')
        
        if not user_assigned:
            user_assigned = self.env.user
        
        if not due_date:
            due_date = fields.Date.today()
        
        return self.env['mail.activity'].create({
            'res_model_id': self.env['ir.model']._get(activity_record._name).id,
            'res_id': activity_record.id,
            'activity_type_id': act_type.id,
            'summary': message_summary,
            'note': message_body,
            'date_deadline': due_date,
            'automated': True,
            'user_id': user_assigned.id,
            })
    
    @api.model
    def cancel_activities(self, activity_record, act_type=None):
        if act_type:
            activities_to_cancel = activity_record.activity_ids.filtered(lambda act: act.activity_type_id == act_type)
        else:
            activities_to_cancel = activity_record.activity_ids
        activities_to_cancel.unlink()
    
    @api.model
    def get_tz(self):
        if self._context.get('tz'):
            try:
                return pytz.timezone(self._context['tz'])
            except pytz.UnknownTimeZoneError:
                pass
        
        if self.env.user.tz:
            try:
                return pytz.timezone(self.env.user.tz)
            except pytz.UnknownTimeZoneError:
                pass
        
        return pytz.utc
    
    @api.model
    def get_tz_now_datetime(self, tz_convert=None):
        ret = datetime.now(self.get_tz())
        if tz_convert:
            ret = ret.astimezone(tz_convert)
        return ret
    
    @api.model
    def from_utc_to_user_tz(self, dt):
        return dt.replace(tzinfo=pytz.utc).astimezone(self.get_tz())
    