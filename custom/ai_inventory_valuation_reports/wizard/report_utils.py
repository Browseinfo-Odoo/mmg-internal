# -*- coding: utf-8 -*-

from odoo import models


class XLSXStyleMixin(models.AbstractModel):
    _name = 'xlsx.style.mixin'
    _description = 'Reusable XLSX Format Mixin'
    
    def _get_xlsx_formats(self, workbook):
        return {
            'header': workbook.add_format({'bold': True, 'font_size': 14, 'align': 'center', 'valign': 'vcenter'}),
            'subheader': workbook.add_format({'bold': True, 'font_size': 12, 'align': 'center', 'valign': 'vcenter'}),
            'table_header': workbook.add_format({'bold': True, 'bg_color': '#D9D9D9', 'align': 'right', 'valign': 'vcenter'}),
            'label': workbook.add_format({'bold': True, 'bg_color': '#D9D9D9', 'align': 'left', 'valign': 'vcenter'}),
            'number': workbook.add_format({'num_format': '#,##0', 'valign': 'vcenter'}),
            'number_2dp': workbook.add_format({'num_format': '#,##0.00', 'valign': 'vcenter'}),
            'number_red': workbook.add_format({'num_format': '#,##0', 'valign': 'vcenter', 'font_color': 'red'}),
            'bold_number': workbook.add_format({'bold': True, 'num_format': '#,##0', 'bg_color': '#D9D9FF', 'valign': 'vcenter'}),
            'text': workbook.add_format({'valign': 'vcenter'}),
            'date_format': workbook.add_format({'num_format': 'dd/mm/yyyy', 'valign': 'vcenter'}),
            'red_text_format': workbook.add_format({'font_color': 'red', 'valign': 'vcenter'}),
            'hyperlink': workbook.add_format({'font_color': 'blue', 'underline': 1, 'valign': 'vcenter', }),
            'error': workbook.add_format({'font_color': 'red', 'bold': True, 'valign': 'vcenter', 'font_size': 18, 'align': 'center'}),
        }
    