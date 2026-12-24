# -*- coding: utf-8 -*-
{
    'name': "Zimbabwe Accounting - Mount Meru Group",
    'summary': "Zimbabwe Accounting - Mount Meru Group",
    'description': "Zimbabwe Accounting - Mount Meru Group",
    'author': "Advance Insight",
    'website': "http://www.advanceinsight.dev",
    'category': 'Advance Insight Custom',
    'version': '18.0.1.0.2',
    'license': 'Other proprietary',
    'countries': ['zw'],
    'depends': [
        'ai_mtme_account',
        'sale_stock',
        'purchase_stock',
    ],
    'data': [
        'report/report_invoice.xml',
        'views/res_partner_views.xml',
    ],
    'application': True,
    'installable': True,
    'auto_install': False,
    'sequence': -1,
}