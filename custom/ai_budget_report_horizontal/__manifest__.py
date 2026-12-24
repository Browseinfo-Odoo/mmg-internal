{
    'name': 'Budget Report - Horizontal Group',
    'version': '18.0.1.0.0',
    'category': 'Advance Insight Custom',
    'summary': 'P&L and Balance Sheet with 3-layer analytic account hierarchy (Division > Entity > Product)',
    'description': """
        Creates horizontal P&L and Balance Sheet reports grouped by 3 layers
        of analytic accounts: Division > Entity > Product.
        Includes both in-Odoo view and Excel export.
    """,
    'author': 'Advance Insight',
    'website': 'https://www.advanceinsight.dev',
    'depends': [
        'account',
        'analytic',
    ],
    'data': [
        'security/budget_report_wizard_security.xml',
        'security/ir.model.access.csv',
        'wizard/budget_report_wizard_views.xml',
        'views/analytic_account_views.xml',
        'views/menu_views.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'ai_budget_report_horizontal/static/src/css/report.css',
        ],
    },
    'external_dependencies': {
        'python': ['xlsxwriter'],
    },
    'installable': True,
    'application': False,
    'sequence': -1,
    'license': 'Other proprietary',
}