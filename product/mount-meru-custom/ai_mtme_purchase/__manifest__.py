# -*- coding: utf-8 -*-
{
    'name': "Purchase - Mount Meru Group",
    'summary': """Purchase Customizations for Mount Meru Group""",
    'description': """
    Purchase Customizations for Mount Meru Group
    # Map Purchase Order to origin purchase request
    """,
    'author': "Advance Insight",
    'website': "https://www.advanceinsight.dev",
    'category': 'Advance Insight Custom',
    'version': '18.0.1.3.22',
    'depends': [
        'ai_mtme_account',
        'ai_mtme_stock',
        'ai_manual_fx_rate_pr',
        'ai_order_payment',
        'stock_landed_costs',
        'purchase_request',
        'purchase_requisition',
        'purchase_stock',
        'l10n_in',
        'sale_purchase_inter_company_rules',
    ],
    'data': [
        "security/security_groups.xml",
        "security/ir.model.access.csv",
        "security/security_rules.xml",
        'data/sequences.xml',
        'report/purchase_order_templates.xml',
        'report/purchase_export.xml',
        "views/res_config_settings_views.xml",
        "views/purchase_order_views.xml",
        "views/purchase_request_views.xml",
        "views/product_views.xml",
        'views/account_move.xml',
    ],
    'license': 'Other proprietary',
    'application': True,
    'installable': True,
    'auto_install': False,
    'sequence': -1,
}