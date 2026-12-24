# -*- coding: utf-8 -*-

from odoo import models, fields, api


class FleetVehicle(models.Model):
    _inherit = 'fleet.vehicle'
    
    trailer_no = fields.Char('Trailer No.', tracking=True)
    transport_partner_id = fields.Many2one('res.partner', 'Transport Company', help='The transport company that manages this vehicle', tracking=True)
    driver_license = fields.Char(related='driver_id.driver_license', readonly=False, tracking=True)
    
    @api.onchange('driver_id')
    def _onchange_driver_id(self):
        if self.driver_id.parent_id:
            self.transport_partner_id = self.driver_id.parent_id
    