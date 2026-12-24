# -*- coding: utf-8 -*-
# Part of Wicoders Solutions. See LICENSE file for full copyright and licensing details

{
    "name": "Account Report in Multiple Currencies",
    "summary": "View accounting reports in multiple currencies for better financial insights.",
    "version": "18.0.0.1.0",
    "category": "Accounting",
    'author': 'Wicoders Solutions',
    'website': 'https://wicoders.com',
    "license": "LGPL-3",
    "description": """This module enables you to generate and analyze accounting reports in multiple currencies, 
                      making financial management seamless for businesses operating globally.""",
    "depends": ["account_reports"],
    "data": [],
    'assets': {
        'web.assets_backend': [
            'wi_accounting_report_multi_currency/static/src/components/**/*',
        ],
    },
    "application": True,
    "installable": True,
    'images': ['static/description/banner.png'],
    'currency': 'USD',
    'maintainer': 'Wicoders Solutions',
    'demo': [],
    'price': '18.00'
}
