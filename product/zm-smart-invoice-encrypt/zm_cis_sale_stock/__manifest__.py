# -*- coding: utf-8 -*-

{
    'name': "Zambia Smart Invoice (Sale/Stock)",
    'license': 'Other proprietary',
    'summary': """Zambia Smart Invoice (Sale/Stock)""",
    'description': """
        Zambia Smart Invoice (Sale/Stock)
    """,
    'version': "18.0.1.0.0",
    'author': "Advance Insight",
    'support': "support@advanceinsight.dev",
    'images': [],
    'category' : 'ZM/CIS Sale/Inventory',
    'depends': [
        'zm_cis_stock',
        'zm_cis_sale',
        'sale_stock',
    ],
    'data':[
    ],
    'sequence': -1,
    'installable' : True,
    'application' : False,
    'auto_install' : True,
    'post_init_hook': 'post_init_hook',
}
