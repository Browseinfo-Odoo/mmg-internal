import json
from odoo import http
from odoo.http import request


class BudgetReportDrilldown(http.Controller):

    @http.route('/budget_report/drilldown', type='http', auth='user')
    def drilldown(self, wizard_id=None, account_ids=None, account_types=None, **kw):
        """Redirect to analytic lines filtered by account and type."""
        try:
            wizard = request.env['budget.report.wizard'].browse(int(wizard_id))
            if not wizard.exists():
                return request.redirect('/odoo')

            aa_ids = json.loads(account_ids or '[]')
            acc_types = json.loads(account_types or '[]')
        except (json.JSONDecodeError, ValueError, TypeError):
            return request.redirect('/odoo')

        if not aa_ids:
            return request.redirect('/odoo')

        # Find analytic lines matching the criteria
        accounts = request.env['account.analytic.account'].browse(aa_ids).exists()
        if not accounts:
            return request.redirect('/odoo')

        # Build domain using the plan column names
        plan_account_map = {}
        for acc in accounts:
            col = acc.plan_id._column_name()
            plan_account_map.setdefault(col, []).append(acc.id)

        base_domain = [
            ('date', '>=', wizard.date_from),
            ('date', '<=', wizard.date_to),
            ('company_id', '=', wizard.company_id.id),
        ]

        if acc_types:
            base_domain.append(('general_account_id.account_type', 'in', acc_types))

        # Build plan column filter (OR across different plan columns)
        plan_filters = [(col, 'in', ids) for col, ids in plan_account_map.items()]
        if len(plan_filters) == 1:
            base_domain.append(plan_filters[0])
        elif len(plan_filters) > 1:
            # OR them together
            or_domain = ['|'] * (len(plan_filters) - 1) + plan_filters
            base_domain.extend(or_domain)

        lines = request.env['account.analytic.line'].sudo().search(base_domain)

        # Create a temporary action to display the results
        action = request.env['ir.actions.act_window'].sudo().create({
            'name': 'Analytic Entries - Drilldown',
            'res_model': 'account.analytic.line',
            'view_mode': 'list,form',
            'domain': json.dumps([('id', 'in', lines.ids)]),
            'target': 'current',
        })

        return request.redirect(f'/odoo/action-{action.id}')
