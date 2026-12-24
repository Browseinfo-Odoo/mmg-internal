# -*- coding: utf-8 -*-

from odoo import models, fields, _
from odoo.tools import formatLang, format_date, DEFAULT_SERVER_DATE_FORMAT

from datetime import datetime


class PartnerLedgerReportData(models.AbstractModel):
    _name = 'partner.ledger.report.data'
    _description = 'Customer Statement Report Data'
    
    def get_partner_ledger_data(self, partner, report_context):
        columns_data = self._get_data_columns(report_context)
        
        report_data = []; totals = []; open_balance_data = []
        
        all_jnl_items = self._get_partner_journal_items(partner, report_context)
        
        from_date_str = report_context.get('filters', {}).get('from_date')
        if from_date_str:
            from_date = datetime.strptime(from_date_str, DEFAULT_SERVER_DATE_FORMAT).date()
            open_balance_jnl_items = all_jnl_items.filtered(lambda item: item.date < from_date)
            self._compute_open_balance_data(open_balance_jnl_items, columns_data, open_balance_data, report_context)
            jnl_items = all_jnl_items - open_balance_jnl_items
        else:
            jnl_items = all_jnl_items
        
        for entry_item in jnl_items:
            self._compute_body_data(entry_item, columns_data, report_data, report_context)
        
        for column_data in columns_data:
            total_value = column_data.get('total_value')
            if total_value and callable(total_value):
                total_value = total_value(all_jnl_items, report_context)
            
            totals.append({
                'value': total_value,
                'column_data': column_data,
            })
        
        return columns_data, open_balance_data, report_data, totals
    
    def _compute_open_balance_data(self, open_balance_jnl_items, columns_data, open_balance_data, report_context):
        if open_balance_jnl_items:
            for column_data in columns_data:
                open_balance_value = column_data.get('open_balance')
                if open_balance_value and callable(open_balance_value):
                    open_balance_value = open_balance_value(open_balance_jnl_items, report_context)
                open_balance_data.append({
                    'value': open_balance_value,
                    'column_data': column_data,
                })
    
    def _compute_body_data(self, entry_item, columns_data, report_data, report_context):
        entry_data = []
        
        for column_data in columns_data:
            value = column_data.get('value')
            if value and callable(value):
                value = value(entry_item, report_context)
            
            entry_data.append({
                'value': value,
                'column_data': column_data,
                'entry_item': entry_item,
            })
        
        report_data.append(entry_data)
    
    def _get_partner_journal_items(self, partner, report_context):
        return self.env['account.move.line'].sudo().search(self._get_partner_journal_items_domain(partner, report_context), order='date, id')
    
    def _get_partner_journal_items_domain(self, partner, report_context):
        filter_post = report_context.get('filters', {}).get('filter_post')
        state_filter_operation = '='
        if filter_post == 'unposted':
            state_filter = 'draft'
        elif filter_post == 'all':
            state_filter = ('draft', 'posted')
            state_filter_operation = 'in'
        else:
            state_filter = 'posted'
        
        return [
            ('company_id', '=', self.env.company.id),
            (report_context.get('filters', {}).get('to_date') and ('date','<=',report_context['filters']['to_date']) or (1,'=',1)),
            ('partner_id', '=', partner.id),
            ('parent_state', state_filter_operation, state_filter),
            ('display_type', 'not in', ('line_section', 'line_note')),
            '|',
            '&', ('account_id.non_trade', '=', False), ('account_id.account_type', '=', 'asset_receivable'),
            '&', ('account_id.non_trade', '=', False), ('account_id.account_type', '=', 'liability_payable'),
            '!', '&', '&', ('credit', '=', 0), ('debit', '=', 0), ('amount_currency', '!=', 0)
        ]
    
    def _get_data_columns(self, report_context):
        return [
            {
                'header': lambda partner, rc: _('%s Statement | Date/Time: %s') % (partner.name, fields.Datetime.now().strftime("%d-%m-%Y %H:%M")),
                'value': lambda entry_item, rc: f"{entry_item.move_id.display_name} {entry_item.name}" if entry_item.name and entry_item.name != entry_item.move_id.name else entry_item.display_name or entry_item.move_id.display_name,
                'open_balance': _('Opening Balance'),
                'header_style_xslx': report_context.get('styles',{}).get('bold'),
            },
            {
                'header': _('Journal'),
                'value': lambda entry_item, rc: entry_item.move_id.journal_id.code,
                'header_style_xslx': report_context.get('styles',{}).get('bold'),
            },
            {
                'header': _('Account'),
                'value': lambda entry_item, rc: entry_item.account_id.code,
                'header_style_xslx': report_context.get('styles',{}).get('bold'),
            },
            {
                'header': _('Invoice Date'),
                'value': lambda entry_item, rc: format_date(self.env, entry_item.move_id.invoice_date or entry_item.move_id.date or fields.Date.today()),
                'open_balance': lambda jnl_items, rc: rc.get('filters', {}).get('from_date') and format_date(self.env, datetime.strptime(rc['filters']['from_date'], DEFAULT_SERVER_DATE_FORMAT).date()),
                'header_style_xslx': report_context.get('styles',{}).get('bold'),
            },
            {
                'header': _('Due Date'),
                'value': lambda entry_item, rc: entry_item.date_maturity and format_date(self.env, entry_item.date_maturity),
                'header_style_xslx': report_context.get('styles',{}).get('bold'),
            },
            {
                'header': _('Matching'),
                'value': lambda entry_item, rc: entry_item.full_reconcile_id.id,
                'header_style_xslx': report_context.get('styles',{}).get('bold'),
            },
            {
                'header': _('Debit'),
                'value': lambda entry_item, rc: entry_item.debit,
                'total_value': lambda entries, rc: sum(entries.mapped('debit')),
                'open_balance': lambda jnl_items, rc: sum(jnl_items.mapped('debit')),
                'header_style_xslx': report_context.get('styles',{}).get('bold'),
                'value_style_xslx': report_context.get('styles',{}).get('currency'),
                'total_style_xslx': report_context.get('styles',{}).get('currency_bold'),
                'open_balance_style_xslx': report_context.get('styles',{}).get('currency'),
            },
            {
                'header': _('Credit'),
                'value': lambda entry_item, rc: entry_item.credit,
                'total_value': lambda entries, rc: sum(entries.mapped('credit')),
                'open_balance': lambda jnl_items, rc: sum(jnl_items.mapped('credit')),
                'header_style_xslx': report_context.get('styles',{}).get('bold'),
                'value_style_xslx': report_context.get('styles',{}).get('currency'),
                'total_style_xslx': report_context.get('styles',{}).get('currency_bold'),
                'open_balance_style_xslx': report_context.get('styles',{}).get('currency'),
            },
            {
                'header': _('Amount Currency'),
                'value': lambda entry_item, rc: entry_item.currency_id != entry_item.company_id.currency_id and formatLang(self.env, entry_item.amount_currency, currency_obj=entry_item.currency_id),
                'header_style_xslx': report_context.get('styles',{}).get('bold'),
            },
            {
                'header': _('Balance'),
                'value': self._calculate_balance,
                'total_value': lambda entries, rc: rc.get('balance', 0.0),
                'open_balance': self._calculate_open_balance,
                'header_style_xslx': report_context.get('styles',{}).get('bold'),
                'value_style_xslx': report_context.get('styles',{}).get('currency'),
                'total_style_xslx': report_context.get('styles',{}).get('currency_bold'),
                'open_balance_style_xslx': report_context.get('styles',{}).get('currency'),
            },
        ]
    
    def _calculate_open_balance(self, jnl_items, report_context):
        open_balance = sum(jnl_items.mapped('debit')) - sum(jnl_items.mapped('credit'))
        report_context['balance'] = open_balance
        return open_balance
    
    def _calculate_balance(self, entry_item, report_context):
        current_balance = report_context.get('balance', 0.0)
        amount = entry_item.debit - entry_item.credit
        new_balance = current_balance + amount
        report_context['balance'] = new_balance
        return new_balance
    

