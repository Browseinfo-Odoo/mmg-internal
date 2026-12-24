# -*- coding: utf-8 -*-
{
    'name': "Fixed Discount Amounts (Sales)",
    'summary': "Fixed Discount Amounts (Sales)",
    'description': "Fixed Discount Amounts (Sales)",
    'author': "Advance Insight",
    'website': "http://www.advanceinsight.dev",
    'category': 'Advance Insight Custom',
    'version': '18.0.1.0.0',
    'license': 'Other proprietary',
    'depends': [
        'ai_fixed_discount_account',
        'sale',
    ],
    'data': [
        'report/ir_actions_report_templates.xml',
        'views/sale_order_views.xml',
    ],
    'application': True,
    'installable': True,
    'auto_install': True,
    'sequence': -1,
}