# -*- coding: utf-8 -*-
{
    'name': "Zambia Smart Invoice (Purchase)",
    'license': 'Other proprietary',
    'summary': """Zambia Smart Invoice (Purchase)""",
    'description': """
        Zambia Smart Invoice (Purchase)
    """,
    'version': "18.0.1.0.1",
    'author': "Advance Insight",
    'support': "support@advanceinsight.dev",
    'category' : 'ZM/CIS Purchase',
    'depends': [
        'zm_cis_account',
        'purchase',
    ],
    'data':[
        'security/ir.model.access.csv',
        'wizard/link_bill_to_po_wizard.xml',
        'views/account_move.xml',
        'views/purchase_view.xml',
        'views/menus.xml',
    ],
    'sequence': -1,
    'installable' : True,
    'application' : False,
    'auto_install' : True,
    'post_init_hook': 'post_init_hook',
}
