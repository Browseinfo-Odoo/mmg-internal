# -*- coding: utf-8 -*-

from odoo import models


class AgedPartnerBalanceCustomHandler(models.AbstractModel):
    _inherit = 'account.aged.partner.balance.report.handler'
    
    def _custom_line_postprocessor(self, report, options, lines): # copy of base to fix lines bellow
        partner_lines_map = {}
        
        # Sort line dicts by partner
        for line in lines:
            model, model_id = report._get_model_info_from_id(line['id'])
            if model == 'res.partner':
                partner_lines_map[model_id] = line
        
        if partner_lines_map:
            for partner, line_dict in zip(
                    self.env['res.partner'].browse(partner_lines_map),
                    partner_lines_map.values()
            ):
                companies = partner.company_ids.filtered(lambda cmp: cmp in self.env.user.company_ids)  # fix
                line_dict['trust'] = partner.with_company(companies and companies[0] or self.env.company).trust  # fix
        
        return lines
    