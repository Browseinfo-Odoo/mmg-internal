# -*- coding: utf-8 -*-
{
    'name': "Asset/Maintenance - Mount Meru Group",
    'summary': "Asset/Maintenance customizations for Mount Meru Group",
    'description': "Asset/Maintenance customizations for Mount Meru Group",
    'author': "Advance Insight",
    'website': "http://www.advanceinsight.dev",
    'category': 'Advance Insight Custom',
    'version': '18.0.1.0.3',
    'license': 'Other proprietary',
    'depends': [
        'hr_equipment_stock', # 3p module
        'account_asset',
        'hr_maintenance',
    ],
    'data': [
        'views/account_asset_views.xml',
        'views/maintenance_views.xml',
        'views/account_move_views.xml',
    ],
    'application': True,
    'installable': True,
    'auto_install': False,
    'sequence': -1,
}
