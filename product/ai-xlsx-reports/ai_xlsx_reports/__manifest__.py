# -*- coding: utf-8 -*-
{
    'name': "Simple Excel Reporting",
    'summary': "Simple Excel Reporting",
    'version': "18.0.1.0.0",
    'author': "Advance Insight",
    'website': "http://www.advanceinsight.dev",
    'support': "support@advanceinsight.dev",
    'category': 'Advance Insight Product',
    'depends': [
        'mail',
        'report_xlsx',
    ],
    'data': [
        'security/ir.model.access.csv',
        'views/xlsx_report_layout.xml',
        'views/menus.xml',
    ],
    'license': 'Other proprietary',
    'sequence': -1,
    'installable' : True,
    'application' : False,
    'auto_install' : False,
}