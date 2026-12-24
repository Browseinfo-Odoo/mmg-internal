# -*- coding: utf-8 -*-
{
    'name' : 'Sale/Purchase Order Payments',
    'summary' : 'Sale/Purchase Order Payments',
    'description' : "Allows payments to be requested on the sale/purchase order before issuing an invoice",
    'version' : '18.0.1.0.6',
    'category': 'Advance Insight Custom',
    'author': 'Advance Insight',
    'website': "https://www.advanceinsight.dev",
    'license': 'Other proprietary',
    'depends': [
        'sale_management',
        'purchase',
    ],
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'wizard/account_payment_register_views.xml',
        'views/sale_order_views.xml',
        'views/purchase_order_views.xml',
        'views/account_payment_views.xml',
        'views/payment_transaction_view.xml',
    ],
    'sequence': -1,
    'installable' : True,
    'application' : False,
    'auto_install' : False,
}