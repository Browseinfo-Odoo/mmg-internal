# -*- coding: utf-8 -*-

def migrate(cr, version):  # 27754
    cr.execute("""
        UPDATE stock_picking sp
           SET weighbridge_sync = FALSE
          FROM stock_picking_type spt
         WHERE spt.id = sp.picking_type_id
           AND spt.code = 'internal'
           AND sp.weighbridge_sync IS TRUE
           AND COALESCE(sp.weighbridge_code, 0) = 0
    """)
