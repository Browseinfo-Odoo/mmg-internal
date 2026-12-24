# -*- coding: utf-8 -*-

{
    'name': "Zambia Smart Invoice (POS)",
    'license': 'Other proprietary',
    'summary': """Zambia Smart Invoice (POS)""",
    'description': """
        Zambia Smart Invoice (POS)
    """,
    'version': "18.0.1.0.3",
    'author': "Advance Insight",
    'support': "support@advanceinsight.dev",
    'images': [],
    'category' : 'ZM/CIS Point Of Sale',
    'depends': [
        'point_of_sale',
        'zm_cis_account',
        'zm_cis_stock',
    ],
    'data':[
        'views/product.xml',
        'views/pos_order.xml',
        'views/pos_payment_method.xml',
        'views/cis_sale.xml',
        'views/menus.xml',
    ],
    'assets': {
        'point_of_sale._assets_pos': [
            'zm_cis_pos/static/lib/qrcode.js',
            
            'zm_cis_pos/static/src/css/pos.css',
            
            'zm_cis_pos/static/src/js/Order.js',
            
            'zm_cis_pos/static/src/xml/OrderReceipt.xml',
            'zm_cis_pos/static/src/js/OrderReceipt.js',
            
            'zm_cis_pos/static/src/js/PosStore.js',
                        
            'zm_cis_pos/static/src/xml/ReceiptScreen.xml',
            'zm_cis_pos/static/src/js/ReceiptScreen.js',
            
            'zm_cis_pos/static/src/xml/TicketScreen.xml',
        ],
    },
    'sequence': -1,
    'installable' : True,
    'application' : False,
    'auto_install' : True,
    'post_init_hook': 'post_init_hook',
}
