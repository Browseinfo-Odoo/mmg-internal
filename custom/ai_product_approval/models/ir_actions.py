# -*- coding: utf-8 -*-

from odoo import models


class IrActionsActWindow(models.Model):
    _inherit = 'ir.actions.act_window'
    
    def _get_action_dict(self):
        result = super()._get_action_dict()
        
        if result.get('res_model') in ('product.product', 'product.template') and "'show_draft_products'" not in result.get('context', ''):
            idx = -1
            
            if not result.get('context'): 
                result['context'] = '{}'
            else:
                for cc in result['context'][:idx][::-1]:
                    if cc in (' ', ',', '\n'):
                        idx -= 1
                    else:
                        break
            
            if result['context'] != '{}':
                result['context'] = result['context'][:idx] + ", 'show_draft_products': True}"
            else:
                result['context'] = "{'show_draft_products': True}"
            
        return result
    