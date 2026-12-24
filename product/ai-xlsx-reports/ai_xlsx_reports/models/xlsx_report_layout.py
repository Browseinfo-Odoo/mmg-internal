# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError
from odoo.tools.rendering_tools import parse_inline_template, render_inline_template

from ast import literal_eval


class XlsxReportLayout(models.Model):
    _name = 'xlsx.report.layout'
    _description = 'Excel Report Layout'
    _inherit = ['mail.thread']
    
    name = fields.Char('Name', required=True)
    model_id = fields.Many2one('ir.model', 'Model', required=True, ondelete='cascade')
    domain = fields.Char(string="Domain", required=True, default='[]')
    col_ids = fields.One2many('xlsx.report.layout.col', 'layout_id', 'Columns', copy=True)
    report_id = fields.Many2one('ir.actions.report', 'Report', readonly=True)
    
    model_name = fields.Char(related='model_id.model', readonly=True)
    
    @api.model_create_multi
    def create(self, vals_list):
        rep_layouts = super().create(vals_list)
        
        for rep_layout in rep_layouts:
            if not rep_layout.report_id:
                rep_layout.report_id = self.env['ir.actions.report'].sudo().create({
                    'name': rep_layout.name,
                    'model': 'xlsx.report.layout',
                    'report_type': 'xlsx',
                    'report_name': 'ai_xlsx_reports.report_layout',
                    'report_file': 'ai_xlsx_reports.report_layout',
                    'binding_type': 'report',
                    'print_report_name': False,
                })
        
        return rep_layouts
    
    def unlink(self):
        self.sudo().report_id.unlink()
        return super().unlink()
    
    def download_report(self):
        self.ensure_one()
        return self.report_id.report_action(self)
    
    def _get_records(self, record_ids=None):
        self.ensure_one()
        
        records_env = self.env[self.model_name]
        
        if record_ids:
            return records_env.browse(record_ids)
        else:
            return records_env.search(literal_eval(self.domain))
    

class XlsxReportLayoutCol(models.Model):
    _name = 'xlsx.report.layout.col'
    _description = 'Excel Report Layout Column'
    _order = 'sequence, id'
    
    layout_id = fields.Many2one('xlsx.report.layout', 'Report Layout', required=True, ondelete='cascade')
    col_code = fields.Char('Column Code', required=True, default="{{ record.display_name or '-Undefined-' }}")
    name = fields.Char('Column Header', required=True)
    sequence = fields.Integer("Sequence")
    
    @api.constrains('col_code', 'layout_id.model_id')
    def _check_account_type_unique_current_year_earning(self):
        cache = {}
        
        for rep_col in self:
            layout = rep_col.layout_id
            
            if layout.id not in cache:
                cache[layout.id] = self.env[layout.model_name].search(literal_eval(layout.domain), order='id DESC', limit=1)
            record = cache[layout.id]
            
            try:
                rep_col._get_rendered_text(record)
            except Exception as exp:
                raise ValidationError(str(exp))
    
    def _get_rendered_text(self, record, extra_variables=None, template_instructions=None):
        self.ensure_one()
        
        if not template_instructions:
            template_instructions = parse_inline_template(self.col_code)
        
        variables = {
            'record': record,
        }
        if extra_variables:
            variables.update(extra_variables)
        
        return render_inline_template(template_instructions, variables)
    

class XlsxReportLayoutReport(models.AbstractModel):
    _name = 'report.ai_xlsx_reports.report_layout'
    _inherit = 'report.report_xlsx.abstract'
    _description = 'Layout Report'
    
    def generate_xlsx_report(self, workbook, data, report_layout):
        sheet = workbook.add_worksheet(report_layout.name)
        bold = workbook.add_format({'bold': True})
        
        report_records = report_layout._get_records(data.get('record_ids'))
        
        for col_idx, rep_col in enumerate(report_layout.col_ids):
            sheet.write(0, col_idx, rep_col.name, bold)
            
            col_ti = parse_inline_template(rep_col.col_code)
            
            for row_idx, record in enumerate(report_records, start=1):
                col_val = rep_col._get_rendered_text(record, template_instructions=col_ti)
                sheet.write(row_idx, col_idx, col_val)
        
        sheet.autofit()
    