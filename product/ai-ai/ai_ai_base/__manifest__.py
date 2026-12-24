# -*- coding: utf-8 -*-
{
    'name': "Artificial Intelligence Base Extension",
    'summary': "Artificial Intelligence Base Extension",
    'description': "Artificial Intelligence Base Extension",
    'version': "18.0.1.0.0",
    'author': "Advance Insight",
    'support': "support@advanceinsight.dev",
    'license': 'Other proprietary',
    'category' : 'Advance Insight Product',
    'depends': [
        'ai_app',
    ],
    'data': [
        'security/ir.model.access.csv',
        'data/report_ai_pdf.xml',
        'data/ir_actions_server_tools.xml',
        'data/ai_topic_data.xml',
        'wizard/ai_validator_message_wizard.xml',
        'views/res_config_settings_views.xml',
        'views/ai_validator.xml',
        'views/menus.xml',
    ],
    'sequence': -1,
    'installable' : True,
    'application' : False,
    'auto_install' : True,
}