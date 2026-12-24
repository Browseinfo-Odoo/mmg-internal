# -*- coding: utf-8 -*-
{
    'name': "Bank Statement Imports",
    'summary': "This module includes the import bank statement templates of Bank of Kigali, I&M Bank, Equity Bank, Guaranty Trust Bank, OraBank, MTN and Generic Template.",
    'license': 'Other proprietary',
    'version': "18.0.1.0.2",
    'author': "Advance Insight",
    'website': "http://www.advanceinsight.dev",
    'support': "support@advanceinsight.dev",
    'category': 'Advance Insight Product',
    'depends': [
        'account_bank_statement_import_csv',
    ],
    "external_dependencies": {
        "python": [
            "beautifulsoup4",
            "openpyxl",
            "xlrd",
        ],
    },
    'data': [
    ],
    'sequence': '-1',
    'installable' : True,
    'application' : False,
    'auto_install' : False,
}
