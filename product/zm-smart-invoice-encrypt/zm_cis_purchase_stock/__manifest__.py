# -*- coding: utf-8 -*-
{
    'name': "Zambia Smart Invoice (Purchase/Stock)",
    'summary': """Zambia Smart Invoice (Purchase/Stock)""",
    'description': """
        Zambia Smart Invoice (Purchase/Stock)
    """,
    'license': 'Other proprietary',
    'version': "18.0.1.0.0",
    'author': "Advance Insight",
    'support': "support@advanceinsight.dev",
    'images': [],
    'category' : 'ZM/CIS Purchase/Inventory',
    'depends': [
        'zm_cis_stock',
        'zm_cis_purchase',
    ],
    'data':[
        'views/purchase_order.xml',
    ],
    'sequence': -1,
    'installable' : True,
    'application' : False,
    'auto_install' : True,
    'post_init_hook': 'post_init_hook',
}
