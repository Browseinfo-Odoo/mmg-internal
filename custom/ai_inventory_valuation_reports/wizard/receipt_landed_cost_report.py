# -*- coding: utf-8 -*-

from odoo import fields, api, models, _
from odoo.exceptions import ValidationError

import base64
import io
import xlsxwriter
from collections import defaultdict

from .report_utils import XLSXStyleMixin
from xlsxwriter.utility import xl_col_to_name


class ReceiptLandedCostReport(models.TransientModel, XLSXStyleMixin):
    _name = 'inventory.landed.report'
    _description = 'Inventory Landed Cost Report'
    
    start_date = fields.Date(string='Start Date', required=True)
    end_date = fields.Date(string='End Date', required=True)
    file_name = fields.Char(string='File Name')
    data = fields.Binary('Download Report', readonly=True)
    product_ids = fields.Many2many('product.product', string='Products')
    warehouse_ids = fields.Many2many('stock.warehouse', string='Warehouses')
    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company)
    
    @api.constrains('start_date', 'end_date')
    def _check_dates(self):
        for record in self:
            if record.start_date > record.end_date:
                raise ValidationError(_("End date must be greater than or equal to Start date."))
    
    def action_xlsx_report(self):
        # Create in-memory XLSX file
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        
        self._generate_xlsx_report(workbook, self)
        workbook.close()
        output.seek(0)
        
        report_name = 'Inventory Valuation.xlsx'
        report_file = output.read()
        
        # Return downloadable file (in memory)
        self.write({
            'file_name': report_name,
            'data': base64.b64encode(report_file)
        })
        
        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/?model={self._name}&id={self.id}&field=data&filename_field=file_name&download=true',
            'target': 'self',
        }
    
    def _generate_xlsx_report(self, workbook, wizard):
        sheet = workbook.add_worksheet("Inventory Landed Cost Report")
        sheet.set_default_row(20)
        sheet.freeze_panes(6, 3)
        formats = self._get_xlsx_formats(workbook)
        
        headers = [
            'Source',
            'GRN',
            'PO',
            'Landed',
            'Create Date',
            'Transfer Date',
            'Delay',
            'Supplier',
            'Location',
            'Product Code',
            'Product',
            'GRN Qty',
            'Currency',
            'Unit Price',
            'PO Value DC',
            'FX Rate',
            'PO Value LC',
            'System Value LC',
            'Delta',
            'Transport',
            'Levy',
            'Excise',
            'Asycuda',
            'Other',
            'Landed Cost',
            'Total Cost',
            'Avg Cost',

        ]
        
        last_col_letter = xl_col_to_name(len(headers) - 1)
        
        sheet.merge_range(f'A1:{last_col_letter}1', 'Inventory Landed Cost Report', formats['header'])
        sheet.merge_range(f'A2:{last_col_letter}2', f"Start Date: {wizard.start_date}", formats['subheader'])
        sheet.merge_range(f'A3:{last_col_letter}3', f"End Date: {wizard.end_date}", formats['subheader'])
        
        for col_index, col_name in enumerate(headers):
            if col_name in ['Products']:
                sheet.set_column(col_index, col_index, 60)
            elif col_name in ['Supplier', 'Location']:
                sheet.set_column(col_index, col_index, 40)
            elif col_name in ['PO', 'Landed']:
                sheet.set_column(col_index, col_index, 10)
            elif col_name in ['Unit Price', 'FX Rate']:
                sheet.set_column(col_index, col_index, 12)
            else:
                sheet.set_column(col_index, col_index, 12)
                
        for col, title in enumerate(headers):
            sheet.write(5, col, title, formats['label'])
            
        domain = [
            ('state', 'in', ['done']),
            ('date', '>=', wizard.start_date),
            ('date', '<=', wizard.end_date),
            ('company_id', '=', wizard.company_id.id),
            '|',
            # Incoming receipts
            '&',
            ('picking_type_id.code', '=', 'incoming'),
            ('location_id.usage', '!=', 'customer'),
            # Supplier returns
            '&',
            ('picking_type_id.code', '=', 'outgoing'),
            ('location_dest_id.usage', '=', 'supplier'),
        ]
        
        if wizard.product_ids:
            domain.append(('product_id', 'in', wizard.product_ids.ids))

        if wizard.warehouse_ids:
            domain.append(('picking_id.picking_type_id.warehouse_id', 'in', wizard.warehouse_ids.ids))
            
        grns = self.env['stock.move'].search(domain)
        
        base_url = self.env['ir.config_parameter'].sudo().get_param('web.base.url')
        
        # Start the data lines at row 7 (directly below the header)
        row = 6
        
        for grn in grns:
            if 'done' in grn.returned_move_ids.mapped('state'):
                continue  # has a done return
            
            source = grn.picking_id.origin if grn.picking_id.origin else ""
            
            grn_url = f"{base_url}/odoo/receipts/{grn.picking_id.id}"
            grn_code = grn.reference
            
            create_date = grn.create_date
            transfer_date = grn.date
            delay_days = transfer_date - create_date if transfer_date and create_date else ""
            if delay_days:
                delay_str = f"{delay_days.days} days"
            else:
                delay_str = ""
                
            location = grn.location_dest_id.display_name
            
            supplier = grn.partner_id.display_name if grn.partner_id else ""
            
            product_code = grn.product_id.default_code if grn.product_id.default_code else ""
            product_name = grn.product_id.name
            
            quantity = grn.quantity
            
            currency = grn.purchase_line_id.currency_id
            currency_name = currency.display_name if grn.purchase_line_id.currency_id else ""
            
            unit_price = (
                grn.purchase_line_id.price_subtotal / grn.purchase_line_id.product_qty
                if grn.quantity and grn.purchase_line_id.product_qty
                else 0
            )
            
            value_dc = (grn.quantity * grn.purchase_line_id.price_unit)
            
            company_currency = self.env.company.currency_id
            if currency != company_currency:
                fx_rate = currency._convert(1.0, company_currency, grn.company_id, grn.date)
            else:
                fx_rate = 1
            
            value_lc = (grn.quantity * grn.purchase_line_id.price_unit) * fx_rate
            
            system_value_lc = 0
            levy_cost = 0
            transport_cost = 0
            excise_cost = 0
            asycuda_cost = 0
            other_landed_cost = 0
            total_landed_cost = 0
            
            for valuation_line in grn.stock_valuation_layer_ids:
                if not valuation_line.stock_landed_cost_id:
                    system_value_lc += valuation_line.value
                    
            delta = round(system_value_lc - value_lc, 0)
            if delta != 0:
                valuation_delta = delta
            else:
                valuation_delta = ""
                
            # Find stock valuation adjustment lines (from landed cost) and not the value of the stock valuation layer.
            # When a landed cost is created when the original goods are alrecady out, there will be no valuation,
            # the landed cost will be moved directly to the COGS account.
            # TODO make more efficient
            
            valuation_adj_lines = self.env['stock.valuation.adjustment.lines'].search([('move_id', '=', grn.id)])
            for cost in valuation_adj_lines:
                # total_landed_cost += cost.additional_landed_cost
                if "Fuel Levy" in cost.name:
                    levy_cost += cost.additional_landed_cost
                elif "Transport" in cost.name:
                    transport_cost += cost.additional_landed_cost
                elif "Excise" in cost.name:
                    excise_cost += cost.additional_landed_cost
                elif "Asycuda" in cost.name:
                    asycuda_cost += cost.additional_landed_cost
                else:
                    other_landed_cost += cost.additional_landed_cost
                    
            total_landed_cost += transport_cost + levy_cost + excise_cost + asycuda_cost + other_landed_cost
            
            total_cost = value_lc + total_landed_cost
            avg_cost = total_cost / grn.quantity if grn.quantity else 0
            
            error_purchase_order = ""
            error_landed_cost = ""
            if not grn.purchase_line_id:
                error_purchase_order = "X"
            if not valuation_adj_lines:
                error_landed_cost = "X"
                
            values = [
                source,
                grn_code,
                error_purchase_order,
                error_landed_cost,
                create_date,
                transfer_date,
                delay_str,
                supplier,
                location,
                product_code,
                product_name,
                quantity,
                currency_name,
                unit_price,
                value_dc,
                fx_rate,
                value_lc,
                system_value_lc,
                valuation_delta,
                transport_cost,
                levy_cost,
                excise_cost,
                asycuda_cost,
                other_landed_cost,
                total_landed_cost,
                total_cost,
                avg_cost,
            ]
            
            for col, val in enumerate(values):
                col_name = headers[col]
                if col_name == 'GRN' and val:
                    grn_url = f"{base_url}/odoo/receipts/{grn.picking_id.id}"
                    sheet.write_url(row, col, grn_url, formats['hyperlink'], string=val)
                elif col_name == 'Source' and grn.purchase_line_id:
                    po_url = f"{base_url}/odoo/purchase-orders/{grn.purchase_line_id.order_id.id}"
                    sheet.write_url(row, col, po_url, formats['hyperlink'], string=val)
                else:
                    if col_name in ['FX Rate', 'Unit Price', 'Avg Cost']:
                        fmt = formats['number_2dp']
                    elif col_name == 'Delta':
                        fmt = formats['number_red']
                    elif col_name in ['Create Date', 'Transfer Date']:
                        fmt = formats['date_format']
                    elif col_name in ['PO', 'Landed'] and val:
                        fmt = formats['error']
                    elif isinstance(val, (float, int)):
                        fmt = formats['number']
                    else:
                        fmt = formats['text']

                    sheet.write(row, col, val, fmt)
                    
            row += 1
            
        # Apply autofilter to the header row and all data
        sheet.autofilter(5, 0, row - 1, len(headers) - 1)
        