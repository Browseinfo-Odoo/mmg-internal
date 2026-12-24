# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError

import base64
from io import BytesIO
from openpyxl import load_workbook


class InvImportPackageDetailsWizard(models.TransientModel):
    _name = 'inv.import.package.details.wizard'
    _description = "Invoice Import Package Details Wizard"
    
    move_id = fields.Many2one('account.move', 'Invoice', readonly=True, required=True, ondelete='cascade')
    import_file = fields.Binary("Import File")
    import_filename = fields.Char("Import File Name")
    
    def btn_download_empty_template(self):
        return {
            "type": "ir.actions.act_url",
            "url": "/ai_mtme_account/static/src/docs/import_package_details_template.xlsx",
            "target": "self",
        }
    
    def btn_download_test_template(self):
        return {
            "type": "ir.actions.act_url",
            "url": "/ai_mtme_account/static/src/docs/import_package_details_example.xlsx",
            "target": "self",
        }
    
    def btn_import(self):
        self.ensure_one()
        
        if self.move_id.state != 'draft':
            raise UserError(_("The invoice needs to be on draft status to change the package details!"))
        
        import_data_base64 = base64.b64decode(self.import_file)
        
        try:
            file_stream = load_workbook(BytesIO(import_data_base64))
        except:
            _logger.exception("Import package details file compute exception.")
            raise UserError(_('File with unexpected format!'))
        
        sheet = file_stream._sheets[0]
        
        expected_headers = ['Package Number', 'Type of Package', 'UOM', 'Length', 'Width', 'Height', 
                            'Gross Weight (Kg)', 'Net Weight (Kg)', 'Line Product Code', 'Line Packed Quantity']
        
        for idx, header in enumerate(expected_headers):
            if sheet._cells[(1,idx+1)].value.strip() != expected_headers[idx]:
                raise UserError(_('File with unexpected format! Please download a template first form the wizard and use it to import the package details. Make sure to leave the headers of the file unchanged.'))
        
        products_env = self.env['product.product']
        uom_env = self.env['uom.uom']
        
        company = self.move_id.company_id
                
        package_details = []
        current_package_detail = None
        current_lines_data = []
        data_row = 2
        
        def add_package_details():
            nonlocal current_package_detail, current_lines_data
            
            if not current_lines_data:
                raise UserError(_("Package details without any lines set! row: %d") % (row[0], row_number))
            
            current_package_detail['package_detail_line_ids'] = [(0,0,line_data) for line_data in current_lines_data]
            
            package_details.append( (0,0,current_package_detail) )
            current_package_detail = None
            current_lines_data = []
        
        for row_number, row in enumerate(sheet.iter_rows(min_row=2, values_only=True), start=2):
            if row[0]:  # package details
                if current_package_detail:
                    add_package_details()
                    
                try:
                    package_number = int(row[0])
                except ValueError:
                    raise UserError(_("Package number can't be converted to integer! Received value: %s File row: %d") % (row[0], row_number))
                
                package_type = row[1]
                if not package_type:
                    raise UserError(_("Type of package required but not set!  File row: %d") % row_number)
                
                uom_name = row[2]
                if not uom_name:
                    raise UserError(_("UOM required but not set!  File row: %d") % row_number)
                uom = uom_env.search([('name','=',uom_name)], limit=1)
                if not uom:
                    raise UserError(_("UOM '%s' not found in the system!  File row: %d") % (uom_name, row_number))
                
                try:
                    length = round(float(row[3] or 0.0), 4)
                except ValueError:
                    raise UserError(_("Length can't be converted to a decimal! Received value: %s File row: %d") % (row[3], row_number))
                
                try:
                    width = round(float(row[4] or 0.0), 4)
                except ValueError:
                    raise UserError(_("Width can't be converted to a decimal! Received value: %s File row: %d") % (row[4], row_number))
                
                try:
                    height = round(float(row[5] or 0.0), 4)
                except ValueError:
                    raise UserError(_("Height can't be converted to a decimal! Received value: %s File row: %d") % (row[5], row_number))
                
                try:
                    weight_gross = round(float(row[6] or 0.0), 4)
                except ValueError:
                    raise UserError(_("Gross weight can't be converted to a decimal! Received value: %s File row: %d") % (row[6], row_number))
                
                try:
                    weight_net = round(float(row[7] or 0.0), 4)
                except ValueError:
                    raise UserError(_("Net weight can't be converted to a decimal! Received value: %s File row: %d") % (row[7], row_number))
                
                current_package_detail = {
                    'package_number': package_number,
                    'package_type': package_type,
                    'uom_id': uom.id,
                    'length': length,
                    'width': width,
                    'height': height,
                    'weight_gross': weight_gross,
                    'weight_net': weight_net,
                }
                
            elif row[8]:   # line details
                product_code = row[8]
                product = products_env.search([('default_code','=',product_code),('company_ids','=',company.id)])
                if not product:
                    raise UserError(_("Product with code %s not found in the system. File row: %d") % (product_code, row_number))
                if len(product) > 1:
                    raise UserError(_("%d Products were found in the system with the code %s. File row: %d") % (len(product), product_code, row_number))
                
                try:
                    product_qty = round(float(row[9] or 0.0), 2)
                except ValueError:
                    raise UserError(_("Line packed quantity can't be converted to a decimal! Received value: %s File row: %d") % (row[9], row_number))
                
                move_line = self.move_id.invoice_line_ids.filtered(lambda aml: aml.product_id == product)
                
                if not move_line:
                    raise UserError(_("The invoice has no product %s on its sale lines. File row: %d") % (product.display_name, row_number))
                if len(move_line) > 1:
                    raise UserError(_("The invoice has multiple sale lines with the product %s. The import of package details only works if there is only one sale line per product. If possible merge the sale lines and retry. File row: %d") % (product.display_name, row_number))
                
                current_lines_data.append({
                    'account_move_line_id': move_line.id,
                    'product_qty': product_qty,
                })
        
        if current_package_detail:
            add_package_details()
        else:
            raise UserError(_("The file has no package details, it is empty."))
        
        if self.move_id.package_detail_ids:
            self.move_id.package_detail_ids.unlink()
        
        self.move_id.write({'package_detail_ids': package_details})
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'message': _('Package details successfully imported.'),
                'type': 'success',
                'sticky': False,
                'next': {'type': 'ir.actions.act_window_close'},
            }
        }
    