# -*- coding: utf-8 -*-

def migrate(cr, version):
    cr.execute("TRUNCATE fuel_density_factor_60;")  # clear FDF60 to import new records #27102
