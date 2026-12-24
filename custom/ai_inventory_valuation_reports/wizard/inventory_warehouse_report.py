# -*- coding: utf-8 -*-

from odoo import fields, api, models, _
from odoo.exceptions import ValidationError
from .report_utils import XLSXStyleMixin

import base64
import io
import xlsxwriter
from collections import defaultdict
from datetime import timedelta
from xlsxwriter.utility import xl_col_to_name


class InventoryWarehouseReport(models.TransientModel, XLSXStyleMixin):
    _name = 'inventory.warehouse.report'
    _description = 'Inventory Warehouse Report'
    
    date = fields.Date('Date', required=True)
    file_name = fields.Char('File Name')
    data = fields.Binary('Download Report', readonly=True)
    warehouse_ids = fields.Many2many('stock.warehouse', string='Warehouse', help='Select the warehouse to generate the report for. Leave empty to include all warehouses.')
    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company)
    date_type = fields.Selection([('effective', 'Effective Date'),('actual','Actual Date')], 'Filter By', required=True, default='effective')
    
    def action_xlsx_report(self):
        self.ensure_one()

        # Create in-memory XLSX file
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
        
        #########################################
        # Validations
        #########################################
        
        if wizard.date > fields.Date.today():
            raise ValidationError(_("Date cannot be in the future."))
        
        #########################################
        # Generate Report
        #########################################
        
        sheet = workbook.add_worksheet("Inventory Valuation Report")
        sheet.set_default_row(24)
        
        formats = self._get_xlsx_formats(workbook)
        
        sheet.freeze_panes(3, 0)
        
        headers = ['Product']

        # Each warehouse shows paired Quantity + Value columns. Under AVCO the
        # value of stock in a warehouse = qty in that warehouse x the product's
        # company average cost on the date, so it stays consistent with the
        # product report - including internal transfers, which carry no SVL.
        report_whs = list(wizard.warehouse_ids) if wizard.warehouse_ids else [False]
        for wh in report_whs:
            wh_name = wh.name if wh else 'All'
            headers += [f'{wh_name} Qty', f'{wh_name} Value']
        
        last_col_letter = xl_col_to_name(len(headers) - 1)

        sheet.merge_range(f'A1:{last_col_letter}1', 'Warehouse Stock Report', formats['header'])
        sheet.merge_range(f'A2:{last_col_letter}2', f"{wizard.date_type == 'effective' and 'Effective Date' or 'Actual Date'}: {wizard.date}", formats['subheader'])

        # Set column width
        for col in range(len(headers)):
            sheet.set_column(col, col, 18)

        # Set first column to be wider
        sheet.set_column(0, 0, 20)

        for col, title in enumerate(headers):
            sheet.write(2, col, title, formats['label'])

        row = 3
        
        products = self.env['product.product'].search([('type','=','consu'),('is_storable','=',True),('stock_move_ids','!=',False),('company_id','in',[wizard.company_id.id, False])], order='name')
        
        warehouse_quantities = {}
        
        # Add one day to the date field selected in the wizard to include that date in the report
        if wizard.date_type == 'effective':
            inventory_date = wizard.date + timedelta(days=1)
            
            if wizard.warehouse_ids:
                for wh in wizard.warehouse_ids:
                    warehouse_quantities[wh.id] = products.with_context(
                        warehouse_id=wh.id,
                    )._compute_quantities_dict(
                        lot_id=None,
                        owner_id=None,
                        package_id=None,
                        from_date=False,
                        to_date=inventory_date,
                    )
            else:
                warehouse_quantities[False] = products._compute_quantities_dict(
                    lot_id=None,
                    owner_id=None,
                    package_id=None,
                    from_date=False,
                    to_date=inventory_date,
                )
            
        else:
            inventory_date = wizard.date
            
            if wizard.warehouse_ids:
                for wh in wizard.warehouse_ids:
                    qtys = products.with_context(
                        warehouse_id=wh.id,
                    )._get_actual_date_stock_level(
                        from_date=False,
                        to_date=inventory_date,
                    )
                    warehouse_quantities[wh.id] = {pid: {'qty_available': qty} for (pid,qty) in qtys.items()}
            else:
                qtys = products._get_actual_date_stock_level(
                    from_date=False,
                    to_date=inventory_date,
                )
                warehouse_quantities[False] = {pid: {'qty_available': qty} for (pid,qty) in qtys.items()}
        
        # --- Per-product company average cost (AVCO) as of the date --------
        # One grouped SVL read for the whole catalogue (value/qty per product),
        # so the value columns need no per-product query.
        ValuationLayer = self.env['stock.valuation.layer']
        avg_cost = {}
        for prod, vsum, qsum in ValuationLayer._read_group(
                [('company_id', '=', wizard.company_id.id),
                 ('actual_date', '<=', wizard.date)],
                ['product_id'], ['value:sum', 'quantity:sum']):
            avg_cost[prod.id] = (vsum / qsum) if qsum else 0.0

        # Lot-valuated products (e.g. fuel): each lot has its own average cost,
        # so value = sum over lots of (lot qty in the warehouse x lot average
        # cost), the same basis as stock.quant.value.
        lot_products = products.filtered('lot_valuated')
        lot_values = {}
        if lot_products:
            lot_avg = {}
            for lot, vsum, qsum in ValuationLayer._read_group(
                    [('company_id', '=', wizard.company_id.id),
                     ('product_id', 'in', lot_products.ids),
                     ('actual_date', '<=', wizard.date)],
                    ['lot_id'], ['value:sum', 'quantity:sum']):
                lot_avg[lot.id] = (vsum / qsum) if qsum else 0.0
            date_field = 'move_id.actual_date' if wizard.date_type == 'actual' else 'move_id.date'
            date_limit = wizard.date if wizard.date_type == 'actual' else inventory_date
            date_op = '<=' if wizard.date_type == 'actual' else '<'
            MoveLine = self.env['stock.move.line']
            for wh in report_whs:
                views = wh.view_location_id if wh else self.env['stock.warehouse'].search(
                    [('company_id', '=', wizard.company_id.id)]).view_location_id
                in_tree = ['|'] * (len(views) - 1) + [
                    ('location_dest_id.parent_path', '=like', v.parent_path + '%') for v in views]
                out_tree = ['|'] * (len(views) - 1) + [
                    ('location_id.parent_path', '=like', v.parent_path + '%') for v in views]
                base = [('product_id', 'in', lot_products.ids), ('state', '=', 'done'),
                        (date_field, date_op, date_limit)]
                qty = defaultdict(float)
                for dom, sign in ((in_tree + ['!'] + out_tree, 1), (out_tree + ['!'] + in_tree, -1)):
                    for prod, lot, qsum in MoveLine._read_group(
                            base + dom, ['product_id', 'lot_id'], ['quantity_product_uom:sum']):
                        qty[(prod.id, lot.id)] += sign * qsum
                vals = defaultdict(float)
                for (pid, lid), q in qty.items():
                    vals[pid] += q * lot_avg.get(lid, 0.0)
                lot_values[wh.id if wh else False] = vals

        ###########################################################
        # Add line for each product and a column for each warehouse
        ###########################################################

        for product in products:
            values = [product.display_name]
            cost = avg_cost.get(product.id, 0.0)

            for wh in report_whs:
                key = wh.id if wh else False
                product_vals = warehouse_quantities[key].get(product.id, {})
                qty = product_vals.get('qty_available', 0.0)
                values.append(qty)
                if key in lot_values and product.lot_valuated:
                    values.append(lot_values[key].get(product.id, 0.0))
                else:
                    values.append(qty * cost)

            # Write row
            for col, val in enumerate(values):
                fmt = formats['number'] if isinstance(val, (float, int)) else formats['text']
                sheet.write(row, col, val, fmt)

            row += 1
        
        # Apply autofilter to the header row and all data
        sheet.autofilter(2, 0, row - 1, len(headers) - 1)
    