# -*- coding: utf-8 -*-
{
    'name': "Zambia Smart Invoice (Sales/Quotations)",
    'license': 'Other proprietary',
    'summary': """Zambia Smart Invoice (Sales/Quotations)""",
    'description': """
        Zambia Smart Invoice (Sales/Quotations)
    """,
    'version': "18.0.1.0.1",
    'author': "Advance Insight",
    'support': "support@advanceinsight.dev",
    'images': [],
    'category' : 'ZM/CIS Sale',
    'depends': [
        'zm_cis_account',
        'sale_management',
    ],
    'data':[
        'views/sale_order.xml',
        'views/menus.xml',
    ],
    'sequence': -1,
    'installable' : True,
    'application' : False,
    'auto_install' : True,
    'post_init_hook': 'post_init_hook',
}