# -*- coding: utf-8 -*-

from odoo import models, fields


class PickingType(models.Model):
    _inherit = "stock.picking.type"
    
    is_customer_return = fields.Boolean('Customer Return')
    validate_fuel_volume = fields.Boolean('Validate Fuel Volume', default=True, help='If set, when confirming a fuel receipt/delivery, the volume set on the fuel details needs to be the same as the fuel volume being sent/received.')
    