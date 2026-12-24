# -*- coding: utf-8 -*-

{
    'name': 'AI Stock Adjustment Approval',
    'version': '18.0.1.0.2',
    'license': 'Other proprietary',
    'category': 'Inventory/Customizations',
    'summary': 'Additional approval step in inventory adjustments',
    'description': """Add an approval step between inventory adjustments and the final validation""",
    'author': "Advance Insight",
    'website': "https://www.advanceinsight.dev",
    'depends': [
        'approvals_purchase',
        'purchase_stock'
    ],
    'data': [
        'security/security_groups.xml',
        'views/stock_quant_view.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}