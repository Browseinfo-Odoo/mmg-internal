# -*- coding: utf-8 -*-
{
    'name': "Inventory Valuation Report",
    'summary': "Inventory Valuation Report",
    'description': "Inventory Valuation Report",
    'author': "Advance Insight",
    'website': "http://www.advanceinsight.dev",
    'category': 'Advance Insight Custom',
    'version': '18.0.1.4.0',
    'license': 'Other proprietary',
    'depends': [
        'stock',
        'sale_management',
        'purchase',
        'stock_move_actual_date', # third party module
    ],
    'data': [
        'security/ir.model.access.csv',
        'wizard/inventory_valuation_report_views.xml',
    ],
    'application': True,
    'installable': True,
    'auto_install': False,
    'sequence': -1,
}