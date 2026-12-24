# -*- coding: utf-8 -*-

def migrate(cr, version):
    cr.execute("UPDATE stock_picking_type SET validate_fuel_volume = FALSE WHERE company_id = 10;") # WHC
