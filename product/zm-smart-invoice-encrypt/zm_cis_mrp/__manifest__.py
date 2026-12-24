# -*- coding: utf-8 -*-
{
    'name': "Zambia Smart Invoice (Manufacturing)",
    'summary': """Zambia Smart Invoice (Manufacturing)""",
    'description': """
        Zambia Smart Invoice (Manufacturing)
    """,
    'category' : 'ZM/CIS Manufacturing',
    'version': "18.0.1.0.0",
    'author': "Advance Insight",
    'support': "support@advanceinsight.dev",
    'depends': [
        'zm_cis_stock',
        'mrp',
    ],
    'data':[
        'views/mrp_bom.xml',
    ],
    'sequence': -1,
    'installable' : True,
    'application' : False,
    'auto_install' : True,
    'license': 'Other proprietary',
    'post_init_hook': 'post_init_hook',
}