# -*- coding: utf-8 -*-
{
    'name': "Zambia Smart Invoice (Sales/Purchases)",
    'license': 'Other proprietary',
    'summary': """Zambia Smart Invoice (Sales/Purchases)""",
    'description': """
        Zambia Smart Invoice (Sales/Purchases)
    """,
    'version': "18.0.2.2.2",
    'author': "Advance Insight",
    'support': "support@advanceinsight.dev",
    'images': [],
    'category' : 'ZM/CIS Accounting',
    'depends': [
        'zm_cis',
        'account',
    ],
    'data':[
        'security/security_groups.xml',
        'security/ir.model.access.csv',
        'security/security_rules.xml',
        'data/mail_activity_data.xml',
        'data/crons.xml',
        'reports/report_invoice.xml',
        'wizard/account_move_reversal_view.xml',
        'views/res_company.xml',
        'views/res_partner.xml',
        'views/account_move.xml',
        'views/account_tax.xml',
        'views/account_journal.xml',
        'views/cis_sale.xml',
        'views/cis_purchase.xml',
        'views/cis_branch.xml',
        'views/res_config_settings.xml',
        'views/menus.xml',
    ],
    'assets': {
        'web.report_assets_common': [
            'zm_cis_account/static/src/scss/report_tables.scss',
        ],
    },
    'sequence': -1,
    'installable' : True,
    'application' : False,
    'auto_install' : True,
    'post_init_hook': 'post_init_hook',
}