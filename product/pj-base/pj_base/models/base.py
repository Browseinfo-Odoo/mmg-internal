# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.tools import config
from . import pj_api
from odoo.addons.base.models.res_users import Users as BaseUser

from markupsafe import Markup


class BigInteger(fields.Integer):
    column_type = ('int8', 'bigint')

fields.BigInteger = BigInteger


class Company(models.Model):
    _inherit = 'res.company'
    
    address = fields.Char('Address', compute='_compute_line_address', readonly=True, store=True)
    odoo_supplier = fields.Char('Odoo Supplier', compute='_compute_odoo_supplier')
    
    web_background_image = fields.Binary('Homeu Background Image', attachment=True)
    
    @api.depends('street', 'street2', 'city', 'zip', 'state_id', 'country_id')
    def _compute_line_address(self):
        for comp in self:
            comp.address = ', '.join([a for a in (comp.street, comp.street2, comp.zip, comp.city, comp.state_id.name, comp.country_id.name) if a])
     
    def _compute_odoo_supplier(self):
        self.odoo_supplier = config.get('odoo_supplier', 'Odoo')
    

class Country(models.Model):
    _inherit = 'res.country'
    
    @pj_api.block_unlink_with_xml_id
    def unlink(self):
        return super(Country, self).unlink()
    
    @pj_api.block_write_with_xml_id('code')
    def write(self, vals):
        return super(Country, self).write(vals)


class Currency(models.Model):
    _inherit = 'res.currency'
    
    @pj_api.block_unlink_with_xml_id
    def unlink(self):
        return super(Currency, self).unlink()
    
    @pj_api.block_write_with_xml_id('name', 'rounding', 'decimal_places')
    def write(self, vals):
        return super(Currency, self).write(vals)


class ResUsers(models.Model):
    _name = 'res.users'
    _inherit = ['res.users', 'mail.thread']
    
    @api.model_create_multi
    def create(self, vals_list):
        return super(ResUsers, self.with_context(mail_create_nosubscribe=True, partner_mail_create_nosubscribe=False)).create(vals_list)
    

class ResPartner(models.Model):
    _inherit = 'res.partner'
    
    @api.model_create_multi
    def create(self, vals_list):
        ctx = self.env.context
        return super(ResPartner, self.with_context(mail_create_nosubscribe=ctx.get('partner_mail_create_nosubscribe', ctx.get('mail_create_nosubscribe', False)))).create(vals_list)
    

class ResGroups(models.Model):
    _inherit = 'res.groups'
    
    def write(self, vals):
        if 'users' not in vals and 'implied_ids' not in vals:
            return super().write(vals)
        
        pre_write_user_ids = self.users.ids
        old_groups = {user.id: set(user.groups_id.ids) for user in self.users}
        
        result = super().write(vals)
        
        for user in self.env['res.users'].sudo().browse(pre_write_user_ids):
            new_group_ids = set(user.groups_id.ids)
            old_group_ids = old_groups.get(user.id, set())
            added_ids = new_group_ids - old_group_ids
            removed_ids = old_group_ids - new_group_ids
            
            if not added_ids and not removed_ids:
                continue
            
            _post_user_groups_change(user, added_ids, removed_ids)
        
        return result
    

base_user_write = BaseUser.write

def base_user_write_replacement(self, vals):
    if 'groups_id' not in vals:
        return base_user_write(self, vals)
    
    old_groups = {user.id: set(user.groups_id.ids) for user in self}
    result = base_user_write(self, vals)
    
    changed_by = self.env.user
    for user in self:
        new_group_ids = set(user.groups_id.ids)
        old_group_ids = old_groups.get(user.id, set())
        
        added_ids = new_group_ids - old_group_ids
        removed_ids = old_group_ids - new_group_ids
        
        if not added_ids and not removed_ids:
            continue
        
        _post_user_groups_change(user, added_ids, removed_ids)
    
    return result
    
BaseUser.write = base_user_write_replacement


def _post_user_groups_change(user, added_ids, removed_ids):
    groups_model = user.env['res.groups'].sudo()
    lines = []
    
    if added_ids:
        names = ', '.join(groups_model.browse(added_ids).mapped('full_name'))
        lines.append(_('<b>Groups added:</b> %s', names))
    
    if removed_ids:
        names = ', '.join(groups_model.browse(removed_ids).mapped('full_name'))
        lines.append(_('<b>Groups removed:</b> %s', names))
    
    user.sudo().message_post(
        body=Markup('<br/>'.join(lines)),
        subject=_('Security Groups Changed'),
        message_type='comment',
        subtype_xmlid='mail.mt_note',
    )
