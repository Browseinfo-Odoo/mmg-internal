# -*- coding: utf-8 -*-
{
    'name': "AI Accounting Base Extension Module",
    'summary': """Module to add extended functionality to accounting module.""",
    'description': "Accounting Base Extended Module",
    'version': "18.0.1.1.0",
    'author': "Advance Insight",
    'support': "support@advanceinsight.dev",
    'category' : 'Advance Insight Product',
    'depends': [
        'pj_base',
        'account',
    ],
    'data':[
        'views/account_move.xml',
        'views/analytic_distribution_model_views.xml',
    ],
    'sequence': -1,
    'installable' : True,
    'application' : False,
    'auto_install' : True,
    'license': 'Other proprietary',
}