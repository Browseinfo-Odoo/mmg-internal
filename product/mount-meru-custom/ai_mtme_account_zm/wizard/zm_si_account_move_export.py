# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError
from odoo.tools.float_utils import float_round

import csv
import io
import base64


class ZmSiAccountMoveExport(models.TransientModel):
    _name = 'zm.si.account.move.export'
    _description = 'Invoices/Credit Notes Export For ZRA/SI Wizard'
    
    state = fields.Selection([('1','1'),('2','2')], 'State', readonly=True, required=True, default='1')
    moves_date = fields.Date('Transactions Date', required=True, default=fields.Date.context_today)
    
    petro_export_file = fields.Binary('Petro Export File', readonly=True)
    petro_export_filename = fields.Char('Petro File Name', readonly=True)
    
    lpg_export_file = fields.Binary('LPG Export File', readonly=True)
    lpg_export_filename = fields.Char('LPG File Name', readonly=True)
    
    lubes_export_file = fields.Binary('Lubes Export File', readonly=True)
    lubes_export_filename = fields.Char('Lubes File Name', readonly=True)
    
    def btn_generate_files(self):
        today = fields.Date.today()
        now = fields.Datetime.now()
        
        if self.moves_date > today:
            raise UserError(_('No future date allowed!'))
        
        petro_data = io.StringIO()
        petro_writer = csv.writer(petro_data, delimiter=',')
        
        lpg_data = io.StringIO()
        lpg_writer = csv.writer(lpg_data, delimiter=',')
        
        lubes_data = io.StringIO()
        lubes_writer = csv.writer(lubes_data, delimiter=',')
        
        files_headers = ['OriginatingSystem', 'Invoice Number', 'Date', 'Subtotal', 'VAT', 'Total', 'User Name', 'Customer No', 'Customer Name', 'Local PO Number', 'Customer TPIN', 'Email / Phone Number', 'RD Payment', 'Rate', 'Detail No', 'Stock No', 'Code', 'Package Code', 'UoM', 'Price Factor', 'Item Description', 'Category Code', 'Supplied Category', 'Tax Code', 'VAT %', 'Qty', 'Unit Price', 'VAT Amount', 'Discount Amount', 'Total Amount']
        petro_writer.writerow(files_headers)
        lpg_writer.writerow(files_headers)
        lubes_writer.writerow(files_headers)
        
        invoices = self.env['account.move'].sudo().search([
            ('company_id','=',self.env.company.id),
            ('date','=',self.moves_date),
            ('state','=','posted'),
            ('move_type','in',('out_invoice',)),
        ], order='invoice_date, id')
        
        for invoice in invoices:
            for idx, invoice_line in enumerate(invoice.invoice_line_ids.filtered(lambda invl: invl.display_type == 'product'), start=1):
                prd = invoice_line.product_id
                
                if prd.categ_id.division == 'Petro':
                    writer = petro_writer
                elif prd.categ_id.division == 'LPG':
                    writer = lpg_writer
                elif prd.categ_id.division == 'Lubes':
                    writer = lubes_writer
                else:
                    continue
                
                tax = invoice_line.tax_ids and invoice_line.tax_ids[0] or None
                
                if tax:
                    if tax.price_include:
                        gross_price_unit_without_disc = invoice_line.price_unit
                        
                    else:
                        gross_price_unit_without_disc = invoice_line.tax_ids.compute_all(
                            invoice_line.price_unit,
                            quantity=1.0,
                            currency=invoice.currency_id,
                            product=prd,
                            partner=invoice.partner_id,
                            is_refund=invoice_line.is_refund,
                        )['total_included']
                        
                        diff = (gross_price_unit_without_disc * invoice_line.quantity) - (invoice_line.price_total / (1-(invoice_line.discount/100)))
                        if diff:
                            gross_price_unit_without_disc += (diff / invoice_line.quantity)
                    
                    total_without_discount = invoice_line.discount and (gross_price_unit_without_disc * invoice_line.quantity) or 0.0
                    line_discount_amount = total_without_discount - invoice_line.price_total
                    
                else:
                    gross_price_unit_without_disc = invoice_line.price_unit
                    line_discount_amount = 0.0
                
                gross_price_unit_without_disc = self._convert_float_to_send(gross_price_unit_without_disc)
                line_discount_amount = self._convert_float_to_send(line_discount_amount)
                
                writer.writerow([
                    'Odoo',  # OriginatingSystem
                    invoice.name,  # Invoice Number
                    invoice.invoice_date.strftime("%d %b %Y"),  # Date
                    f'{invoice.amount_untaxed:g}',  # Subtotal
                    f'{invoice.amount_tax:g}',  # VAT
                    f'{invoice.amount_total:g}',  # Total
                    invoice.create_uid.name or self.env.user.name,  # User Name
                    invoice.partner_id.ref or str(invoice.partner_id.id),  # Customer No
                    invoice.partner_id.name,  # Customer Name
                    '',   # Local PO Number
                    invoice.partner_id.vat or '',   # Customer TPIN
                    invoice.partner_id.phone or invoice.partner_id.mobile or invoice.partner_id.email or '',  # Email / Phone Number
                    invoice.currency_id.name,  # RD Payment
                    '1' if invoice.currency_id.name == 'ZMW' else invoice.invoice_currency_rate,  # Rate
                    str(idx),  # Detail No
                    '',  # Stock No
                    prd.zm_cis_code or '',   # Code
                    prd.zm_cis_package_code or '',   # Package Code
                    prd.zm_cis_uom_code or '',   # UoM
                    prd.zm_cis_price_factor or '',   # Price Factor
                    prd.display_name,   # Item Description
                    prd.zm_cis_class_code or '',   # Category Code
                    prd. zm_supp_categ_code or '',   # Supplied Category
                    'A' if tax and tax.amount == 16 else 'C1',   # Tax Code
                    tax and f'{tax.amount:g}' or '0',   # VAT %
                    f'{invoice_line.quantity:g}',   # Qty
                    f'{gross_price_unit_without_disc:g}',   # Unit Price
                    f'{(invoice_line.price_total - invoice_line.price_subtotal):g}',    # VAT Amount
                    f'{line_discount_amount:g}',   # Discount Amount
                    f'{invoice_line.price_total:g}',    # Total Amount
                ])
        
        petro_data.seek(0)
        petro_generated_file = petro_data.read()
        petro_data.close()
        
        lpg_data.seek(0)
        lpg_generated_file = lpg_data.read()
        lpg_data.close()
        
        lubes_data.seek(0)
        lubes_generated_file = lubes_data.read()
        lubes_data.close()
        
        if self.moves_date == today:
            file_datetime_txt = now.strftime("%d%m%Y%H%M%S")
        else:
            file_datetime_txt = self.moves_date.strftime("%d%m%Y235959")
        
        self.write({
            'state': '2',
            'petro_export_file': base64.b64encode(petro_generated_file.encode()),
            'petro_export_filename': f'Odoo_Petro_{file_datetime_txt}.csv',
            'lpg_export_file': base64.b64encode(lpg_generated_file.encode()),
            'lpg_export_filename': f'Odoo_LPG_{file_datetime_txt}.csv',
            'lubes_export_file': base64.b64encode(lubes_generated_file.encode()),
            'lubes_export_filename': f'Odoo_Lubes_{file_datetime_txt}.csv',
        })
        
        return {
            "name": _("Export Sales For Smart Invoice"),
            "type": "ir.actions.act_window",
            "res_model": "zm.si.account.move.export",
            "view_mode": "form",
            "target": "new",
            "res_id": self.id,
        }
    
    def _convert_float_to_send(self, val, round_dec_cases=2):
        if val:
            exponent = (10 ** round_dec_cases)
            return int(float_round(float_round(val, round_dec_cases) * exponent, 0)) / exponent
        else:
            return 0.0
    