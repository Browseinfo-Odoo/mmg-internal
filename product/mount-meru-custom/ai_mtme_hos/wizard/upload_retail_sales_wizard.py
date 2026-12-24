# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError

from io import BytesIO
from openpyxl import load_workbook
import base64


class UploadRetailSalesWizard(models.TransientModel):
    _name = 'upload.retail.sales.wizard'
    _description = 'Upload Retail Sales Wizard'
    
    import_file = fields.Binary('Import File', required=True)
    state = fields.Selection([('1','1'),('2','2')], 'State', readonly=True, required=True, default='1')
    error_message = fields.Text('Error Message', readonly=True)
    
    def btn_import_file(self):
        self.ensure_one()
        
        error_codes = []
        transactions_data = []
        
        try:
            xlsx_data_file = load_workbook(BytesIO(base64.decodebytes(self.import_file)), data_only=True)
            sheet_1 = xlsx_data_file._sheets[0]
            cells = xlsx_data_file._sheets[0]._cells
            
            expected_headers = [
                'ID', 'Plant/Station Name', 'Product Name', 'Sale Quantity', 'Sale Type', 'Total Price', 'Transaction Date',
                'Transaction Reference', 'Unit Price', 'Booklet #', 'Company', 'Currency', 'Customer #', 'Customer Name',
                'Employee #', 'Plant/Station Code', 'Product Code', 'Pump #', 'Shift', 'Vehicle Register Number', 'Card Number',
            ]
            
            for idx, expected_header in enumerate(expected_headers, start=1):
                if sheet_1._cells[(1, idx)].value.strip() != expected_header:
                    raise UserError(_('Unexpected file format. Odoo is expecting a .xlsx file with the following headers:\n\n%s') % ', '.join(expected_headers))
            
            cr = self._cr
            
            cr.execute('SELECT name, id FROM res_company')
            companies_cache = dict(cr.fetchall())
            
            table_row = 2
            
            while (table_row, 1) in cells:
                try:
                    company_name = sheet_1._cells[(table_row, 11)].value
                except KeyError:
                    company_name = None
                if not company_name:
                    error_codes.append(f'Company not supplied! Row: {table_row}'); table_row+=1; continue;
                company_id = companies_cache.get(company_name)
                if not company_id:
                    error_codes.append(f"Company with name '{company_name}' not found! Row: {table_row}"); table_row+=1; continue;
                
                try:
                    tid = sheet_1._cells[(table_row, 1)].value
                except KeyError:
                    tid = None
                if not tid:
                    error_codes.append(f'ID not supplied! Row: {table_row}'); table_row+=1; continue;
                cr.execute("SELECT id FROM retail_sale WHERE transaction_id=%s AND company_id=%s AND source = 'Import';", (str(tid), company_id))
                dupl_tid = cr.fetchone()
                if dupl_tid and dupl_tid[0]:
                    error_codes.append(f'Transaction ID {tid} already in the system! Row: {table_row}'); table_row+=1; continue;
                
                try:
                    sale_type = sheet_1._cells[(table_row, 5)].value.strip()
                except KeyError:
                    sale_type = None
                if sale_type not in ('CASH SALE', 'CARD SALE', 'CREDIT SALE'):
                    error_codes.append(f"Unexpected sale type received! Expected one of the following: 'CASH SALE', 'CARD SALE', 'CREDIT SALE'! Row: {table_row}"); table_row+=1; continue;
                
                try:
                    plant_name = sheet_1._cells[(table_row, 2)].value
                except KeyError:
                    plant_name = None
                
                try:
                    product_name = sheet_1._cells[(table_row, 3)].value
                except KeyError:
                    product_name = None
                    
                try:
                    quantity = sheet_1._cells[(table_row, 4)].value
                except KeyError:
                    quantity = None
                
                try:
                    total_price = sheet_1._cells[(table_row, 6)].value
                except KeyError:
                    total_price = None
                    
                try:
                    tran_date = sheet_1._cells[(table_row, 7)].value
                except KeyError:
                    tran_date = None
                    
                try:
                    tran_ref = sheet_1._cells[(table_row, 8)].value
                except KeyError:
                    tran_ref = None
                    
                try:
                    unit_price = sheet_1._cells[(table_row, 9)].value
                except KeyError:
                    unit_price = None
                    
                try:
                    booklet = sheet_1._cells[(table_row, 10)].value
                except KeyError:
                    booklet = None
                    
                try:
                    currency_code = sheet_1._cells[(table_row, 12)].value
                except KeyError:
                    currency_code = None
                    
                try:
                    customer_code = sheet_1._cells[(table_row, 13)].value
                except KeyError:
                    customer_code = None
                    
                try:
                    customer_name = sheet_1._cells[(table_row, 14)].value
                except KeyError:
                    customer_name = None
                    
                try:
                    employee_code = sheet_1._cells[(table_row, 15)].value
                except KeyError:
                    employee_code = None
                    
                try:
                    plant_code = sheet_1._cells[(table_row, 16)].value
                except KeyError:
                    plant_code = None
                    
                try:
                    product_code = sheet_1._cells[(table_row, 17)].value
                except KeyError:
                    product_code = None
                
                try:
                    pump_code = sheet_1._cells[(table_row, 18)].value
                except KeyError:
                    pump_code = None
                    
                try:
                    shift = sheet_1._cells[(table_row, 19)].value
                except KeyError:
                    shift = None
                    
                try:
                    vehicle_plate = sheet_1._cells[(table_row, 20)].value
                except KeyError:
                    vehicle_plate = None
                    
                try:
                    card_number = sheet_1._cells[(table_row, 21)].value
                except KeyError:
                    card_number = None
                
                transactions_data.append({
                    'company_id': company_id,
                    'transaction_id': tid,
                    'transaction_ref': tran_ref,
                    'date': tran_date,
                    'warehouse_code': plant_code,
                    'warehouse_name': plant_name,
                    'shift': shift,
                    'pump': pump_code,
                    'sale_type': sale_type,
                    'customer_code': customer_code,
                    'customer_name': customer_name,
                    'card_number': card_number,
                    'booklet_code': booklet,
                    'product_name': product_name,
                    'product_code': product_code,
                    'qty': quantity,
                    'unit_price': unit_price,
                    'total_price': total_price,
                    'employee_code': employee_code,
                    'vehicle_plate': vehicle_plate,
                    'source': 'Import',
                })
                
                table_row += 1
            
            if error_codes:
                self.write({
                    'state': '2',
                    'error_message': '\n'.join(error_codes),
                })
                
                return {
                    "name": _("Import Retail Sales"),
                    "type": "ir.actions.act_window",
                    "res_model": "upload.retail.sales.wizard",
                    "view_mode": "form",
                    "target": "new",
                    "res_id": self.id,
                }
            
            else:
                retail_sales = self.env['retail.sale'].sudo().create(transactions_data)
                action = self.env['ir.actions.act_window']._for_xml_id('ai_mtme_hos.retail_sale_pending_action')
                action['domain'] = [('id','in',retail_sales.ids)]
                return action
            
        except UserError:
            raise
        
        except Exception as exp:
            raise UserError(_('Retail sales import encountered an unexpected error: %s') % exp)
        