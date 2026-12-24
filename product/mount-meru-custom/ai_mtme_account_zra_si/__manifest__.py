# -*- coding: utf-8 -*-
{
    'name': "Accounting / SI Connector - Mount Meru Group",
    'summary': "Accounting / SI Connector customizations for Mount Meru Group",
    'description': "Accounting / SI Connector customizations for Mount Meru Group",
    'author': "Advance Insight",
    'website': "http://www.advanceinsight.dev",
    'category': 'Advance Insight Custom',
    'version': '18.0.1.0.12',
    'depends': [
        'ai_mtme_account',
        'ai_mtme_hos',
        'zm_cis_account',
    ],
    'data': [
        'views/account_move.xml',
    ],
    'license': 'Other proprietary',
    'application': False,
    'installable': True,
    'auto_install': True,
    'sequence': -1,
}