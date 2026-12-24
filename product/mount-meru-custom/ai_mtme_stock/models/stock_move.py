# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError


class StockMoveLine(models.Model):
    _inherit = "stock.move.line"

    actual_date_source = fields.Date(related="move_id.actual_date_source", store=True)
    

class StockMove(models.Model):
    _inherit = "stock.move"
    
    weight_expected = fields.Float('Weight Expected', digits='Product Unit of Measure', compute='_compute_weight_expected', store=True)
    weight_uom_id = fields.Many2one('uom.uom', 'Weight UoM', default=lambda self: self.env.ref('uom.product_uom_ton', raise_if_not_found=False))
    
    @api.depends('quantity', 'product_id.weight', 'weight_uom_id')
    def _compute_weight_expected(self):
        sys_base_weight = self.env['product.template']._get_weight_uom_id_from_ir_config_parameter()
        uom_env = self.env['uom.uom']
        
        for stk_mv in self:
            if stk_mv.weight_uom_id and stk_mv.quantity and stk_mv.product_id.weight:
                stk_mv.weight_expected = sys_base_weight._compute_quantity(stk_mv.product_id.weight * stk_mv.quantity, stk_mv.weight_uom_id, raise_if_failure=False)
            else:
                stk_mv.weight_expected = False
    
    @api.onchange("product_id")
    def _onchange_product_id_to_set_weight_uom_id(self):
        if self.product_id.weight_uom_id:
            self.weight_uom_id = self.product_id.weight_uom_id
    
    def _get_source_document_actual_date(self):  # to be inherited by ai_mtme_mrp
        self.ensure_one()
        return self.picking_id.actual_date
    
    def _action_done(self, cancel_backorder=False):
        for stk_mv in self:
            actual_date = stk_mv._get_source_document_actual_date()
            if actual_date and stk_mv.actual_date_source != actual_date:
                stk_mv.actual_date_source = actual_date
        
        for stk_mv in self:
            if stk_mv.product_id.transport_limit > 0.0 and stk_mv.picking_id:
                qty = stk_mv.quantity
                if stk_mv.product_uom != stk_mv.product_id.uom_id:
                    qty = stk_mv.product_id.uom_id._compute_quantity(qty, stk_mv.product_uom)
                
                if qty > stk_mv.product_id.transport_limit:
                    raise UserError(_("The product '%s' has a transportation maximum limit amount of %s! Please correct the quantity being transported and create a backorder if necessary.") % (stk_mv.product_id.display_name, f'{stk_mv.product_id.transport_limit:g}{stk_mv.product_id.uom_name}'))
        
        return super()._action_done(cancel_backorder=cancel_backorder)
    
    def _get_new_picking_values(self):
        vals = super()._get_new_picking_values()
        
        if vals.get('origin'):
            origin_picking = self.env['stock.picking'].search([('name','=',vals['origin'])])
            
            if origin_picking:
                vals.update({
                    'offload_pick': True,
                    
                    'x_studio_vehicle_no': origin_picking.x_studio_vehicle_no.id,
                    'trailer_no': origin_picking.trailer_no,
                    'driver_name': origin_picking.driver_name,
                    'transporter_name': origin_picking.transporter_name,
                    'sm_ss_name': origin_picking.sm_ss_name,
                    'tt_in_time': origin_picking.tt_in_time,
                    'tt_out_time': origin_picking.tt_out_time,
                    'offloading_start_time': origin_picking.offloading_start_time,
                    'offloading_end_time': origin_picking.offloading_end_time,
                    
                    'fuel_delivery_ids': [(0,0,{
                        'product_id': fd.product_id.id,
                        'compartment': fd.compartment,
                        'seal': fd.seal,
                        'volume_in': fd.volume_in,
                        'density_in': fd.density_in,
                        'temperature_in': fd.temperature_in,
                    }) for fd in origin_picking.fuel_delivery_ids]
                })
        
        return vals
    
    def _generate_valuation_lines_data(self, *args, **kwargs):  # adds cc to stock valuation if pick has project set
        data = super()._generate_valuation_lines_data(*args, **kwargs)
        
        if self.picking_id.project_id.account_id:
            if data.get('credit_line_vals') and not data['credit_line_vals'].get('analytic_distribution') \
            and data['credit_line_vals'].get('account_id') \
            and self.env['account.account'].sudo().browse(data['credit_line_vals']['account_id']).account_type in ('income', 'income_other', 'expense', 'expense_depreciation', 'expense_direct_cost'):
                data['credit_line_vals']['analytic_distribution'] = {self.picking_id.project_id.account_id.id: 100.0}
            
            if data.get('debit_line_vals') and not data['debit_line_vals'].get('analytic_distribution') \
            and data['debit_line_vals'].get('account_id') \
            and self.env['account.account'].sudo().browse(data['debit_line_vals']['account_id']).account_type in ('income', 'income_other', 'expense', 'expense_depreciation', 'expense_direct_cost'):
                data['debit_line_vals']['analytic_distribution'] = {self.picking_id.project_id.account_id.id: 100.0}
        
        return data
    
    def _get_accounting_data_for_valuation(self):
        self.ensure_one()
        return super(StockMove, self.with_context(move_partner=self.partner_id))._get_accounting_data_for_valuation()
    
    def _prepare_account_move_vals(self, *args, **kwargs):
        ret = super()._prepare_account_move_vals(*args, **kwargs)
        ret['picking_20d_id'] = self.picking_id.id
        return ret
    