# -*- coding: utf-8 -*-
{
    'name': 'Extended Customer Statement',
    'summary': 'Extended Customer Statement',
    'description': "Extended Customer Statement",
    'version' : '18.0.1.0.2',
    'author': 'Advance Insight',
    'website': "https://www.advanceinsight.dev",
    'category': 'Advance Insight Product',
    'depends': [
        'account',
        'report_xlsx',
    ],
    'data': [
        'security/ir.model.access.csv',
        'report/partner_ledger_report.xml',
        'wizard/partner_ledger_wizard.xml',
    ],
    'license': 'Other proprietary',
    'sequence': -1,
    'installable': True,
    'auto_install': True,
    'application': False,
}