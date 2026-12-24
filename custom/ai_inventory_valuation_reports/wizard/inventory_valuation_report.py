# -*- coding: utf-8 -*-

from odoo import fields, api, models, _
from odoo.exceptions import ValidationError

import base64
import io
import xlsxwriter
from collections import defaultdict

from .report_utils import XLSXStyleMixin
from xlsxwriter.utility import xl_col_to_name


class InventoryValuationReport(models.TransientModel, XLSXStyleMixin):
    _name = 'inventory.valuation.report'
    _description = 'Inventory Valuation Report'

    start_date = fields.Date(string='Start Date', required=True)
    end_date = fields.Date(string='End Date', required=True)
    file_name = fields.Char(string='File Name')
    data = fields.Binary('Download Report', readonly=True)
    group_by_category = fields.Boolean(string='Group by Category')
    filter_by = fields.Selection([('product', 'Product'), ('category', 'Category')], string='Filter By', default='product')
    warehouse_ids = fields.Many2many('stock.warehouse', string='Warehouses')
    product_ids = fields.Many2many('product.product', string='Products')
    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company)
    
    @api.constrains('start_date', 'end_date')
    def _check_dates(self):
        for record in self:
            if record.start_date > record.end_date:
                raise ValidationError(_("End date must be greater than or equal to Start date."))
    
    def action_xlsx_report(self):
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        
        self._generate_xlsx_report(workbook, self)
        
        workbook.close()
        output.seek(0)
        
        self.write({
            'file_name': 'Inventory Valuation.xlsx',
            'data': base64.b64encode(output.read())
        })
        
        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/?model={self._name}&id={self.id}&field=data&filename_field=file_name&download=true',
            'target': 'self',
        }
    
    def _generate_xlsx_report(self, workbook, wizard):
        sheet = workbook.add_worksheet("Inventory Valuation Report")
        sheet.set_default_row(24)

        formats = self._get_xlsx_formats(workbook)

        sheet.freeze_panes(6, 1)

        headers = [
            'Products',
            'Beginning Qty',
            'Beginning Value',
            'Incoming Qty',
            'Incoming Value',
            'Incoming Count',
            'Outgoing Qty',
            'Outgoing Value',
            'Outgoing Count',
            'Internal Qty In',
            'Internal Qty Out',
            'Internal Count',
            'Ending Qty',
            'Ending Value'
        ]

        last_col_letter = xl_col_to_name(len(headers) - 1)
        warehouse_names = ', '.join(wh.name for wh in wizard.warehouse_ids) if wizard.warehouse_ids else 'All Warehouses'

        sheet.merge_range(f'A1:{last_col_letter}1', 'Inventory Valuation Report', formats['header'])
        sheet.merge_range(f'A2:{last_col_letter}2', f"Warehouse: {warehouse_names}", formats['subheader'])
        sheet.merge_range(f'A3:{last_col_letter}3', f"Start Date: {wizard.start_date}", formats['subheader'])
        sheet.merge_range(f'A4:{last_col_letter}4', f"End Date: {wizard.end_date}", formats['subheader'])

        # Set column width
        for col in range(len(headers)):
            sheet.set_column(col, col, 18)

        # Set first column to be wider
        sheet.set_column(0, 0, 60)

        for col, title in enumerate(headers):
            sheet.write(5, col, title, formats['label'])

        row = 6

        products = wizard.product_ids

        opening_domain = [
            ('create_date', '<', wizard.start_date),
            ('company_id', '=', wizard.company_id.id)
        ]

        balance_domain = [
            ('create_date', '>=', wizard.start_date),
            ('create_date', '<=', wizard.end_date),
            ('company_id', '=', wizard.company_id.id)
        ]

        if wizard.warehouse_ids:
            opening_domain.append(('stock_move_id.picking_id.picking_type_id.warehouse_id', 'in', wizard.warehouse_ids.ids))
            balance_domain.append(('stock_move_id.picking_id.picking_type_id.warehouse_id', 'in', wizard.warehouse_ids.ids))

        valuation_layers = self.env['stock.valuation.layer'].search(balance_domain)

        if not valuation_layers:
            raise ValidationError(
                _("No data found for the selected date range."))

        beginning_layers = self.env['stock.valuation.layer'].search(opening_domain)

        if wizard.product_ids:
            product_ids = wizard.product_ids
        else:
            product_ids = self.env['product.product'].browse(set(
                valuation_layers.mapped('product_id.id') + beginning_layers.mapped('product_id.id')
            ))

        # Store records in memory for better performance
        valuation_by_product = defaultdict(list)
        for line in valuation_layers:
            valuation_by_product[line.product_id.id].append(line)

        beginning_by_product = defaultdict(list)
        for line in beginning_layers:
            beginning_by_product[line.product_id.id].append(line)

        # Stock move lines for internal transfers and manufacturing operations
        stock_opening_domain = [
            ('date', '<', wizard.start_date),
            ('picking_code', 'in', ['internal', 'mrp_operation']),
            ('company_id', '=', wizard.company_id.id)
        ]

        stock_balance_domain = [
            ('create_date', '>=', wizard.start_date),
            ('create_date', '<=', wizard.end_date),
            ('picking_code', 'in', ['internal', 'mrp_operation']),
            ('company_id', '=', wizard.company_id.id)
        ]
        if wizard.product_ids:
            stock_opening_domain.append(('product_id', 'in', wizard.product_ids.ids))
            stock_balance_domain.append(('product_id', 'in', wizard.product_ids.ids))

        if wizard.warehouse_ids:
            stock_opening_domain.extend([
                '|',
                ('location_id.warehouse_id', 'in', wizard.warehouse_ids.ids),
                ('location_dest_id.warehouse_id', 'in', wizard.warehouse_ids.ids)
            ])
            stock_balance_domain.extend([
                '|',
                ('location_id.warehouse_id', 'in', wizard.warehouse_ids.ids),
                ('location_dest_id.warehouse_id', 'in', wizard.warehouse_ids.ids)
            ])

        stock_moves = self.env['stock.move.line'].search(stock_balance_domain)
        stock_moves_opening = self.env['stock.move.line'].search(stock_opening_domain)

        stock_moves_by_product = defaultdict(list)
        for line in stock_moves:
            stock_moves_by_product[line.product_id.id].append(line)

        opening_stock_by_product = defaultdict(list)
        for line in stock_moves_opening:
            opening_stock_by_product[line.product_id.id].append(line)

        totals = dict.fromkeys([
            'beginning_qty',
            'beginning_value',
            'received_qty',
            'received_value',
            'received_count',
            'sales_qty',
            'sales_value',
            'sales_count',
            'internal_qty_in',
            'internal_qty_out',
            'ending_qty',
            'ending_value'
        ], 0.0)

        ##############################
        # Add line for each product
        ##############################

        for product in product_ids:

            beginning_products = self.env['stock.valuation.layer'].browse([line.id for line in beginning_by_product.get(product.id, [])])

            beginning_qty = sum(m.quantity for m in beginning_products)
            beginning_value = sum(m.value for m in beginning_products)

            product_layers = self.env['stock.valuation.layer'].browse([line.id for line in valuation_by_product.get(product.id, [])])

            incoming_layers = product_layers.filtered(
                lambda line: (line.stock_move_id.picking_id.picking_type_code == 'incoming'))

            received_qty = sum(line.quantity for line in incoming_layers)
            received_value = sum(line.value for line in incoming_layers)
            received_count = len(incoming_layers)

            outgoing_layers = product_layers.filtered(
                lambda line: (line.stock_move_id.picking_id.picking_type_code == 'outgoing'))

            sales_qty = sum(line.quantity for line in outgoing_layers)
            sales_value = sum(line.value for line in outgoing_layers)
            sales_count = len(outgoing_layers)

            # Internal stock moves, run only when warehouse is selected.
            # When all warehouses are selected, the internal stock moves are not considered.
            if wizard.warehouse_ids:
                stock_move_lines = stock_moves_by_product.get(product.id, self.env['stock.move.line'])
                internal_qty_in = sum(
                    line.quantity for line in stock_move_lines if line.location_dest_id.warehouse_id in wizard.warehouse_ids)
                internal_qty_out = -sum(
                    line.quantity for line in stock_move_lines if line.location_id.warehouse_id in wizard.warehouse_ids)
                internal_count = len(stock_move_lines)

            else:
                internal_qty_in = 0
                internal_qty_out = 0
                internal_count = 0

            ending_qty = beginning_qty + received_qty + sales_qty
            ending_value = beginning_value + received_value + sales_value

            values = [
                product.display_name,
                beginning_qty,
                beginning_value,
                received_qty,
                received_value,
                received_count,
                sales_qty,
                sales_value,
                sales_count,
                internal_qty_in,
                internal_qty_out,
                internal_count,
                ending_qty,
                ending_value
            ]

            for col, val in enumerate(values):
                col_name = headers[col]
                fmt = formats['number'] if isinstance(val, (float, int)) else formats['text']
                sheet.write(row, col, val, fmt)

            totals_keys = list(totals.keys())
            totals_values = [
                beginning_qty,
                beginning_value,
                received_qty,
                received_value,
                received_count,
                sales_qty,
                sales_value,
                sales_count,
                internal_qty_in,
                internal_qty_out,
                internal_count,
                ending_qty,
                ending_value
            ]

            for key, val in zip(totals_keys, totals_values):
                if isinstance(val, (float, int)):
                    totals[key] += val

            row += 1

        # Totals row
        sheet.write(row, 0, 'Total', formats['label'])
        for i, key in enumerate(totals.keys()):
            sheet.write(row, i + 1, totals[key], formats['bold_number'])

        # Apply autofilter to the header row and all data
        sheet.autofilter(5, 0, row - 1, len(headers) - 1)
