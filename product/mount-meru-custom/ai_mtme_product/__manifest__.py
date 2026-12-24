# -*- coding: utf-8 -*-
{
    'name': "Product - Mount Meru Group",
    'summary': "Product Customizations for Mount Meru Group",
    'description': "Product Customizations for Mount Meru Group",
    'author': "Advance Insight",
    'website': "http://www.advanceinsight.dev",
    'category': 'Advance Insight Custom',
    'version': '18.0.1.1.17',
    'license': 'Other proprietary',
    'depends': [
        'ai_mtme_base',
        'ai_product_approval',
    ],
    'data': [
        'security/security_groups.xml',
        'security/security_rules.xml',
        'data/products.xml',
        'views/product_category_views.xml',
        'views/product_pricelist_views.xml',
        'views/product_view.xml',
        'views/res_partner_views.xml',
    ],
    'application': True,
    'installable': True,
    'auto_install': False,
    'sequence': -1,
}