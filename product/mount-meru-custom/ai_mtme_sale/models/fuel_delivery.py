# -*- coding: utf-8 -*-

from odoo import models, fields


class FuelDelivery(models.Model):
    _inherit = "fuel.delivery"
    
    truck_shipment_id = fields.Many2one('truck.shipment', 'Truck Shipment', ondelete='cascade', copy=False)
