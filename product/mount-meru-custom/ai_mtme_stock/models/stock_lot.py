# -*- coding: utf-8 -*-

from odoo import models, _
from odoo.exceptions import UserError


class StockLot(models.Model):
    _inherit = 'stock.lot'
    
    def action_revaluation(self):
        if not self:
            raise UserError(_("Select an existing lot/serial number to be reevaluated"))
        
        self.ensure_one()
        ctx = dict(self._context, default_lot_id=self.id, default_company_id=self.env.company.id)
        return {
            'name': _("Lot/Serial number Revaluation"),
            'view_mode': 'form',
            'res_model': 'stock.valuation.layer.revaluation.req',
            'view_id': self.env.ref('ai_mtme_stock.stock_valuation_layer_revaluation_req_form').id,
            'type': 'ir.actions.act_window',
            'context': ctx,
            'target': 'current'
        }
    