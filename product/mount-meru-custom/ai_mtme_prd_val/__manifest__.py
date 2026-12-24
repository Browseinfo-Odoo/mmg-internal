# -*- coding: utf-8 -*-
{
    'name': "Product Valuation - Mount Meru Group",
    'summary': "Product Valuation Customizations for Mount Meru Group",
    'description': "Product Valuation Customizations for Mount Meru Group",
    'author': "Advance Insight",
    'website': "http://www.advanceinsight.dev",
    'category': 'Advance Insight Custom',
    'version': '18.0.1.0.0',
    'license': 'Other proprietary',
    'depends': [
        'ai_retrospective_cogs',
        'ai_inventory_valuation_reports',
        'ai_mtme_product',
    ],
    'data': [
        'views/company.xml',
        'views/menus.xml',
    ],
    'application': True,
    'installable': True,
    'auto_install': True,
    'sequence': -1,
}