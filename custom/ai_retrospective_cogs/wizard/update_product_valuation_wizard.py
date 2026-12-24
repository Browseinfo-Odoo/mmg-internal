# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.tools import DEFAULT_SERVER_DATE_FORMAT

from datetime import timedelta
import ast


class UpdateProductValuationWizard(models.TransientModel):
    _name = 'update.product.valuation.wizard'
    _description = 'Update Product Valuation Wizard'
    
    def _get_default_valuation_date_to(self):
        return fields.Date.today() - timedelta(days=1)
    
    company_id = fields.Many2one('res.company', 'Company', required=True, default=lambda self: self.env.company)
    last_prd_val_date = fields.Date(related='company_id.last_prd_val_date', string='Last Valuation Date')
    valuation_date_to = fields.Date('Valuation Date To', required=True, default=_get_default_valuation_date_to)
    
    def btn_update_product_valuation(self):
        self.ensure_one()
        
        last_prd_val_date = self.last_prd_val_date
        
        self.env['daily.product.valuation'].compute_valuations(self.company_id, self.valuation_date_to)
        
        action = self.env["ir.actions.act_window"]._for_xml_id('ai_retrospective_cogs.daily_product_valuation_action')
        if 'context' in action and isinstance(action['context'], str):
            context = ast.literal_eval(action['context'])
        else:
            context = action.get('context', {})
        
        context['search_default_company_id'] = self.company_id.id
        
        if not last_prd_val_date or (last_prd_val_date + timedelta(days=1) == self.valuation_date_to):
            context['search_default_date'] = self.valuation_date_to.strftime(DEFAULT_SERVER_DATE_FORMAT)
        else:
            context.update({
                'search_default_date_between': 1,
                'date_from': (last_prd_val_date + timedelta(days=1)).strftime(DEFAULT_SERVER_DATE_FORMAT),
                'date_to': self.valuation_date_to.strftime(DEFAULT_SERVER_DATE_FORMAT),
            })
        
        action['context'] = context
        return action
    