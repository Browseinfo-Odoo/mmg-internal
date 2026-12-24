# -*- coding: utf-8 -*-
{
    'name': "Zambia Accounting - Mount Meru Group",  # DEPRECATED!
    'summary': "Zambia Accounting - Mount Meru Group",
    'description': "Zambia Accounting - Mount Meru Group",
    'author': "Advance Insight",
    'website': "http://www.advanceinsight.dev",
    'category': 'Advance Insight Custom',
    'version': '18.0.1.0.0',
    'license': 'Other proprietary',
    'depends': [
        'ai_mtme_account',
    ],
    'data': [
        'security/ir.model.access.csv',
        'wizard/zm_si_account_move_export.xml',
        'views/account_move.xml',
        'views/product.xml',
    ],
    'application': True,
    'installable': True,
    'auto_install': False,
    'sequence': -1,
}