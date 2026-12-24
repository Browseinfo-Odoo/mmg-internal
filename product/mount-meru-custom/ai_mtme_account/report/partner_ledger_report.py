# -*- coding: utf-8 -*-

from odoo import models, fields, _
from odoo.tools import formatLang, format_date, DEFAULT_SERVER_DATE_FORMAT

from datetime import datetime


class PartnerLedgerReportData(models.AbstractModel):
    _inherit = 'partner.ledger.report.data'
    
    def _compute_open_balance_data(self, open_balance_jnl_items, columns_data, open_balance_data, report_context):
        ret = super()._compute_open_balance_data(open_balance_jnl_items, columns_data, open_balance_data, report_context)
        
        if 'currencies_totals' not in report_context: report_context['currencies_totals'] = {}
                
        for jnl_item in open_balance_jnl_items:
            currency = jnl_item.currency_id
            if currency not in report_context['currencies_totals']: report_context['currencies_totals'][currency] = []
             
            report_context['currencies_totals'][currency].append({
                'debit': jnl_item.debit and (jnl_item.amount_currency or jnl_item.debit),
                'credit': jnl_item.credit and (jnl_item.amount_currency or jnl_item.credit),
                'fx': currency != jnl_item.company_id.currency_id and jnl_item.move_id.invoice_currency_rate and 1/jnl_item.move_id.invoice_currency_rate or 1.0,
            })
            report_context[f'balance_currency_{currency.id}'] = report_context.get(f'balance_currency_{currency.id}', 0.0) + (jnl_item.debit - jnl_item.credit)
        
        return ret
    
    def _compute_body_data(self, entry_item, columns_data, report_data, report_context):
        entry = entry_item.move_id
         
        if entry.move_type == 'entry':
            super()._compute_body_data(entry_item, columns_data, report_data, report_context)
        
        else:
            for product_line in entry.invoice_line_ids.filtered(lambda aml: aml.display_type == 'product'):
                super()._compute_body_data(product_line, columns_data, report_data, report_context)
                
                for retail_sale in product_line.sale_line_ids.order_id.retail_sale_ids:
                    report_data.append([
                        None, # name
                        None, # invoice date
                        None, # due date
                        {'column_data': {}, 'value': format_date(self.env, retail_sale.date)}, # delivery date
                        None, # source type
                        None, # source numb
                        {'column_data': {}, 'value': _('Retail Sale')},
                        {'column_data': {}, 'value': retail_sale.transaction_ref}, # delivery note
                        None, # truck
                        {'column_data': {}, 'value': retail_sale.vehicle_plate}, # vehicle
                        {'column_data': {}, 'value': retail_sale.warehouse_name or retail_sale.warehouse_code}, # warehouse
                        {'column_data': {}, 'value': retail_sale.product_name or retail_sale.product_code}, # product
                        {'column_data': {'value_style_xslx': report_context.get('styles',{}).get('numeric')}, 'value': retail_sale.qty}, # quantity
                        None, # unit price (rate)
                        None, # debit curr
                        None, # credit curr
                        None, # curr
                        None, # fx rate
                        None, # debit
                        None, # credit
                        None, # balance
                    ])
    
    def _get_data_columns(self, report_context):
        return [
            {
                'header': lambda partner, rc: _('%s | %s') % (partner.name, fields.Datetime.now().strftime("%d-%m-%Y %H:%M")),
                'value': self._compute_entry_name_value,
                'open_balance': _('Opening Balance'),
                'header_style_xslx': report_context.get('styles',{}).get('bold'),
            },
            #===================================================================
            # {
            #     'header': _('Journal'),
            #     'value': lambda entry_item, rc: entry_item.move_id.journal_id.code,
            #     'header_style_xslx': report_context.get('styles',{}).get('bold'),
            # },
            # {
            #     'header': _('Account'),
            #     'value': lambda entry_item, rc: entry_item.account_id.code,
            #     'header_style_xslx': report_context.get('styles',{}).get('bold'),
            # },
            #===================================================================
            {
                'header': _('Invoice Date'),
                'value': lambda entry_item, rc: format_date(self.env, entry_item.move_id.invoice_date or entry_item.move_id.date or fields.Date.today()),
                'open_balance': lambda jnl_items, rc: rc.get('filters', {}).get('from_date') and format_date(self.env, datetime.strptime(rc['filters']['from_date'], DEFAULT_SERVER_DATE_FORMAT).date()),
                'header_style_xslx': report_context.get('styles',{}).get('bold'),
            },
            {
                'header': _('Due Date'),
                'value': lambda entry_item, rc: entry_item.move_id.move_type != 'entry' and format_date(self.env, entry_item.date_maturity or entry_item.move_id.invoice_date_due),
                'header_style_xslx': report_context.get('styles',{}).get('bold'),
            },
            #===================================================================
            # {
            #     'header': _('Matching'),
            #     'value': self._compute_matching_value,
            #     'header_style_xslx': report_context.get('styles',{}).get('bold'),
            # },
            #===================================================================
            {
                'header': _('Delivery Date'),
                'value': self._compute_delivery_date_value,
                'header_style_xslx': report_context.get('styles',{}).get('bold'),
            },
            {
                'header': _('Source Document Type'),
                'value': self._compute_source_doc_type_value,
                'header_style_xslx': report_context.get('styles',{}).get('bold'),
            },
            {
                'header': _('Source Document No.'),
                'value': self._compute_source_doc_code_value,
                'header_style_xslx': report_context.get('styles',{}).get('bold'),
            },
            {
                'header': _('Type'),
                'header_style_xslx': report_context.get('styles',{}).get('bold'),
            },
            {
                'header': _('Delivery Note'),
                'value': self._compute_delivery_note_value,
                'header_style_xslx': report_context.get('styles',{}).get('bold'),
            },
            {
                'header': _('Truck No.'),
                'value': self._compute_truck_code_value,
                'header_style_xslx': report_context.get('styles',{}).get('bold'),
            },
            {
                'header': _('Vehicle'),
                'header_style_xslx': report_context.get('styles',{}).get('bold'),
            },
            {
                'header': _('Warehouse'),
                'value': self._compute_warehouse_value,
                'header_style_xslx': report_context.get('styles',{}).get('bold'),
            },
            {
                'header': _('Product'),
                'value': lambda entry_item, rc: entry_item.product_id.name,
                'header_style_xslx': report_context.get('styles',{}).get('bold'),
            },
            {
                'header': _('Quantity'),
                'value': lambda entry_item, rc: entry_item.product_id and entry_item.quantity,
                'header_style_xslx': report_context.get('styles',{}).get('bold'),
                'value_style_xslx': report_context.get('styles',{}).get('numeric'),
            },
            {
                'header': _('Rate'),
                'value': lambda entry_item, rc: entry_item.product_id and entry_item.price_unit,
                'header_style_xslx': report_context.get('styles',{}).get('bold'),
                'value_style_xslx': report_context.get('styles',{}).get('numeric'),
            },
            {
                'header': _('Debit (Transaction currency value)'),
                'value': self._compute_curr_debit_value,
                'header_style_xslx': report_context.get('styles',{}).get('bold'),
                'value_style_xslx': report_context.get('styles',{}).get('currency'),
            },
            {
                'header': _('Credit (Transaction currency value)'),
                'value': self._compute_curr_credit_value,
                'header_style_xslx': report_context.get('styles',{}).get('bold'),
                'value_style_xslx': report_context.get('styles',{}).get('currency'),
            },
            {
                'header': _('Amount Currency'),
                'value': lambda entry_item, rc: entry_item.currency_id.name,
                'open_balance': lambda jnl_items, rc: self.env.company.currency_id.name,
                'header_style_xslx': report_context.get('styles',{}).get('bold'),
                'value_style_xslx': report_context.get('styles',{}).get('numeric'),
            },
            {
                'header': _('Exch. Rate'),
                'value': lambda entry_item, rc: (entry_item.currency_id != entry_item.company_id.currency_id) and entry_item.move_id.invoice_currency_rate and 1/entry_item.move_id.invoice_currency_rate or 1.0,
                'open_balance': 1.0,
                'header_style_xslx': report_context.get('styles',{}).get('bold'),
                'value_style_xslx': report_context.get('styles',{}).get('numeric'),
                'open_balance_style_xslx': report_context.get('styles',{}).get('numeric'),
            },
            {
                'header': _('Debit (LCY)'),
                'value': self._compute_lcy_debit_value,
                'total_value': lambda entries, rc: rc.get('total_lcy_debit', 0.0), # + rc.get('debit_lcy_open_balance', 0.0)
                'open_balance': self._compute_debit_lcy_open_balance,
                'header_style_xslx': report_context.get('styles',{}).get('bold'),
                'value_style_xslx': report_context.get('styles',{}).get('currency'),
                'total_style_xslx': report_context.get('styles',{}).get('currency_bold'),
                'open_balance_style_xslx': report_context.get('styles',{}).get('currency'),
            },
            {
                'header': _('Credit (LCY)'),
                'value': self._compute_lcy_credit_value,
                'total_value': lambda entries, rc: rc.get('total_lcy_credit', 0.0), # + rc.get('credit_lcy_open_balance', 0.0)
                'open_balance': self._compute_credit_lcy_open_balance,
                'header_style_xslx': report_context.get('styles',{}).get('bold'),
                'value_style_xslx': report_context.get('styles',{}).get('currency'),
                'total_style_xslx': report_context.get('styles',{}).get('currency_bold'),
                'open_balance_style_xslx': report_context.get('styles',{}).get('currency'),
            },
            {
                'header': lambda partner, rc: _('Balance in %s') % self.env.company.currency_id.name,
                'value': lambda entries, rc: rc.get('balance', 0.0),
                'total_value': lambda entries, rc: rc.get('balance', 0.0),
                'open_balance': self._calculate_open_balance,
                'header_style_xslx': report_context.get('styles',{}).get('bold'),
                'value_style_xslx': report_context.get('styles',{}).get('currency'),
                'total_style_xslx': report_context.get('styles',{}).get('currency_bold'),
                'open_balance_style_xslx': report_context.get('styles',{}).get('currency'),
            },
        ]
    
    def _compute_credit_lcy_open_balance(self, jnl_items, report_context):
        credit_lcy_open_balance = sum(jnl_items.mapped('credit'))
        report_context['credit_lcy_open_balance'] = credit_lcy_open_balance
        
        debit_lcy_open_balance = sum(jnl_items.mapped('debit'))
        
        if debit_lcy_open_balance - credit_lcy_open_balance < 0.0:
            return (debit_lcy_open_balance - credit_lcy_open_balance) * -1
    
    def _compute_debit_lcy_open_balance(self, jnl_items, report_context):
        debit_lcy_open_balance = sum(jnl_items.mapped('debit'))
        report_context['debit_lcy_open_balance'] = debit_lcy_open_balance
        
        credit_lcy_open_balance = sum(jnl_items.mapped('credit'))
        
        if debit_lcy_open_balance - credit_lcy_open_balance > 0.0:
            return debit_lcy_open_balance - credit_lcy_open_balance
    
    def _compute_entry_name_value(self, entry_item, report_context):
        entry = entry_item.move_id
        
        if entry.move_type in ('out_invoice', 'out_receipt', 'out_refund'):
            value = (_('Credit Note ') if entry.move_type == 'out_refund' else _('Invoice ')) + (entry.name or '-Draft-')
            
            if entry.move_type == 'out_refund' and entry.reversed_entry_id and entry.reversed_entry_id.state == 'posted':
                value += _(' (refund of %s)' % entry.reversed_entry_id.name)
        
        elif entry.origin_payment_id:
            value = _('Payment %s') % entry.name
            
            if entry.origin_payment_id.invoice_ids:
                value += _(' (payment of %s)') % ', '.join(entry.origin_payment_id.invoice_ids.mapped('name'))
        
        else:
            value = f"{entry_item.move_id.display_name} {entry_item.name}" if entry_item.name and entry_item.name != entry_item.move_id.name else entry_item.display_name or entry_item.move_id.display_name
        
        return value
    
    def _compute_matching_value(self, entry_item, report_context):
        entry = entry_item.move_id
        
        if entry.move_type == 'entry':
            return entry_item.full_reconcile_id.id
        
        domain = self._get_partner_journal_items_domain(report_context['partner'], report_context)
        rec_entry = entry_item.move_id.line_ids.filtered_domain(domain)
        if rec_entry:
            return rec_entry[0].full_reconcile_id.id
    
    def _compute_delivery_date_value(self, entry_item, report_context):
        item_deliveries = entry_item.sale_line_ids.move_ids.picking_id
        if item_deliveries:
            return ', '.join(format_date(self.env, (pick.date_done or pick.scheduled_date)) for pick in item_deliveries if (pick.date_done or pick.scheduled_date))
    
    def _compute_source_doc_type_value(self, entry_item, report_context):
        entry = entry_item.move_id
        
        if (entry.move_type == 'out_refund' and entry.reversed_entry_id):
            value = _('Invoice No')
        elif (entry.move_type == 'in_refund' and entry.reversed_entry_id):
            value = _('Bill No.')
        elif entry_item.sale_line_ids:
            value = _('Sales Order')
        elif entry_item.purchase_order_id:
            value = _('Purchase Order')
        else:
            value = None
        
        return value
    
    def _compute_source_doc_code_value(self, entry_item, report_context):
        entry = entry_item.move_id
        
        if entry.move_type in ('out_refund', 'in_refund') and entry.reversed_entry_id:
            value = entry.reversed_entry_id.name
        elif entry_item.sale_line_ids:
            value = entry_item.sale_line_ids.order_id[0].name
        elif entry_item.purchase_order_id:
            value = entry_item.purchase_order_id.name
        else:
            value = None
        
        return value
    
    def _compute_delivery_note_value(self, entry_item, report_context):
        item_deliveries = entry_item.sale_line_ids.move_ids.picking_id
        if item_deliveries:
            return ', '.join(item_deliveries.mapped('name'))
    
    def _compute_truck_code_value(self, entry_item, report_context):
        item_deliveries = entry_item.sale_line_ids.move_ids.picking_id
        if item_deliveries and hasattr(item_deliveries, 'x_studio_vehicle_no'):
            return ', '.join(vehicle_code for vehicle_code in item_deliveries.x_studio_vehicle_no.mapped('license_plate') if vehicle_code)
    
    def _compute_warehouse_value(self, entry_item, report_context):
        warehouses = entry_item.sale_line_ids.move_ids.picking_id.picking_type_id.warehouse_id
        if warehouses:
            return ', '.join(warehouses.mapped('name'))
    
    def _compute_curr_debit_value(self, entry_item, report_context):
        entry = entry_item.move_id
        val = None
        
        if entry.move_type == 'entry':
            val = entry_item.debit and (entry_item.amount_currency or entry_item.debit)
        else:
            domain = self._get_partner_journal_items_domain(report_context['partner'], report_context)
            rec_entry = entry_item.move_id.line_ids.filtered_domain(domain)
            if rec_entry:
                rec_entry = rec_entry[0]
                val = rec_entry.debit and entry_item.price_total
        
        if val:
            val = abs(val)
        
        if val:
            currency = entry_item.currency_id
            if 'currencies_totals' not in report_context: report_context['currencies_totals'] = {}
            if currency not in report_context['currencies_totals']: report_context['currencies_totals'][currency] = []
            report_context['currencies_totals'][currency].append({
                'debit': val,
                'fx': currency != entry.company_id.currency_id and entry.invoice_currency_rate and 1/entry_item.move_id.invoice_currency_rate or 1.0,
            })
        
        return val
    
    def _compute_curr_credit_value(self, entry_item, report_context):
        entry = entry_item.move_id
        
        if entry.move_type == 'entry':
            val = entry_item.credit and ((entry_item.amount_currency *-1) or entry_item.credit)
        
        else:
            domain = self._get_partner_journal_items_domain(report_context['partner'], report_context)
            rec_entry = entry_item.move_id.line_ids.filtered_domain(domain)
            if rec_entry:
                rec_entry = rec_entry[0]
                val = rec_entry.credit and entry_item.price_total
        
        if val:
            val = abs(val)
        
        if val:
            currency = entry_item.currency_id
            if 'currencies_totals' not in report_context: report_context['currencies_totals'] = {}
            if currency not in report_context['currencies_totals']: report_context['currencies_totals'][currency] = []
            report_context['currencies_totals'][currency].append({
                'credit': val,
                'fx': currency != entry.company_id.currency_id and entry.invoice_currency_rate and 1/entry_item.move_id.invoice_currency_rate or 1.0,
            })
        
        return val
    
    def _compute_lcy_debit_value(self, entry_item, report_context):
        entry = entry_item.move_id
        val = None
        
        if entry.move_type == 'entry':
            val = entry_item.debit or None
        
        else:
            domain = self._get_partner_journal_items_domain(report_context['partner'], report_context)
            rec_entry = entry_item.move_id.line_ids.filtered_domain(domain)
            if rec_entry:
                rec_entry = rec_entry[0]
                if rec_entry.debit:
                    if len(entry.line_ids.filtered(lambda pl: pl.display_type == 'product')) == 1:
                        val = rec_entry.debit
                    else:
                        val = (entry_item.price_total * 1/(entry_item.move_id.invoice_currency_rate or 1.0))
        
        if val:
            report_context['total_lcy_debit'] = report_context.get('total_lcy_debit', 0.0) + val
            report_context['balance'] = report_context.get('balance', 0.0) + val
            report_context[f'balance_currency_{entry.currency_id.id}'] = report_context.get(f'balance_currency_{entry.currency_id.id}', 0.0) + val
            
        return val
    
    def _compute_lcy_credit_value(self, entry_item, report_context):
        entry = entry_item.move_id
        val = None
        
        if entry.move_type == 'entry':
            val = entry_item.credit or None
        
        else:
            domain = self._get_partner_journal_items_domain(report_context['partner'], report_context)
            rec_entry = entry_item.move_id.line_ids.filtered_domain(domain)
            if rec_entry:
                rec_entry = rec_entry[0]
                if rec_entry.credit:
                    if len(entry.line_ids.filtered(lambda pl: pl.display_type == 'product')) == 1:
                        val = rec_entry.credit
                    else:
                        val = (entry_item.price_total * 1/(entry_item.move_id.invoice_currency_rate or 1.0))
        
        if val:
            report_context['total_lcy_credit'] = report_context.get('total_lcy_credit', 0.0) + val
            report_context['balance'] = report_context.get('balance', 0.0) - val
            report_context[f'balance_currency_{entry.currency_id.id}'] = report_context.get(f'balance_currency_{entry.currency_id.id}', 0.0) - val
        
        return val
    

