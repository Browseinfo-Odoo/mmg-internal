# -*- coding: utf-8 -*-
{
    'name': "Approvals - Mount Meru Group",
    'summary': "Approvals - Mount Meru Group",
    'description': "Approvals - Mount Meru Group",
    'author': "Advance Insight",
    'website': "http://www.advanceinsight.dev",
    'category': 'Advance Insight Custom',
    'version': '18.0.1.0.1',
    'license': 'Other proprietary',
    'depends': [
        'ai_mtme_sale',
        'ai_mtme_purchase',
        'hr_expense',
    ],
    'data': [
        'views/sale_order.xml',
        'views/purchase_request.xml',
        'views/purchase_order.xml',
        'views/hr_expense.xml',
    ],
    'application': True,
    'installable': True,
    'auto_install': False,
    'sequence': -1,
}