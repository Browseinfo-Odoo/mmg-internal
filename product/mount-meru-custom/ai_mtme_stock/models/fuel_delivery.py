# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class FuelDelivery(models.Model):
    _name = "fuel.delivery"
    _description = "Fuel Delivery Details"
    _order = 'picking_date DESC'
    
    picking_id = fields.Many2one('stock.picking', 'Picking', ondelete='cascade')
    product_id = fields.Many2one('product.product', 'Fuel Product', required=True, ondelete='cascade')
    compartment = fields.Char('Compartment', copy=False)
    seal = fields.Char('Seal', copy=False)
    bl_number = fields.Char('BL Number', help="Bill of lading number", copy=False)
    lot_id = fields.Many2one('stock.lot', 'Lot Number', copy=False, domain="[('product_id','=',product_id)]")
    volume_in = fields.Float('Volume (Loading)', copy=False)
    volume_out = fields.Float('Volume (Off-Loading)', copy=False)
    density_in = fields.Float('Density (Loading)', digits=(16, 4), copy=False, aggregator="avg")
    density_out = fields.Float('Density (Off-Loading)', digits=(16, 4), copy=False, aggregator="avg")
    temperature_in = fields.Float('Temperature (Loading)', digits=(16, 1), copy=False, aggregator="avg")
    temperature_out = fields.Float('Temperature (Off-Loading)', digits=(16, 1), copy=False, aggregator="avg")
    
    volume_in_correction_factor = fields.Float('Load 20°C Factor', compute='_compute_volume_in_correction_factor', store=True, help="Load 20°C Correction Factor", digits=(16, 5), aggregator="avg")
    volume_in_at_20 = fields.Float('Loaded 20D', compute='_compute_volume_in_at_20', store=True, help="Load volume at 20°C")  # A
    volume_out_correction_factor = fields.Float('Off-Load 20°C Factor', compute='_compute_volume_out_correction_factor', store=True, help="Off-Load 20°C Correction Factor", digits=(16, 5), aggregator="avg")
    volume_out_at_20 = fields.Float('Offloaded 20D', compute='_compute_volume_out_at_20', store=True, help="Off-Load volume at 20°C")  # B
    volume_gain_loss_at_20 = fields.Float('Gain/Loss 20D', compute='_compute_volume_gain_loss_at_20', store=True)  # C
    volume_gain_loss_normal = fields.Float('Gain/Loss Normal', compute='_compute_volume_gain_loss_normal', store=True)  # D
    claimable_loss = fields.Float('Gain/Loss Abnormal', compute='_compute_claimable_loss', store=True) # E
    billed_received_variance = fields.Float('Billed Vs Received Var', compute='_compute_billed_received_variance', store=True) # F
    temperature_variance = fields.Float('Temp Var', compute='_compute_temperature_variance', store=True) # G
    
    picking_state = fields.Selection(related='picking_id.state', string="Delivery State", store=True, readonly=True)
    picking_date = fields.Date('Delivery Date', compute='_compute_picking_date', store=True)
    
    weight_mt_in = fields.Float('Weight (MT)', compute='_compute_weight_mt_in')
    
    @api.depends('density_in', 'volume_in_at_20')
    def _compute_weight_mt_in(self):
        for fd in self:
            fd.weight_mt_in = (fd.density_in - 0.0011) * fd.volume_in_at_20
    
    @api.depends('picking_state')
    def _compute_picking_date(self):
        for fd in self:
            if fd.picking_state == 'done':
                fd.picking_date = (fd.picking_id.date_done or fields.Datetime.now()).date()
            else:
                fd.picking_date = (fd.picking_id.scheduled_date or fields.Datetime.now()).date()
    
    @api.depends('temperature_in', 'density_in')
    def _compute_volume_in_correction_factor(self):
        fdf_env = self.env['fuel.density.factor.59']
        
        for fd in self:
            if fd.temperature_in and fd.density_in:
                fd.volume_in_correction_factor = fdf_env.calc_correction_factor(fd.temperature_in, fd.density_in)
            else:
                fd.volume_in_correction_factor = 0.0
    
    @api.depends('volume_in', 'volume_in_correction_factor')
    def _compute_volume_in_at_20(self):
        for fd in self:
            if fd.volume_in and fd.volume_in_correction_factor:
                fd.volume_in_at_20 = fd.volume_in * fd.volume_in_correction_factor
            else:
                fd.volume_in_at_20 = 0.0
    
    @api.depends('temperature_out', 'density_out')
    def _compute_volume_out_correction_factor(self):
        fdf_env = self.env['fuel.density.factor.59']
        
        for fd in self:
            if fd.temperature_out and fd.density_out:
                fd.volume_out_correction_factor = fdf_env.calc_correction_factor(fd.temperature_out, fd.density_out)
            else:
                fd.volume_out_correction_factor = 0.0
    
    @api.depends('volume_out', 'volume_out_correction_factor')
    def _compute_volume_out_at_20(self):
        for fd in self:
            if fd.volume_out and fd.volume_out_correction_factor:
                fd.volume_out_at_20 = fd.volume_out * fd.volume_out_correction_factor
            else:
                fd.volume_out_at_20 = 0.0
    
    @api.depends('volume_in_at_20', 'volume_out_at_20')
    def _compute_volume_gain_loss_at_20(self):
        for fd in self:
            if fd.volume_in_at_20 and fd.volume_out_at_20:
                fd.volume_gain_loss_at_20 = fd.volume_out_at_20 - fd.volume_in_at_20
            else:
                fd.volume_gain_loss_at_20 = 0.0
    
    @api.depends('volume_in_at_20', 'volume_gain_loss_at_20', 'product_id.allowed_loss_percentage')
    def _compute_volume_gain_loss_normal(self):
        for fd in self:
            volume_loss = (fd.volume_in_at_20 * fd.product_id.allowed_loss_percentage/100 * -1)
            if fd.volume_gain_loss_at_20 > volume_loss:
                fd.volume_gain_loss_normal = fd.volume_gain_loss_at_20
            else:
                fd.volume_gain_loss_normal = volume_loss
    
    @api.depends('volume_gain_loss_at_20', 'volume_gain_loss_normal')
    def _compute_claimable_loss(self):
        for fd in self:
            fd.claimable_loss = fd.volume_gain_loss_at_20 - fd.volume_gain_loss_normal
    
    @api.depends('volume_out', 'volume_in_at_20')
    def _compute_billed_received_variance(self):
        for fd in self:
            if fd.volume_out and fd.volume_in_at_20:
                fd.billed_received_variance = fd.volume_out - fd.volume_in_at_20
            else:
                fd.billed_received_variance = 0.0
    
    @api.depends('billed_received_variance', 'volume_gain_loss_at_20')
    def _compute_temperature_variance(self):
        for fd in self:
            if fd.billed_received_variance and fd.volume_gain_loss_at_20:
                fd.temperature_variance = fd.billed_received_variance - fd.volume_gain_loss_at_20
            else:
                fd.temperature_variance = 0.0
    
    @api.onchange('bl_number')
    def _onchange_bl_number(self):
        if self.product_id and self.bl_number and self.product_id.tracking == 'lot':
            self.lot_id = self.env['stock.lot'].search([('product_id','=',self.product_id.id),('name','=',self.bl_number)], limit=1)
    
    @api.model
    def _validate_temperature(self, temp):
        if not (-5 <= temp <= 55):
            raise ValidationError(_('Fuel parameters temperatures need to be between -5°C and 55°C'))
    
    @api.model
    def _validate_density(self, dens):
        if not (0.66 <= dens <= 1.07):
            raise ValidationError(_('Fuel parameters densities need to be between 0.66 and 1.07'))
    