# -*- coding: utf-8 -*-
{
    'name': "AI Base Extension Module",
    'summary': """Module to add extended functionality to base module.""",
    'description': """
        Base Extended Module
    """,
    'version': "18.0.1.8.0",
    'author': "Advance Insight",
    'support': "support@advanceinsight.dev",
    'license': 'Other proprietary',
    'category' : 'Advance Insight Product',
    'depends': [
        'web_enterprise', 
        'mail',
        'base_import_module',
    ],
    'data':[
        'security/ir.model.access.csv',
        'security/security_groups.xml',
        'data/service_checks.xml',
        'data/mail_templates.xml',
        'data/crons.xml',
        'wizard/custom_styles_wizard.xml',
        'wizard/health_check_wizard.xml',
        'views/api_docs_template.xml',
        'views/logger_views.xml',
        'views/res_groups_views.xml',
        'views/res_config_views.xml',
        'views/service_check.xml',
        'views/delete_log_views.xml',
        'views/res_users_views.xml',
        'views/menus.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'pj_base/static/src/js/*.js',
            'pj_base/static/src/xml/*.xml',
            'pj_base/static/src/css/*.css',
        ],
    },
    'sequence': -1,
    'installable' : True,
    'application' : False,
    'auto_install' : False,
    'post_init_hook': 'post_init_hook',
}