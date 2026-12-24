# -*- coding: utf-8 -*-

from odoo import fields, SUPERUSER_ID, _
from odoo.tools import clean_context, format_date, format_datetime, format_amount, float_repr
from odoo.exceptions import UserError

from markupsafe import Markup
from datetime import datetime


def log_changes_on_parent(parent_field, parent_childs_field, log_fields=[], ident_field='display_name'):
    def _log_changes_on_parent(method):
        
        def _perform_write_log(self, vals, *args, **kwargs):
            fnames = not log_fields and self._fields or {fname: fld for (fname,fld) in self._fields.items() if fname in log_fields}
            fnames = set({k:v for (k,v) in fnames.items() if v.type in ('integer', 'float', 'char', 'text', 'datetime', 'monetary', 'date', 'boolean', 'selection', 'many2one', 'one2many', 'many2many') and not v.automatic}.keys())
            
            def _compute_parent_message(records, changes, tracked_fields):
                _create_tracking_values = records.env['mail.tracking.value']._create_tracking_values
                
                for parent_record, p_records in records.grouped(parent_field).items():
                    parent_childs_field_label = parent_record._fields[parent_childs_field].string
                    
                    body = f"<div style=\"font-weight: 500;\">{parent_childs_field_label} {_('updated')}</div>"
                    
                    for p_record in p_records:
                        body += f"<div>{_('Record')} {p_record[ident_field]}:</div><div><ul class=\"mb-0 ps-4\">"
                        
                        for fd, vals in changes.get(p_record.id, {}).items():
                            field_details = tracked_fields[fd]
                            field_string = field_details['string']
                            field_type = field_details['type']
                            initial_value = vals['initial_value']
                            new_value = vals['new_value']
                            
                            if field_type == 'boolean':
                                initial_value = initial_value and _('Yes') or _('No')
                                new_value = new_value and _('Yes') or _('No')
                            elif field_type == 'float':
                                digits = field_details.get('digits')
                                if digits and isinstance(digits, tuple) and len(digits) > 1:
                                    initial_value = float_repr(initial_value or 0.0, precision_digits=digits[1])
                                    new_value = float_repr(new_value or 0.0, precision_digits=digits[1])
                            elif field_type == 'monetary':
                                currency = p_record[field_details['currency_field']]
                                if currency:
                                    initial_value = initial_value and format_amount(records.env, initial_value, currency) or None
                                    new_value = new_value and format_amount(records.env, new_value, currency) or None
                            elif field_type == 'date':
                                initial_value = initial_value and format_date(records.env, initial_value) or None
                                new_value = new_value and format_date(records.env, new_value) or None
                            elif field_type == 'datetime':
                                initial_value = initial_value and format_datetime(records.env, initial_value, dt_format='short') or None
                                new_value = new_value and format_datetime(records.env, new_value, dt_format='short') or None
                            elif field_type == 'selection':
                                initial_value = initial_value and dict(field_details['selection']).get(initial_value, initial_value) or None
                                new_value = new_value and dict(field_details['selection']).get(new_value, new_value) or None
                            elif field_type == 'many2one':
                                initial_value = initial_value and initial_value.display_name or None
                                new_value = new_value and new_value.display_name or None
                            elif field_type in {'one2many', 'many2many'}:
                                initial_value = initial_value and ', '.join(initial_value.mapped('display_name')) or None
                                new_value = new_value and ', '.join(new_value.mapped('display_name')) or None
                            
                            if initial_value is None or initial_value == False: initial_value = _('None')
                            if new_value is None or new_value == False: new_value = _('None')
                            
                            body += f"""
                                <li class="o-mail-Message-tracking mb-1" role="group">
                                    <span class="o-mail-Message-trackingOld me-1 px-1 text-muted fw-bold">{initial_value}</span>
                                    <i class="o-mail-Message-trackingSeparator fa fa-long-arrow-right mx-1 text-600"></i>
                                    <span class="o-mail-Message-trackingNew me-1 fw-bold text-info">{new_value}</span>
                                    <span class="o-mail-Message-trackingField ms-1 fst-italic text-muted">({field_string})</span>
                                </li>
                            """
                        
                        body += "</ul></div>"
                    
                    parent_record._message_log(body=Markup(body))
            
            def _track_finalize_parent():
                initial_values = self.env.cr.precommit.data.pop(f'mail.tracking.parent.{self._name}', {})
                
                ids = [id_ for id_, vals in initial_values.items() if vals]
                if not ids:
                    return
                
                context = clean_context(self._context)
                records = self.browse(ids).sudo().with_context(context)
                                                
                tracked_fields = records.fields_get(fnames, attributes=('string', 'type', 'selection', 'currency_field', 'digits'))
                changes = {}
                
                for record in records:
                    record_initial_values = initial_values.get(record.id, {})
                    updated = {}
                    
                    fields_track_info = record._mail_track_order_fields(tracked_fields)
                    for col_name, _sequence in fields_track_info:
                        if col_name not in record_initial_values:
                            continue
                        initial_value, new_value = record_initial_values[col_name], record[col_name]
                        if new_value == initial_value or (not new_value and not initial_value):
                            continue
                        
                        updated[col_name] = {'initial_value': initial_value, 'new_value': new_value}
                    
                    if updated:
                        changes[record.id] = updated
                
                if changes:
                    _compute_parent_message(records, changes, tracked_fields)
                
                self.env.flush_all()
            
            def _track_prepare_parent():
                no_log = self._context.get('tracking_disable') or self._context.get('mail_notrack') or self._context.get('mail_notrack_child')
                if no_log:
                    return
                
                self.env.cr.precommit.add(_track_finalize_parent)
                initial_values = self.env.cr.precommit.data.setdefault(f'mail.tracking.parent.{self._name}', {})
                for record in self:
                    if not record.id:
                        continue
                    values = initial_values.setdefault(record.id, {})
                    if values is not None:
                        for fname in fnames:
                            values.setdefault(fname, record[fname])
            
            _track_prepare_parent()
            return method(self, vals, *args, **kwargs)
        
        def _perform_create_log(self, vals, *args, **kwargs):
            created_records = method(self, vals, *args, **kwargs)
            
            no_log = self._context.get('tracking_disable') or self._context.get('mail_notrack') or self._context.get('mail_notrack_child')
            
            if created_records and not no_log:
                for parent_record, created_records in created_records.grouped(parent_field).items():
                    if parent_record:
                        parent_childs_field_label = parent_record._fields[parent_childs_field].string
                        body = f"<div style=\"font-weight: 500;\">{parent_childs_field_label} {_('records created')}</div>"
                        
                        for created_record in created_records:
                            body += f"""
                                <div>
                                    <ul class=\"mb-0 ps-4\">
                                        <li class="o-mail-Message-tracking mb-1" role="group">
                                            <span class="o-mail-Message-trackingOld me-1 px-1 text-muted fw-bold">{created_record[ident_field]}</span>
                                        </li>
                                    </ul>
                                </div>
                            """
                        parent_record._message_log(body=Markup(body))
            
            return created_records
        
        def _perform_unlink_log(self, *args, **kwargs):
            no_log = self._context.get('tracking_disable') or self._context.get('mail_notrack') or self._context.get('mail_notrack_child')
            
            if not self or no_log:
                return method(self, *args, **kwargs)
            
            delete_records_data = {}
            
            for parent_record, records_to_delete in self.grouped(parent_field).items():
                delete_records_data[parent_record] = []
                
                for record_to_delete in records_to_delete:
                    delete_records_data[parent_record].append( (record_to_delete, record_to_delete[ident_field]) )
            
            ret = method(self, *args, **kwargs)
            
            for parent_record, child_records_data in delete_records_data.items():
                if parent_record.exists():
                    records_deleted = []
                    
                    for child_record, child_record_name in child_records_data:
                        if not child_record.exists():
                            records_deleted.append(child_record_name)
                    
                    if records_deleted:
                        parent_childs_field_label = parent_record._fields[parent_childs_field].string
                        body = f"<div style=\"font-weight: 500;\">{parent_childs_field_label} {_('records deleted')}</div>"
                        
                        for record_deleted in records_deleted:
                            body += f"""
                                <div>
                                    <ul class=\"mb-0 ps-4\">
                                        <li class="o-mail-Message-tracking mb-1" role="group">
                                            <span class="o-mail-Message-trackingOld me-1 px-1 text-muted fw-bold">{record_deleted}</span>
                                        </li>
                                    </ul>
                                </div>
                            """
                        parent_record._message_log(body=Markup(body))
            
            return ret
        
        if method.__name__ == 'write':
            return _perform_write_log
        elif method.__name__ == 'create':
            return _perform_create_log
        elif method.__name__ == 'unlink':
            return _perform_unlink_log
        else:
            raise Exception('log_changes_on_parent decorator can only be added to the methods write, create and unlink!')
        
        return _perform_write_log
    return _log_changes_on_parent

