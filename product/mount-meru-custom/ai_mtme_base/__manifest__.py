# -*- coding: utf-8 -*-
{
    'name': "Base - Mount Meru Group",
    'summary': "Base Customizations for Mount Meru Group",
    'description': "Base Customizations for Mount Meru Group",
    'author': "Advance Insight",
    'website': "http://www.advanceinsight.dev",
    'category': 'Advance Insight Custom',
    'version': '18.0.1.1.3',
    'license': 'Other proprietary',
    'depends': [
        'pj_base',
        'mail',
    ],
    'data': [
        'security/ir.model.access.csv',
        'security/security_rules.xml',
        'data/product_groups.xml',
        'report/base_report_templates.xml',
        'report/report_layout.xml',
        'views/res_partner_views.xml',
        'views/res_company_views.xml',
        'views/res_partner_bank.xml',
    ],
    'application': True,
    'installable': True,
    'auto_install': False,
    'sequence': -1,
}