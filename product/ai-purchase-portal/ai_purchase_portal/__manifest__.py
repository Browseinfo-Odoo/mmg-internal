# -*- coding: utf-8 -*-
{
    "name": "AI Purchase Portal",
    "version": "18.0.1.0.0",
    "category": "Purchases",
    "summary": """
    Odoo Purchase Portal: 
    Enable your vendors to input prices and sign RFQs online
    """,
    "author": "Advance Insight",
    "website": "http://www.advanceinsight.dev",
    "license": "Other proprietary",
    "depends": [
        'purchase',
        'portal'
    ],
    "data": [
        "views/purchase_order_views.xml",
        "views/purchase_portal_templates.xml",
    ],
    "assets": {
        'web.assets_frontend': [
            'ai_purchase_portal/static/src/js/**/*',
        ],
    },
    "installable": True,
    "application": True,
}
