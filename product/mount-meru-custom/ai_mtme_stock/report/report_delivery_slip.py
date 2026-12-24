# -*- coding: utf-8 -*-

from collections import defaultdict

from odoo import api, models, _
from odoo.exceptions import UserError


class LubesDeliverySlipReport(models.AbstractModel):
    _name = 'report.ai_mtme_stock.lubes_delivery_slip_report'
    _template = 'ai_mtme_stock.lubes_delivery_slip_report'
    _description = 'Lubes Delivery Slip Report'

    @api.model
    def _get_report_values(self, docids, data=None):
        docs = self.env['stock.picking'].browse(docids)
        
        for doc in docs:
            doc.lubes_slip_print_count += 1
        
        report_name = 'ai_mtme_stock.lubes_delivery_slip_report'
        report = self.env['ir.actions.report']._get_report_from_name(report_name)
        return {
            'doc_ids': docids,
            'doc_model': report.model,
            'docs': self.env[report.model].browse(docids)
        }
        

class PetroleumDeliverySlipReport(models.AbstractModel):
    _name = 'report.ai_mtme_stock.petroleum_delivery_slip_report'
    _template = 'ai_mtme_stock.petroleum_delivery_slip_report'
    _description = 'Petroleum Delivery Slip Report'

    @api.model
    def _get_report_values(self, docids, data=None):
        docs = self.env['stock.picking'].browse(docids)
        fuel_parameters = defaultdict(dict)
        
        for doc in docs:
            if not doc.fuel_product_ids and not self.env.context.get('studio'):
                raise UserError(_("The shipment has no fuel products."))
            
            doc.petroleum_slip_print_count += 1

        report_name = 'ai_mtme_stock.petroleum_delivery_slip_report'
        report = self.env['ir.actions.report']._get_report_from_name(report_name)
        fuel_moves = docs.mapped('move_ids_without_package').filtered(lambda mv: mv.product_id.product_type == 'Fuel')
        
        return {
            'doc_ids': fuel_moves.ids,
            'doc_model': report.model,
            'docs': fuel_moves
        }