def block_unlink_with_xml_id(method):
    def check_unlink(self, *args, **kwargs):
        if self._uid != SUPERUSER_ID:
            invalid_record_ids = __check_xml_id_records(self)
            if invalid_record_ids:
                invalid_records = self.filtered(lambda rec: rec.id in [ir[0] for ir in invalid_record_ids])
                raise UserError(_("You are not allowed to delete the following records:\n\n%s\n\nOnly the system administrator can remove those records.") % '\n'.join([f'- {rng[1]}' for rng in invalid_records.name_get()]))
        
        return method(self, *args, **kwargs)
    return check_unlink

def block_write_with_xml_id(*check_fields):
    def _block_write_with_xml_id(method):
        def check_write(self, vals, *args, **kwargs):
            if vals and self._uid != SUPERUSER_ID:
                nonlocal check_fields
                
                if not check_fields or [fld for fld in check_fields if fld in vals.keys()]:
                    invalid_record_ids = __check_xml_id_records(self)
                    if invalid_record_ids:
                        invalid_records = self.filtered(lambda rec: rec.id in [ir[0] for ir in invalid_record_ids])
                        
                        if not check_fields:
                            raise UserError(_("You are not allowed to edit the following records:\n\n%s\n\nOnly the system administrator can edit those records.") % '\n'.join([f'- {rng[1]}' for rng in invalid_records.name_get()]))
                        else:
                            edited_field_names = [fld for fld in check_fields if fld in vals.keys()]
                            raise UserError(_("You are not allowed to edit the following fields:\n\n%s\n\nOn the following records:\n\n%s\n\nOnly the system administrator can edit those records.") % ('\n'.join(['- ' + (self._fields.get(f) and self._fields[f].string) or f for f in edited_field_names]), '\n'.join([f'- {rng[1]}' for rng in invalid_records.name_get()])))
                        
            return method(self, vals, *args, **kwargs)
        return check_write
    return _block_write_with_xml_id

def __check_xml_id_records(orm_record):
    if not orm_record._ids: return []
    orm_record._cr.execute("""
                        SELECT res_id
                        FROM ir_model_data
                        WHERE model = %s
                        AND res_id IN %s
                     """, (orm_record._name, tuple(orm_record._ids)))
    return orm_record._cr.fetchall()
