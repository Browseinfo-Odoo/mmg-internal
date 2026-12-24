# -*- coding: utf-8 -*-

from odoo import models, fields, api, _


class Partner(models.Model):
    _inherit = "res.partner"
    
    company_id = fields.Many2one(compute=lambda ptn: False, inverse="_inverse_company_id", store=True)
    company_ids = fields.Many2many('res.company', 'res_partner_companies_rel', 'partner_id', 'company_id', 'Companies', default=lambda self: self.env.company)
    can_edit_companies = fields.Boolean(compute='_compute_can_edit_companies')
    
    email_ids = fields.One2many('res.partner.email', 'partner_id', 'Emails', copy=True)
    email = fields.Char(compute='_compute_email', search='_search_email')
    
    division = fields.Selection([('Fuel','Fuel'),('Lubes','Lubes'),('LPG','LPG'),('Bitumen','Bitumen'),('Common','Common')], 'Division', tracking=True)
    segment = fields.Selection([('Bulk','Bulk'),('Retail','Retail'),('eCommerce','eCommerce'),('Mines','Mines')], 'Segment', tracking=True)
    
    partner_details = fields.Html('Partner Details', compute='_compute_partner_details')
    
    is_mm_group = fields.Boolean('Mount Meru Group', help='Is part of Mount Meru group', tracking=True)
    is_intercompany = fields.Boolean('Intercompany Partner', compute='_compute_is_intercompany')
    
    def _compute_is_intercompany(self):
        companies = self.env['res.company'].sudo().search_read([('partner_id', 'in', self.ids + self.mapped('parent_id.id'))], ['partner_id'])
        intercompany_partner_ids = {c['partner_id'][0] for c in companies}
        
        for partner in self:
            partner.is_intercompany = partner.id in intercompany_partner_ids or (partner.parent_id and partner.parent_id.id in intercompany_partner_ids)
    
    def _compute_partner_details(self):
        for ptn in self:
            partner_details = [ptn.name]
            if ptn.street:
                partner_details.append(ptn.street)
            if ptn.street2:
                partner_details.append(ptn.street2)
            
            addr2 = []
            if ptn.city:
                addr2.append(ptn.city)
            if ptn.state_id:
                addr2.append(ptn.state_id.name)
            if ptn.zip:
                addr2.append(ptn.zip)
            if ptn.country_id:
                addr2.append(ptn.country_id.name)
            if addr2:
                partner_details.append(', '.join(addr2))
            
            if not self._context.get('partner_details_show_only_address'):
                phones = []
                if ptn.phone:
                    phones.append(ptn.phone)
                if ptn.mobile:
                    phones.append(ptn.mobile)
                if phones:
                    partner_details.append(_('Phone: ') + ' / '.join(phones))
                
                if ptn.email:
                    partner_details.append(_('Email: %s') % ptn.email)
                
                if ptn.vat:
                    partner_details.append(f'GSTIN: {ptn.vat}')
            
            ptn.partner_details = f"<div>{''.join(['<div>'+pd+'</div>' for pd in partner_details])}</div>"
    
    def init(self):
        super().init()
        
        self._cr.execute("""
            UPDATE ir_model_access
            SET perm_create = FALSE
            WHERE id IN (
                SELECT acc.id
                FROM ir_model_access acc
                INNER JOIN ir_model md ON acc.model_id = md.id AND md.model = 'res.partner'
                WHERE acc.perm_create = TRUE
                AND acc.name != 'res_partner group_partner_manager'
            );
        """)
    
    def _search_email(self, operator, value):
        return [('email_ids.email',operator,value)]
    
    @api.depends('email_ids')
    def _compute_email(self):
        for partner in self:
            partner.email = ', '.join(partner.email_ids.mapped('email'))
    
    def _inverse_company_id(self):
        for partner in self:
            if partner.company_id:
                partner.write({'company_ids': [(4,partner.company_id.id)]})
    
    def _compute_can_edit_companies(self):
        user_is_admin = self.env.user.has_group('base.group_system')
        for partner in self:
            partner.can_edit_companies = user_is_admin
    
    @api.model
    def name_search(self, name='', args=None, operator='ilike', limit=100):
        args = self._change_dynamic_domain(args)
        return super().name_search(name=name, args=args, operator=operator, limit=limit)
    
    @api.model
    @api.readonly
    def web_search_read(self, domain, specification, offset=0, limit=None, order=None, count_limit=None):
        domain = self._change_dynamic_domain(domain)
        return super().web_search_read(domain, specification, offset=offset, limit=limit, order=order, count_limit=count_limit)
    
    @api.model
    @api.readonly
    def web_read_group(self, domain, fields, groupby, limit=None, offset=0, orderby=False, lazy=True):
        domain = self._change_dynamic_domain(domain)
        return super().web_read_group(domain, fields, groupby, limit=limit, offset=offset, orderby=orderby, lazy=lazy)
    
    @api.model
    def read_group(self, domain, fields, groupby, offset=0, limit=None, orderby=False, lazy=True):
        domain = self._change_dynamic_domain(domain)
        return super().read_group(domain, fields, groupby, offset=offset, limit=limit, orderby=orderby, lazy=lazy)
    
    def _change_dynamic_domain(self, pre_domain=None):
        if pre_domain:
            for domain_cell in pre_domain:
                if isinstance(domain_cell, (list, tuple)):
                    if domain_cell[0] == 'company_id':
                        domain_cell[0] = 'company_ids'
        return pre_domain
    

class PartnerEmail(models.Model):
    _name = "res.partner.email"
    _description = "Contact Email"
    _rec_name = 'email'
    
    partner_id = fields.Many2one('res.partner', 'Contact', required=True, index=True, ondelete='cascade')
    email = fields.Char('Email', required=True)
    
    def init(self):
        super().init()
        
        self._cr.execute('SELECT 1 FROM res_partner_email LIMIT 1;')
        if not self._cr.fetchone():
            self._cr.execute('SELECT id, email FROM res_partner WHERE email IS NOT NULL;')
            emails_to_create = []
             
            for partner_id, email in self._cr.fetchall():
                emails_to_create.append({
                    'partner_id': partner_id,
                    'email': email,
                })
             
            self.env['res.partner.email'].sudo().create(emails_to_create)
    