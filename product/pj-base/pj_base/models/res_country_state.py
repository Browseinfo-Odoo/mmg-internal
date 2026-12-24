# -*- coding: utf-8 -*-

from odoo import models


class CountryState(models.Model):
    _inherit = 'res.country.state'
    
    def create_without_code(self, vals):
        if vals.get('name') and vals.get('country_id'):
            wds = vals.get('name').split()
            code = ''.join([s[0] for s in wds])
            
            if len(code) == 1:
                code = vals.get('name')[:2].upper()
                char_idx = 2
            else:
                char_idx = 1
            
            while True:
                if not self.search([('code','=',code),('country_id','=',vals['country_id'])]):
                    break
                code += wds[-1][char_idx].upper()
                char_idx += 1
            
            vals['code'] = code
        
        return self.create(vals)
    