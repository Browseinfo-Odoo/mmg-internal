# -*- coding: utf-8 -*-
{
    'name': "Zambia Smart Invoice",
    'license': 'Other proprietary',
    'summary': """Zambia Smart Invoice Connector""",
    'description': """
        Zambia Smart Invoice Connector
    """,
    'version': "18.0.1.0.5",
    'author': "Advance Insight",
    'support': "support@advanceinsight.dev",
    'images': [],
    'category' : 'ZM/CIS',
    'depends': [
        'pj_base',
        'product',
    ],
    'external_dependencies': {
        'python': [
            'unidecode',
            'openpyxl',
        ],
    },
    'data':[
        'security/security_groups.xml',
        'security/ir.model.access.csv',
        'security/security_rules.xml',
        'reports/report_templates.xml',
        'data/crons.xml',
        'data/sys_parameters.xml',
        'data/uom.xml',
        'data/report_layout.xml',
        'wizard/register_new_branch_wizard.xml',
        'views/res_company.xml',
        'views/res_partner.xml',
        'views/product.xml',
        'views/uom.xml',
        'views/cis_branch.xml',
        'views/cis_code.xml',
        'views/cis_item_classification.xml',
        'views/cis_notice.xml',
        'views/menus.xml',
    ],
    'demo': [
        'demo/branch_demo.xml',
        'demo/codes_demo.xml',
        'demo/item_classes_demo.xml',
        'demo/product_demo.xml',
    ],
    'assets': {
    },
    'sequence': -1,
    'installable' : True,
    'application' : True,
    'auto_install' : False,
    'post_init_hook': 'post_init_hook',
}
