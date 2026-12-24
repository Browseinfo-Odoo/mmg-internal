# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError


class PartnerLedgerWizard(models.TransientModel):
    _name = 'partner.ledger.wizard'
    _description = 'Partner Ledger Wizard'
    
    partner_ids = fields.Many2many('res.partner', 'partner_ledger_wizard_partners_rel', 'wizard_id', 'partner_id', 'Partners', required=True, readonly=True)
    filter_post = fields.Selection([('unposted','Unposted'),('posted','Posted'),('all','All')], 'Entries State', default='posted', required=True)
    from_date = fields.Date('From Date')
    to_date = fields.Date('To Date', default=fields.Date.today)
    
    @api.model
    def default_get(self, fields_list):
        ret = super().default_get(fields_list)
        
        if 'partner_ids' in fields_list and not ret.get('partner_ids'):
            active_model = self._context.get('active_model')
            
            if active_model == 'res.partner':
                ret['partner_ids'] = [(6,0,self._context.get('active_ids'))]
        
        return ret
    
    def btn_print_xslx(self):
        self.ensure_one()
        return self.env.ref('ai_customer_statement.partner_ledger_report_xlsx_action').report_action(self.partner_ids, data={'filters': self.read()[0]})
    
    def btn_print_pdf(self):
        pass # TODO
    