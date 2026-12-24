import base64
import io
import json
from collections import OrderedDict, defaultdict
from urllib.parse import urlencode

from odoo import _, api, fields, models
from odoo.exceptions import UserError

try:
    import xlsxwriter
except ImportError:
    xlsxwriter = None


class BudgetReportWizard(models.TransientModel):
    _name = 'budget.report.wizard'
    _description = 'Horizontal Budget Report Wizard'

    name = fields.Char(default='Budget Report')
    date_from = fields.Date(
        string='Date From',
        required=True,
        default=lambda self: fields.Date.today().replace(month=1, day=1),
    )
    date_to = fields.Date(
        string='Date To',
        required=True,
        default=fields.Date.today,
    )
    report_type = fields.Selection([
        ('pnl', 'Profit & Loss'),
        ('bs', 'Balance Sheet'),
    ], string='Report Type', required=True, default='pnl')
    plan_ids = fields.Many2many(
        'account.analytic.plan',
        'budget_report_plan_rel',
        'wizard_id', 'plan_id',
        string='Analytic Plans',
        required=True,
        help='Select one or more plans. Each plan becomes a Division in the report.',
    )
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        default=lambda self: self.env.company,
        required=True,
    )
    report_data = fields.Html(string='Report Preview', sanitize=False)
    excel_file = fields.Binary(string='Excel File')
    excel_filename = fields.Char(string='Excel Filename')

    # -- P&L line definitions --------------------------------------------------

    def _get_pnl_line_defs(self):
        return [
            ('sales', 'Sales', ['income'], -1, False, None),
            ('other_income', 'Other Direct Income', ['income_other'], -1, False, None),
            ('total_revenue', 'Total Revenue (a)', [], 0, True, ['sales', 'other_income']),
            ('cost_of_sales', 'Less Costs of Revenue', ['expense_direct_cost'], 1, False, None),
            ('gross_profit', 'Gross Profit', [], 0, True, ['total_revenue', 'cost_of_sales']),
            ('operating_expenses', 'Less Operating Expenses', ['expense'], 1, False, None),
            ('total_operating_expenses', 'Total Less Operating Expenses', [], 0, True, ['operating_expenses']),
            ('operating_income', 'Net Profit', [], 0, True, ['gross_profit', 'total_operating_expenses']),
            ('depreciation', 'Depreciation', ['expense_depreciation'], 1, False, None),
            ('other_income_expense', 'Plus Other Income', ['income_other'], -1, False, None),
            ('net_profit', 'Net Profit', [], 0, True, ['operating_income', 'depreciation', 'other_income_expense']),
        ]

    def _get_bs_line_defs(self):
        return [
            ('cash', 'Bank and Cash Accounts', ['asset_cash'], 1, False, None),
            ('receivable', 'Receivables', ['asset_receivable'], 1, False, None),
            ('current_assets', 'Current Assets', ['asset_current'], 1, False, None),
            ('prepayments', 'Prepayments', ['asset_prepayments'], 1, False, None),
            ('total_current_assets', 'Total Current Assets', [], 0, True, ['cash', 'receivable', 'current_assets', 'prepayments']),
            ('fixed_assets', 'Fixed Assets', ['asset_fixed'], 1, False, None),
            ('non_current_assets', 'Non-current Assets', ['asset_non_current'], 1, False, None),
            ('total_assets', 'TOTAL ASSETS', [], 0, True, ['total_current_assets', 'fixed_assets', 'non_current_assets']),
            ('payable', 'Payables', ['liability_payable'], -1, False, None),
            ('current_liabilities', 'Current Liabilities', ['liability_current'], -1, False, None),
            ('total_current_liabilities', 'Total Current Liabilities', [], 0, True, ['payable', 'current_liabilities']),
            ('non_current_liabilities', 'Non-current Liabilities', ['liability_non_current'], -1, False, None),
            ('total_liabilities', 'TOTAL LIABILITIES', [], 0, True, ['total_current_liabilities', 'non_current_liabilities']),
            ('equity', 'Equity', ['equity'], -1, False, None),
            ('unallocated', 'Current Year Unallocated Earnings', ['equity_unaffected'], -1, False, None),
            ('total_equity', 'TOTAL EQUITY', [], 0, True, ['equity', 'unallocated']),
            ('total_liabilities_equity', 'TOTAL LIABILITIES + EQUITY', [], 0, True, ['total_liabilities', 'total_equity']),
        ]

    # -- Hierarchy helpers -----------------------------------------------------

    def _get_hierarchy(self):
        """Build 3-layer hierarchy from multiple plans.
        Each selected plan = a Division.
        Returns: OrderedDict { plan: OrderedDict { entity_account: recordset of sub_accounts } }
        """
        plans = self.plan_ids
        if not plans:
            raise UserError(_('Please select at least one Analytic Plan.'))

        hierarchy = OrderedDict()
        for plan in plans.sorted('name'):
            entities = self.env['account.analytic.account'].search([
                ('plan_id', '=', plan.id),
                ('account_role', '=', 'parent'),
            ], order='name')

            if not entities:
                continue

            entity_dict = OrderedDict()
            for entity in entities:
                products = entity.sub_account_ids.sorted('name')
                entity_dict[entity] = products if products else self.env['account.analytic.account']
            hierarchy[plan] = entity_dict

        if not hierarchy:
            raise UserError(_('No parent analytic accounts found for the selected plans.'))

        return hierarchy

    def _get_all_leaf_accounts(self, hierarchy):
        accounts = self.env['account.analytic.account']
        for div_plan, entities in hierarchy.items():
            for entity, products in entities.items():
                if products:
                    accounts |= products
                else:
                    accounts |= entity
        return accounts

    # -- Data fetching ---------------------------------------------------------

    def _fetch_balances(self, hierarchy, line_defs):
        all_accounts = self._get_all_leaf_accounts(hierarchy)
        if not all_accounts:
            return {}

        all_account_types = set()
        for key, label, account_types, sign, is_total, formula in line_defs:
            all_account_types.update(account_types)
        if not all_account_types:
            return {}

        result = defaultdict(lambda: defaultdict(float))
        account_ids_set = set(all_accounts.ids)

        move_lines = self.env['account.move.line'].sudo().search([
            ('date', '>=', self.date_from),
            ('date', '<=', self.date_to),
            ('company_id', '=', self.company_id.id),
            ('parent_state', '=', 'posted'),
            ('account_id.account_type', 'in', list(all_account_types)),
            ('analytic_distribution', '!=', False),
        ])

        for ml in move_lines:
            account_type = ml.account_id.account_type
            distribution = ml.analytic_distribution or {}
            balance = ml.balance

            for key_str, percentage in distribution.items():
                try:
                    aa_ids_in_key = [int(x) for x in key_str.split(',')]
                except (ValueError, AttributeError):
                    continue
                for aa_id in aa_ids_in_key:
                    if aa_id in account_ids_set:
                        result[account_type][aa_id] += balance * (percentage / 100.0)

        return result

    def _compute_report_data(self, hierarchy, line_defs, balances):
        data = OrderedDict()
        all_accounts = self._get_all_leaf_accounts(hierarchy)

        for key, label, account_types, sign, is_total, formula in line_defs:
            data[key] = {}
            if is_total:
                for acc in all_accounts:
                    total = sum(data.get(ref, {}).get(acc.id, 0.0) for ref in formula)
                    data[key][acc.id] = total
            else:
                for acc in all_accounts:
                    val = sum(
                        balances.get(at, {}).get(acc.id, 0.0) * sign
                        for at in account_types
                    )
                    data[key][acc.id] = val

        for key in list(data.keys()):
            for div_plan, entities in hierarchy.items():
                div_total = 0.0
                for entity, products in entities.items():
                    if products:
                        entity_total = sum(data[key].get(p.id, 0.0) for p in products)
                    else:
                        entity_total = data[key].get(entity.id, 0.0)
                    data[key][f'entity_{entity.id}'] = entity_total
                    div_total += entity_total
                data[key][f'div_{div_plan.id}'] = div_total

        return data

    # -- Drill-down helpers ----------------------------------------------------

    # -- Actions ---------------------------------------------------------------

    def action_generate_report(self):
        self.ensure_one()
        line_defs = self._get_pnl_line_defs() if self.report_type == 'pnl' else self._get_bs_line_defs()
        hierarchy = self._get_hierarchy()
        balances = self._fetch_balances(hierarchy, line_defs)
        data = self._compute_report_data(hierarchy, line_defs, balances)
        html = self._render_html(hierarchy, line_defs, data)
        self.report_data = html

        return {
            'type': 'ir.actions.act_window',
            'res_model': 'budget.report.wizard',
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
            'context': {'form_view_ref': 'ai_budget_report_horizontal.budget_report_wizard_view_form_result'},
        }

    def action_export_excel(self):
        self.ensure_one()
        if not xlsxwriter:
            raise UserError(_('xlsxwriter Python library is required.'))

        line_defs = self._get_pnl_line_defs() if self.report_type == 'pnl' else self._get_bs_line_defs()
        hierarchy = self._get_hierarchy()
        balances = self._fetch_balances(hierarchy, line_defs)
        data = self._compute_report_data(hierarchy, line_defs, balances)
        excel_data = self._generate_excel(hierarchy, line_defs, data)

        report_label = 'P&L' if self.report_type == 'pnl' else 'Balance Sheet'
        filename = f'{self.company_id.name} - Entity wise {report_label} - {self.date_from} to {self.date_to}.xlsx'
        self.excel_file = base64.b64encode(excel_data)
        self.excel_filename = filename

        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content?model=budget.report.wizard&id={self.id}&field=excel_file&filename_field=excel_filename&download=true',
            'target': 'new',
        }

    def action_back(self):
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'budget.report.wizard',
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
            'context': {'form_view_ref': 'ai_budget_report_horizontal.budget_report_wizard_view_form'},
        }

    # -- HTML rendering --------------------------------------------------------

    def _format_number(self, value):
        if not value:
            return '-'
        return f'{value:,.0f}'

    def _make_drilldown_link(self, value, account_ids, account_types):
        """Create a clickable link that opens analytic entries."""
        if not value or not account_types:
            return self._format_number(value)
        formatted = self._format_number(value)
        params = urlencode({
            'wizard_id': self.id,
            'account_ids': json.dumps(account_ids),
            'account_types': json.dumps(account_types),
        })
        url = f'/budget_report/drilldown?{params}'
        return (
            f'<a href="{url}" class="o_budget_report_horizontal_drilldown" target="_blank"'
            f'>{formatted}</a>'
        )

    def _render_html(self, hierarchy, line_defs, data):
        report_label = 'Profit & Loss Account' if self.report_type == 'pnl' else 'Balance Sheet'
        period_label = f'YTD {self.date_to.year}' if self.date_from.month == 1 and self.date_from.day == 1 else f'{self.date_from} to {self.date_to}'

        html = f'''
        <div class="o_budget_report_horizontal_container">
            <h3>{self.company_id.name}</h3>
            <h4>Entity wise {report_label} - {period_label}</h4>
            <div class="table-responsive">
            <table class="o_budget_report_horizontal_table">
        '''

        # -- Header Row 1: Division names (plans) --
        html += '<thead>'
        html += '<tr class="o_budget_report_horizontal_header_division">'
        html += '<th class="o_budget_report_horizontal_row_label" rowspan="3">Account</th>'

        for div_plan, entities in hierarchy.items():
            colspan = 0
            for entity, products in entities.items():
                colspan += max(len(products), 1)
            colspan += 1
            html += f'<th colspan="{colspan}" class="o_budget_report_horizontal_division_header">{div_plan.name}</th>'
        html += '</tr>'

        # -- Header Row 2: Entity names --
        html += '<tr class="o_budget_report_horizontal_header_entity">'
        for div_plan, entities in hierarchy.items():
            for entity, products in entities.items():
                colspan = max(len(products), 1)
                html += f'<th colspan="{colspan}" class="o_budget_report_horizontal_entity_header">{entity.name}</th>'
            html += f'<th class="o_budget_report_horizontal_total_header">{div_plan.name} Total</th>'
        html += '</tr>'

        # -- Header Row 3: Product names --
        html += '<tr class="o_budget_report_horizontal_header_product">'
        for div_plan, entities in hierarchy.items():
            for entity, products in entities.items():
                if products:
                    for product in products:
                        html += f'<th class="o_budget_report_horizontal_product_header">{product.name}</th>'
                else:
                    html += f'<th class="o_budget_report_horizontal_product_header">Total</th>'
            html += '<th class="o_budget_report_horizontal_product_header o_budget_report_horizontal_total_col"></th>'
        html += '</tr>'
        html += '</thead>'

        # -- Data rows --
        html += '<tbody>'
        for key, label, account_types, sign, is_total, formula in line_defs:
            row_class = 'o_budget_report_horizontal_total_row' if is_total else 'o_budget_report_horizontal_data_row'
            html += f'<tr class="{row_class}">'
            html += f'<td class="o_budget_report_horizontal_row_label">{label}</td>'

            # Collect account_types for drill-down (for totals, gather from children)
            if is_total and formula:
                drill_types = []
                for ref in formula:
                    for k2, l2, at2, s2, t2, f2 in line_defs:
                        if k2 == ref and at2:
                            drill_types.extend(at2)
                drill_types = list(set(drill_types))
            else:
                drill_types = account_types

            for div_plan, entities in hierarchy.items():
                for entity, products in entities.items():
                    if products:
                        for product in products:
                            val = data.get(key, {}).get(product.id, 0.0)
                            link = self._make_drilldown_link(val, [product.id], drill_types)
                            html += f'<td class="o_budget_report_horizontal_number_cell">{link}</td>'
                    else:
                        val = data.get(key, {}).get(entity.id, 0.0)
                        link = self._make_drilldown_link(val, [entity.id], drill_types)
                        html += f'<td class="o_budget_report_horizontal_number_cell">{link}</td>'
                # Division total — drill-down shows all leaf accounts in this division
                div_total = data.get(key, {}).get(f'div_{div_plan.id}', 0.0)
                div_leaf_ids = []
                for entity, products in entities.items():
                    if products:
                        div_leaf_ids.extend(products.ids)
                    else:
                        div_leaf_ids.append(entity.id)
                link = self._make_drilldown_link(div_total, div_leaf_ids, drill_types)
                html += f'<td class="o_budget_report_horizontal_number_cell o_budget_report_horizontal_total_col">{link}</td>'
            html += '</tr>'
        html += '</tbody></table></div></div>'

        return html

    # -- Excel generation ------------------------------------------------------

    def _generate_excel(self, hierarchy, line_defs, data):
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        report_label = 'P&L' if self.report_type == 'pnl' else 'Balance Sheet'
        sheet = workbook.add_worksheet(report_label)

        title_fmt = workbook.add_format({'bold': True, 'font_size': 14, 'align': 'left'})
        subtitle_fmt = workbook.add_format({'bold': True, 'font_size': 11, 'align': 'left'})
        div_header_fmt = workbook.add_format({
            'bold': True, 'font_size': 11, 'align': 'center',
            'bg_color': '#4472C4', 'font_color': 'white', 'border': 1, 'text_wrap': True,
        })
        entity_header_fmt = workbook.add_format({
            'bold': True, 'font_size': 10, 'align': 'center',
            'bg_color': '#8DB4E2', 'font_color': 'black', 'border': 1, 'text_wrap': True,
        })
        product_header_fmt = workbook.add_format({
            'bold': True, 'font_size': 9, 'align': 'center', 'bg_color': '#D6E4F0', 'border': 1,
        })
        label_fmt = workbook.add_format({'font_size': 10, 'align': 'left', 'border': 1})
        total_label_fmt = workbook.add_format({
            'bold': True, 'font_size': 10, 'align': 'left', 'border': 1, 'bg_color': '#F2F2F2',
        })
        number_fmt = workbook.add_format({
            'font_size': 10, 'align': 'right', 'num_format': '#,##0', 'border': 1,
        })
        total_number_fmt = workbook.add_format({
            'bold': True, 'font_size': 10, 'align': 'right',
            'num_format': '#,##0', 'border': 1, 'bg_color': '#F2F2F2',
        })
        total_col_fmt = workbook.add_format({
            'bold': True, 'font_size': 10, 'align': 'right',
            'num_format': '#,##0', 'border': 1, 'bg_color': '#E2EFDA',
        })
        total_col_total_fmt = workbook.add_format({
            'bold': True, 'font_size': 10, 'align': 'right',
            'num_format': '#,##0', 'border': 1, 'bg_color': '#C6EFCE',
        })

        period_label = f'YTD {self.date_to.year}' if self.date_from.month == 1 and self.date_from.day == 1 else f'{self.date_from} to {self.date_to}'
        full_report_label = 'Profit & Loss Account' if self.report_type == 'pnl' else 'Balance Sheet'

        sheet.write(0, 0, self.company_id.name, title_fmt)
        sheet.write(1, 0, f'Entity wise {full_report_label} - {period_label}', subtitle_fmt)

        start_row = 3
        col = 1
        div_col_ranges = []

        for div_plan, entities in hierarchy.items():
            div_start_col = col
            for entity, products in entities.items():
                col += max(len(products), 1)
            div_col_ranges.append((div_start_col, col, div_plan))
            col += 1

        total_cols = col

        # Header Row 1
        sheet.write(start_row, 0, 'Division', div_header_fmt)
        for div_start, div_end, div_plan in div_col_ranges:
            if div_start < div_end:
                sheet.merge_range(start_row, div_start, start_row, div_end, div_plan.name, div_header_fmt)
            else:
                sheet.write(start_row, div_start, div_plan.name, div_header_fmt)

        # Header Row 2
        sheet.write(start_row + 1, 0, 'Entity', entity_header_fmt)
        col = 1
        for div_plan, entities in hierarchy.items():
            for entity, products in entities.items():
                num_cols = max(len(products), 1)
                if num_cols > 1:
                    sheet.merge_range(start_row + 1, col, start_row + 1, col + num_cols - 1, entity.name, entity_header_fmt)
                else:
                    sheet.write(start_row + 1, col, entity.name, entity_header_fmt)
                col += num_cols
            sheet.write(start_row + 1, col, f'{div_plan.name} Total', entity_header_fmt)
            col += 1

        # Header Row 3
        sheet.write(start_row + 2, 0, 'Product', product_header_fmt)
        col = 1
        for div_plan, entities in hierarchy.items():
            for entity, products in entities.items():
                if products:
                    for product in products:
                        sheet.write(start_row + 2, col, product.name, product_header_fmt)
                        col += 1
                else:
                    sheet.write(start_row + 2, col, 'Total', product_header_fmt)
                    col += 1
            sheet.write(start_row + 2, col, '', product_header_fmt)
            col += 1

        # Data rows
        data_start_row = start_row + 3
        for row_idx, (key, label, account_types, sign, is_total, formula) in enumerate(line_defs):
            row = data_start_row + row_idx
            sheet.write(row, 0, label, total_label_fmt if is_total else label_fmt)

            col = 1
            for div_plan, entities in hierarchy.items():
                for entity, products in entities.items():
                    if products:
                        for product in products:
                            val = data.get(key, {}).get(product.id, 0.0)
                            sheet.write(row, col, val, total_number_fmt if is_total else number_fmt)
                            col += 1
                    else:
                        val = data.get(key, {}).get(entity.id, 0.0)
                        sheet.write(row, col, val, total_number_fmt if is_total else number_fmt)
                        col += 1
                div_total = data.get(key, {}).get(f'div_{div_plan.id}', 0.0)
                sheet.write(row, col, div_total, total_col_total_fmt if is_total else total_col_fmt)
                col += 1

        sheet.set_column(0, 0, 30)
        sheet.set_column(1, total_cols, 14)

        workbook.close()
        return output.getvalue()
