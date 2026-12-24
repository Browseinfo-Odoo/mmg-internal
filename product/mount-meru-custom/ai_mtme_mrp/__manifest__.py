# -*- coding: utf-8 -*-
{
    'name': "Manufacturing - Mount Meru Group",
    'summary': "Manufacturing Customizations for Mount Meru Group",
    'description': "Manufacturing Customizations for Mount Meru Group",
    'author': "Advance Insight",
    'website': "http://www.advanceinsight.dev",
    'category': 'Advance Insight Custom',
    'version': '18.0.1.1.3',
    'license': 'Other proprietary',
    'depends': [
        'ai_mtme_stock',
        'mrp',
    ],
    'data': [
        'views/mrp_production.xml',
        'views/mrp_unbuild.xml',
    ],
    'application': True,
    'installable': True,
    'auto_install': False,
    'sequence': -1,
}