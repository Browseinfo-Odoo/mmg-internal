# -*- coding: utf-8 -*-

from odoo import models, fields


class AccountMove(models.Model):
    _inherit = 'account.move'
    
    last_picking_id = fields.Many2one('stock.picking', 'Last Picking', compute='_compute_last_picking_id')
    
    def _compute_last_picking_id(self):
        for acc_mv in self:
            mv_picks = acc_mv.line_ids.sale_line_ids.move_ids.picking_id | acc_mv.line_ids.purchase_line_id.move_ids.picking_id
            acc_mv.last_picking_id = mv_picks and mv_picks.sorted('id')[-1] or False
    
    def _get_name_invoice_report(self):
        if self.company_id.country_id.code == 'ZW' and self.move_type in ('out_invoice', 'out_refund'):
            return 'ai_mtme_account_zw.report_invoice_document'
        return super()._get_name_invoice_report()
    