class PartnerLedgerXLSXReport(models.AbstractModel):
    _inherit = 'report.ai_customer_statement.report_partner_ledger_xlsx'
    
    def generate_xlsx_report(self, workbook, data, partners):
        sheet = super().generate_xlsx_report(workbook, data, partners)
        sheet.freeze_panes(1, 1)
        return sheet
    
    def _generate_sheet_footer(self, row, sheet, partner, report_context):
        row += 1
        
        currencies_totals_items = report_context.get('currencies_totals', {}).items()
        
        if not (len(currencies_totals_items) == 1 and list(currencies_totals_items)[0][0] == self.env.company.currency_id):
            for currency, currency_vals in currencies_totals_items:
                total_debit = 0.0
                total_credit = 0.0
                for currency_val in currency_vals:
                    total_debit += currency_val.get('debit', 0.0)
                    total_credit += currency_val.get('credit', 0.0)
                
                sheet.write(row, 13, _('Total in %s') % currency.name, report_context['styles']['currency_bold'])
                sheet.write(row, 14, total_debit, report_context['styles']['currency_bold'])
                sheet.write(row, 15, total_credit, report_context['styles']['currency_bold'])
                sheet.write(row, 16, currency.name, report_context['styles']['bold'])
                sheet.write(row, 17, sum(cv['fx'] for cv in currency_vals) / len(currency_vals), report_context['styles']['currency_bold'])
                sheet.write(row, 20, report_context.get(f'balance_currency_{currency.id}', 0.0), report_context['styles']['currency_bold'])
                
                row += 1
        
        return super()._generate_sheet_footer(row, sheet, partner, report_context)
    