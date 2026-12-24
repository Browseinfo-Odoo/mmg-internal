# -*- coding: utf-8 -*-
{
    'name': "AI Databases Extension Module",
    'summary': "Module to add extended functionality to databases module.",
    'description': "AI Databases Extension Module",
    'version': "18.0.1.0.0",
    'author': "Advance Insight",
    'support': "support@advanceinsight.dev",
    'license': 'Other proprietary',
    'category' : 'Advance Insight Product',
    'depends': [
        'pj_base',
        'databases',
    ],
    'data':[
        'views/databases_project_views.xml',
    ],
    'sequence': -1,
    'installable' : True,
    'application' : False,
    'auto_install' : True,
}
