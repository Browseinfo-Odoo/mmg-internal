# -*- coding: utf-8 -*-

from odoo import models, api, _
from odoo.exceptions import UserError


class AnalyticMixin(models.AbstractModel):
    _inherit = 'analytic.mixin'

    @api.constrains('analytic_distribution')
    def _check_analytic_distribution(self):
        ana_accs_env = self.env['account.analytic.account']
        
        for record in self:
            if record.analytic_distribution:
                invalid_plans = []
                plan_sum = {}
                
                for ana_ids, perc in record.analytic_distribution.items():
                    for ana_id in ana_ids.split(','):
                        plan = ana_accs_env.browse(int(ana_id)).plan_id
                        
                        if plan not in plan_sum:
                            plan_sum[plan] = perc
                        else:
                            plan_sum[plan] += perc
                
                for plan, total_perc in plan_sum.items():
                    if total_perc > 100.0:
                        invalid_plans.append((plan, total_perc))
                
                if invalid_plans:
                    raise UserError(_("The analytic distribution on '%s' has the following analytic plans surpassing 100%%: %s") % (record.display_name, ', '.join([f'{ip[0].display_name} {ip[1]:g}%' for ip in invalid_plans])))
    