# -*- coding: utf-8 -*-

from odoo import models, api, _
from ..utils.pdf_templates import (
    PDF_BODY_STYLE,
    DEFAULT_PRIMARY_COLOR,
    DEFAULT_SECONDARY_COLOR,
)

from markupsafe import Markup, escape
import logging

_logger = logging.getLogger(__name__)


class AIAgent(models.Model):
    _inherit = 'ai.agent'
    
    @api.model
    def _get_pdf_colors(self, primary_color='', secondary_color=''):
        """Resolve PDF colors: use provided values, fall back to company
        document layout colors, then to hardcoded defaults.

        :param str primary_color: User-requested primary color (hex)
        :param str secondary_color: User-requested secondary color (hex)
        :return: Tuple of (primary, secondary) hex color strings
        :rtype: tuple[str, str]
        """
        company = self.env.company
        primary = primary_color or company.primary_color or DEFAULT_PRIMARY_COLOR
        secondary = secondary_color or company.secondary_color or DEFAULT_SECONDARY_COLOR
        return primary, secondary
    
    @api.model
    def _ai_generate_pdf(self, title, html_content, primary_color='', secondary_color='', include_header_footer=True):
        """Generate a PDF document from HTML content.
        
        Called by the AI tool. Renders HTML content through a QWeb template,
        converts to PDF via wkhtmltopdf, creates an ir.attachment, and
        collects the attachment ID for posting in the discuss channel.

        When include_header_footer is True the content is wrapped in
        web.external_layout (standard Odoo header/footer) with the Euro
        paperformat.  Otherwise a plain layout without header/footer is used.

        :param str title: Document title (used as heading and default filename)
        :param str html_content: HTML body content (no <html>/<body> wrapper)
        :param str primary_color: Optional primary hex color (e.g. '#3498db')
        :param str secondary_color: Optional secondary hex color
        :param bool include_header_footer: Include company header and footer
        :return: Success message string for the AI
        :rtype: str
        """
        safe_title = "".join(c if c.isalnum() or c in (' ', '-', '_') else '_' for c in title)
        filename = f"{safe_title.strip().replace(' ', '_')}.pdf"
        
        primary, secondary = self._get_pdf_colors(primary_color, secondary_color)
        
        if include_header_footer:
            report_ref = 'ai_ai_base.action_report_ai_pdf_hf'
            template = 'ai_ai_base.report_ai_pdf_hf_document'
        else:
            report_ref = 'ai_ai_base.action_report_ai_pdf_no_hf'
            template = 'ai_ai_base.report_ai_pdf_no_hf_document'
        
        pdf_bytes = self._render_pdf(report_ref, template, title, html_content, primary, secondary)
        
        attachment = self.env['ir.attachment'].sudo().create({
            'name': filename,
            'raw': pdf_bytes,
            'type': 'binary',
            'mimetype': 'application/pdf',
        })
        
        tool_attachments = self.env.context.get('ai_tool_attachment_ids')
        if tool_attachments is not None:
            tool_attachments.append(attachment.id)
        
        return (f"PDF document '{title}' has been generated successfully. Filename: {filename}")
    
    @api.model
    def _render_pdf(self, report_ref, template, title, html_content, primary_color, secondary_color):
        """Render a QWeb template to PDF through Odoo's report pipeline.

        :param str report_ref: XML ID of the ir.actions.report record
        :param str template: XML ID of the QWeb template to render
        :param str title: Document title
        :param str html_content: HTML body content
        :param str primary_color: Resolved primary hex color
        :param str secondary_color: Resolved secondary hex color
        :return: PDF file bytes
        :rtype: bytes
        """
        report = self.env['ir.actions.report']._get_report(report_ref)

        style = PDF_BODY_STYLE.format(primary_color=primary_color, secondary_color=secondary_color)
        body_content = Markup('{}<h1>{}</h1>{}').format(Markup(style), escape(title), Markup(html_content))
        
        html = self.env['ir.qweb']._render(template, {
            'company': self.env.company,
            'res_company': self.env.company,
            'report_type': 'pdf',
            'content': body_content,
        })
        
        bodies, res_ids, header, footer, specific_paperformat_args = report._prepare_html(str(html))
        
        return report._run_wkhtmltopdf(
            bodies=bodies,
            report_ref=report_ref,
            header=header,
            footer=footer,
            specific_paperformat_args=specific_paperformat_args,
        )
    
    def _generate_response_for_channel(self, mail_message, channel):
        """Override to collect and post tool-generated attachments."""
        tool_attachments = []
        self = self.with_context(ai_tool_attachment_ids=tool_attachments)

        super()._generate_response_for_channel(mail_message, channel)

        if tool_attachments:
            channel.sudo().message_post(
                author_id=self.partner_id.id,
                body='',
                message_type='comment',
                silent=True,
                subtype_xmlid='mail.mt_comment',
                attachment_ids=tool_attachments,
            )
