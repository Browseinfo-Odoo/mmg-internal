# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from odoo.tools.float_utils import float_compare

from markupsafe import Markup
from datetime import date, timedelta


class Picking(models.Model):
    _inherit = "stock.picking"
    
    fuel_product_ids = fields.Many2many('product.product', string='Fuel Products', compute='_compute_fuel_product_ids')
    fuel_delivery_ids = fields.One2many('fuel.delivery', 'picking_id', 'Fuel Parameters', copy=False)
    lubes_slip_print_count = fields.Integer('No. Lubes Slip Printed', default=0, copy=False)
    petroleum_slip_print_count = fields.Integer('No. Petroleum Slip Printed', default=0, copy=False)
    x_studio_vehicle_no = fields.Many2one('fleet.vehicle', 'Truck No.')
    trailer_no = fields.Char('Trailer No.')
    driver_name = fields.Char('Driver Name')
    transporter_name = fields.Char("Transporter Name")
    tt_in_time = fields.Float("TT in Time")
    tt_out_time = fields.Float("TT out Time")
    offloading_start_time = fields.Float("Offloading Start Time")
    offloading_end_time = fields.Float("Offloading End Time")
    sm_ss_name = fields.Char('SM/SS Name')
    offload_pick = fields.Boolean('Off-Load Pick', readonly=True, copy=False)
    
    weight_expected = fields.Float('Weight Expected', digits='Product Unit of Measure', compute='_compute_weight_expected', store=True)
    weight_uom_id = fields.Many2one('uom.uom', 'Weight UoM', default=lambda self: self.env.ref('uom.product_uom_ton', raise_if_not_found=False))
    
    # to be removed once ai_retrospective_cogs is installed
    effective_date_done = fields.Date("Actual Delivered/Received", copy=False, help="Actual date that the goods were delivered/received.")
    
    company_country_code = fields.Char(related='company_id.country_id.code', string='Company Country Code')
    
    @api.depends('move_ids_without_package.weight_expected', 'weight_uom_id')
    def _compute_weight_expected(self):
        for pick in self:
            pick.weight_expected = 0.0
            
            if pick.weight_uom_id:
                for stk_mv in pick.move_ids_without_package:
                    if stk_mv.weight_uom_id:
                        pick.weight_expected += stk_mv.weight_uom_id._compute_quantity(stk_mv.weight_expected, pick.weight_uom_id, raise_if_failure=False)
    
    @api.depends('move_ids_without_package')
    def _compute_fuel_product_ids(self):
        for pick in self:
            pick.fuel_product_ids = pick.move_ids_without_package.mapped('product_id').filtered(lambda prd: prd.product_type == 'Fuel')
    
    def _compute_display_name(self):
        super()._compute_display_name()
        
        if self.env.context.get('show_20d_preffix'):
            for pick in self:
                pick.display_name += _(' – 20 Degree Fuel Gain/Loss')
    
    def get_fuel_parameter(self, product_id):
        self.ensure_one()
        res = self.fuel_delivery_ids.filtered(lambda param: param.product_id.id == product_id)
        return res[0] if res else self.env['fuel.delivery']
    
    def action_detailed_operations(self, *args, **kwargs):
        action = super().action_detailed_operations(*args, **kwargs)
        action['domain'] = [('id', 'in', self.move_ids.move_line_ids.ids)]
        return action
    
    def _action_done(self):
        fd_env = self.env['fuel.delivery']
        
        today = date.today()
        limit_days_ago = today - timedelta(days=360)
        
        for pick in self:
            if not self._context.get('avoid_pick_fuel_details_check'):
                fuel_delivery_products = pick.fuel_delivery_ids.mapped('product_id')
                
                for move in pick.move_ids_without_package:
                    if move.product_id.product_type == 'Fuel' and move.product_id not in fuel_delivery_products:
                        raise ValidationError(_("Fuel product %s missing the fuel parameters set!") % move.product_id.display_name)
                
                for fd in pick.fuel_delivery_ids:
                    if pick.picking_type_code != 'internal' or not pick.offload_pick:
                        if not fd.volume_in:
                            raise ValidationError(_("Loading volume missing on the fuel parameters!"))
                        
                        fd_env._validate_temperature(fd.temperature_in)
                        fd_env._validate_density(fd.density_in)
                    
                    if (pick.picking_type_code != 'internal' or pick.offload_pick) and not self._context.get('avoid_offload_pick_fuel_details_check'):
                        if not fd.volume_out:
                            raise ValidationError(_("Off-Loading volume missing on the fuel parameters!"))
                        
                        fd_env._validate_temperature(fd.temperature_out)
                        fd_env._validate_density(fd.density_out)
                
                if pick.picking_type_code != 'internal' and pick.picking_type_id.validate_fuel_volume:
                    uom_precision = self.env['decimal.precision'].precision_get('Product Unit of Measure')
                    
                    for product, pick_product_moves in pick.move_ids_without_package.grouped('product_id').items():
                        if product.product_type == 'Fuel':
                            product_total_volume = sum(pick_product_moves.mapped('quantity'))
                            
                            if pick.picking_type_code == 'incoming':
                                volume_out = sum(pick.fuel_delivery_ids.filtered(lambda fd: fd.product_id == product).mapped('volume_out'))
                                if float_compare(volume_out, product_total_volume, precision_digits=uom_precision):
                                    raise ValidationError(_("The off-loading fuel volume of product '%s' (currently at %sL) needs to be the same as the quantity/volume of fuel being received (%sL)!") % (product.display_name, f"{volume_out:g}", f"{product_total_volume:g}"))
                            elif pick.picking_type_code == 'outgoing':
                                volume_in = sum(pick.fuel_delivery_ids.filtered(lambda fd: fd.product_id == product).mapped('volume_in'))
                                if float_compare(volume_in, product_total_volume, precision_digits=uom_precision):
                                    raise ValidationError(_("The loading fuel volume of product '%s' (currently at %sL) needs to be the same as the quantity/volume of fuel being being processed in this delivery (%sL)!") % (product.display_name, f"{volume_in:g}", f"{product_total_volume:g}"))
                
            if not pick.picking_type_id.is_customer_return and pick.picking_type_code == 'incoming' and pick._validate_incoming_po_so_link() == False and not pick.return_id:
                raise ValidationError(_("The incoming shipment '%s' doesn't have any purchase (or sale refund/return) linked to it! This is a system requirement. Cancel the delivery and make sure to create it from a purchase order.") % pick.name)
        
        for pick in self:
            pick._generate_fuel_variance_entry()
            
            if pick.partner_id:
                pick.move_ids.write({'partner_id': pick.partner_id.id})
        
        return super()._action_done()
    
    def _validate_incoming_po_so_link(self): # to be unherited by ai_mtme_purchase and ai_mtme_sale
        self.ensure_one()
        return None
    
    def _generate_fuel_variance_entry(self):
        self.ensure_one()
        
        if self.picking_type_code not in ('incoming', 'internal'):
            return
        
        if self.picking_type_code == 'internal' and not self.offload_pick:
            return
        
        if not self.fuel_delivery_ids:
            return
        
        company = self.company_id
        
        if not company.fuel_journal_id:
            return
        
        analytic_distribution = {str(ac.id): 100.0 for ac in company.fuel_analytic_acccount_ids}
        
        line_vals = []
        
        for fuel_delivery in self.fuel_delivery_ids:
            po_line = self.move_ids.filtered(lambda mv: mv.product_id == fuel_delivery.product_id).purchase_line_id
            if po_line:
                unit_cost = po_line[0].price_unit
                currency = po_line[0].currency_id
            else:
                unit_cost = fuel_delivery.product_id.standard_price
                currency = company.currency_id
            
            # Gain/Loss Abnormal
            if fuel_delivery.claimable_loss and company.fuel_abnormal_credit_account_id and company.fuel_abnormal_debit_account_id:
                claimable_loss_amount = currency.round(fuel_delivery.claimable_loss * unit_cost)
                line_vals += [
                    {'account_id': company.fuel_abnormal_debit_account_id.id, 'name': _('Gain/Loss Abnormal'), 'amount_currency': claimable_loss_amount, 'analytic_distribution': analytic_distribution, 'currency_id': currency.id},
                    {'account_id': company.fuel_abnormal_credit_account_id.id, 'name': _('Gain/Loss Abnormal'), 'amount_currency': claimable_loss_amount * -1, 'analytic_distribution': analytic_distribution, 'currency_id': currency.id},
                ]
            
            # Gain/Loss Normal
            if fuel_delivery.volume_gain_loss_normal and company.fuel_normal_credit_account_id and company.fuel_normal_debit_account_id:
                volume_gain_loss_normal_amount = currency.round(fuel_delivery.volume_gain_loss_normal * unit_cost)
                line_vals += [
                    {'account_id': company.fuel_normal_debit_account_id.id, 'name': _('Gain/Loss Normal'), 'amount_currency': volume_gain_loss_normal_amount, 'analytic_distribution': analytic_distribution, 'currency_id': currency.id},
                    {'account_id': company.fuel_normal_credit_account_id.id, 'name': _('Gain/Loss Normal'), 'amount_currency': volume_gain_loss_normal_amount * -1, 'analytic_distribution': analytic_distribution, 'currency_id': currency.id},
                ]
            
            # Temperature Variance
            if fuel_delivery.temperature_variance and company.fuel_temp_var_credit_account_id and company.fuel_temp_var_debit_account_id:
                temperature_variance_amount = currency.round(fuel_delivery.temperature_variance * unit_cost)
                line_vals += [
                    {'account_id': company.fuel_temp_var_debit_account_id.id, 'name': _('Temperature Variance'), 'amount_currency': temperature_variance_amount, 'analytic_distribution': analytic_distribution, 'currency_id': currency.id},
                    {'account_id': company.fuel_temp_var_credit_account_id.id, 'name': _('Temperature Variance'), 'amount_currency': temperature_variance_amount * -1, 'analytic_distribution': analytic_distribution, 'currency_id': currency.id},
                ]
            
            # Claimable Variance
            claimable_variance = currency.round(fuel_delivery.volume_gain_loss_at_20 - fuel_delivery.volume_gain_loss_normal)
            if claimable_variance > 0.0 and company.fuel_claim_var_credit_account_id and company.fuel_claim_var_debit_account_id:
                line_vals += [
                    {'account_id': company.fuel_claim_var_debit_account_id.id, 'name': _('Claimable Variance'), 'amount_currency': claimable_variance, 'analytic_distribution': analytic_distribution, 'currency_id': currency.id},
                    {'account_id': company.fuel_claim_var_credit_account_id.id, 'name': _('Claimable Variance'), 'amount_currency': claimable_variance * -1, 'analytic_distribution': analytic_distribution, 'currency_id': currency.id},
                ]
        
        if line_vals:
            entry = self.env['account.move'].sudo().create({
                'company_id': company.id,
                'currency_id': currency.id,
                'move_type': 'entry',
                'ref': f'20 Degree Fuel Gain/Loss',
                'date': self.actual_date or (self.date_done and self.date_done.date()) or fields.Date.today(),
                'journal_id': company.fuel_journal_id.id,
                'line_ids': [(0,0,lvals) for lvals in line_vals],
                'picking_20d_id': self.id,
            })
            entry._post()
            
            self.message_post(body=Markup(_('Fuel variance entry created: %s') % entry._get_html_link(title=entry.name)))
            entry.message_post(body=Markup(_('Fuel variance entry created by: %s') % self._get_html_link()))
        