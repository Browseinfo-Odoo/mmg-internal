# -*- coding: utf-8 -*-
{
    'name': 'AI Manual FX Rate',
    'summary': 'Apply manual currency rate on Invoice, Payment, Sales and Purchase',
    'description': '''
    Odoo app for manual currency rate conversion
    
    With this module user can apply manual currency rate conversion on
    Invoice, Payment, Sales and Purchases
    ''',
    'version': '18.0.2.2.2',
    'author': 'Advance Insight',
    'website': 'http://www.advanceinsight.dev',
    'category': 'Advance Insight Product',
    'depends': [
        'purchase_stock',
        'sale_stock',
        'sale_management',
    ],
    'data': [
        'wizard/account_payment_register_views.xml',
        'views/res_config_settings.xml',
        'views/account_move.xml',
        'views/account_payment.xml',
        'views/purchase_view.xml',
        'views/sale_view.xml',
    ],
    'application' : True,
    'installable': True,
    'auto_install': False,
    'license': 'Other proprietary',
    'sequence': -1,
}