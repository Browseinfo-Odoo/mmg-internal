# -*- coding: utf-8 -*-
{
    'name': "Inventory - Mount Meru Group",
    'summary': "Inventory Customizations for Mount Meru Group",
    'description': "Inventory Customizations for Mount Meru Group",
    'author': "Advance Insight",
    'website': "http://www.advanceinsight.dev",
    'category': 'Advance Insight Custom',
    'version': '18.0.1.7.2',
    'license': 'Other proprietary',
    'depends': [
        'ai_stock_adj_approval',
        'ai_mtme_product',
        'stock_account',
        'project_stock',
        'purchase_stock',
        'stock_move_actual_date', # third party module
        'zm_cis_stock', # for inheritance order
    ],
    'data': [
        'security/security_groups.xml',
        'security/ir.model.access.csv',
        'data/mail_templates.xml',
        'data/functions.xml',
        'report/lubes_report_deliveryslip.xml',
        'report/petroleum_report_deliveryslip.xml',
        'report/pick_from_third_party_warehouse.xml',
        'report/whc_petroleum_delivery_slip.xml',
        'wizard/change_actual_date_wizard.xml',
        'views/stock_picking_views.xml',
        'views/stock_picking_type_views.xml',
        'views/stock_warehouse_views.xml',
        'views/stock_quant_view.xml',
        'views/stock_valuation_layer.xml',
        'views/stock_valuation_layer_revaluation_req.xml',
        'views/stock_move_line.xml',
        'views/stock_scrap.xml',
        'views/product_views.xml',
        'views/fuel_density_factor.xml',
        'views/fuel_delivery.xml',
        'views/company.xml',
        'views/account_move_line.xml',
        'views/menus.xml',
    ],
    'assets': {
        'web.report_assets_common': [
            'ai_mtme_stock/static/src/scss/*.scss',
        ]
    },
    'application': True,
    'installable': True,
    'auto_install': False,
    'sequence': -1,
}