# -*- coding: utf-8 -*-

from odoo import models
from odoo.tools import file_open

from PyPDF2 import PdfFileReader, PdfFileWriter
from io import BytesIO
import copy


class IrActionsReport(models.Model):
    _inherit = 'ir.actions.report'
    
    def _run_wkhtmltopdf(self, bodies, report_ref=False, header=None, footer=None, landscape=False, specific_paperformat_args=None, set_viewport_size=False):
        if self.env.company.country_id.code == 'IN' and report_ref in ('purchase.report_purchaseorder', 'ai_mtme_account.report_export_invoice'):
            add_mm_template = True            
            specific_paperformat_args = {
                'data-report-margin-top': 25,
                'data-report-header-spacing': 25,
                'data-report-margin-bottom': 25,
            }
        else:
            add_mm_template = False
        
        pdf_content = super()._run_wkhtmltopdf(bodies, report_ref=report_ref, header=header, footer=footer, landscape=landscape, specific_paperformat_args=specific_paperformat_args, set_viewport_size=set_viewport_size)
        
        if add_mm_template:
            input_pdf_buffer = BytesIO(pdf_content)
            input_pdf = PdfFileReader(input_pdf_buffer)
            output_pdf = PdfFileWriter()
            
            with file_open("ai_mtme_base/static/report_template/report_template.pdf", 'rb') as template_file:
                template_pdf = PdfFileReader(template_file)
                template_pdf_page = template_pdf.pages[0]
                
                for input_pdf_page in input_pdf.pages:
                    temp_writer = PdfFileWriter()
                    temp_writer.addPage(template_pdf_page)
                    temp_stream = BytesIO()
                    temp_writer.write(temp_stream)
                    temp_stream.seek(0)
                    temp_template_page = PdfFileReader(temp_stream).pages[0]
                    
                    temp_template_page.mergePage(input_pdf_page)
                    output_pdf.addPage(temp_template_page)
                
                output_pdf_buffer = BytesIO()
                output_pdf.write(output_pdf_buffer)
                pdf_content = output_pdf_buffer.getvalue()
                
                output_pdf_buffer.seek(0)
            
            input_pdf_buffer.close()
            output_pdf_buffer.close()
        
        return pdf_content
    