# -*- coding: utf-8 -*-
{
    'name': 'PJ Base Sale Stock',
    'version': '18.0.1.0.0',
    'summary': 'Adds warehouse field to analytic distribution models',
    'description': """
        Extends analytic distribution models with a warehouse criteria field.
        When configured, analytic accounts are auto-assigned based on the
        invoice/order warehouse.
    """,
    'category': 'Advance Insight Product',
    'license': 'Other proprietary',
    'author': 'Advance Insight',
    'website': 'http://www.advanceinsight.dev',
    'depends': [
        'stock',
        'account',
    ],
    'data': [
        'views/analytic_distribution_model_views.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}