class PartnerLedgerXLSXReport(models.AbstractModel):
    _name = 'report.ai_customer_statement.report_partner_ledger_xlsx'
    _inherit = ['partner.ledger.report.data', 'report.report_xlsx.abstract']
    _description = 'Customer Statement XLSX Report'
    
    def generate_xlsx_report(self, workbook, data, partners):
        report_context = data or {}
        report_context.update(self._get_report_context(workbook, partners))
        
        for partner in partners.sorted('name'):
            report_context['partner'] = partner
            
            sheet = workbook.add_worksheet(_('%s Statement') % partner.name)
            
            row = self._generate_sheet_headers(0, sheet, partner, report_context)
            
            columns_data, open_balance_data, ledger_data, totals_data = self.get_partner_ledger_data(partner, report_context)
            
            # ---- headers ----
            for col, column_data in enumerate(columns_data):
                header_value = column_data.get('header')
                if header_value:
                    if callable(header_value):
                        header_value = header_value(partner, report_context)
                    
                    header_style_xslx = column_data.get('header_style_xslx')
                    if header_style_xslx and callable(header_style_xslx):
                        header_style_xslx = header_style_xslx(header_value, report_context)
                    sheet.write(row, col, header_value, header_style_xslx)
            
            row += 1
            
            if open_balance_data:
                for col, col_open_balance_data in enumerate(open_balance_data):
                    data_value = col_open_balance_data['value']
                    
                    if data_value:
                        column_data = col_open_balance_data['column_data']
                        open_balance_style_xslx = column_data.get('open_balance_style_xslx')
                        
                        if open_balance_style_xslx and callable(open_balance_style_xslx):
                            open_balance_style_xslx = open_balance_style_xslx(data_value, report_context)
                        
                        sheet.write(row, col, data_value, open_balance_style_xslx)
                row += 1
            
            # ---- body ----
            for row_ledger_data in ledger_data:
                for col, col_ledger_data in enumerate(row_ledger_data):
                    if col_ledger_data:
                        data_value = col_ledger_data['value']
                        
                        if data_value:
                            column_data = col_ledger_data['column_data']
                            value_style_xslx = column_data.get('value_style_xslx')
                            
                            if value_style_xslx and callable(value_style_xslx):
                                value_style_xslx = value_style_xslx(data_value, report_context)
                            
                            sheet.write(row, col, data_value, value_style_xslx)
                
                row += 1
            
            # ---- totals ----
            any_totals = False
            for col, total_data in enumerate(totals_data):
                total_value = total_data.get('value')
                
                if total_value or total_value == 0.0:
                    if callable(total_value):
                        total_value = total_value(partner, report_context)
                    
                    total_style_xslx = column_data.get('total_style_xslx')
                    if total_style_xslx and callable(total_style_xslx):
                        total_style_xslx = header_style_xslx(total_value, report_context)
                    sheet.write(row, col, total_value, total_style_xslx)
                    
                    any_totals = True
            
            if any_totals:
                row += 1
            
            self._generate_sheet_footer(row, sheet, partner, report_context)
        
        return sheet
    
    def _get_report_context(self, workbook, partners):
        return {
            'report_type': 'xlsx',
            'styles': {
                'bold': workbook.add_format({'bold': True}),
                'currency': workbook.add_format({'num_format': '#,##0.00'}),
                'currency_neg_red': workbook.add_format({'num_format': '#,##0.00_);[Red](#,##0.00)'}),
                'currency_bold': workbook.add_format({'bold': True, 'num_format': '#,##0.00'}),
                'numeric': workbook.add_format({'num_format': '0.00'}),
            }
        }
    
    def _generate_sheet_headers(self, row, sheet, partner, report_context):
        return row
    
    def _generate_sheet_footer(self, row, sheet, partner, report_context):
        sheet.autofit()
    