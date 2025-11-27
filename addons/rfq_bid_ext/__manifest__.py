{
    'name': 'RFQ Bid Management',
    'version': '18.0.1.1.0',
    'category': 'Purchases',
    'summary': 'Extended RFQ module with multi-vendor support and vendor bidding features',
    'author': 'Amato Labs',
    'license': 'LGPL-3',

    'depends': [
        'base',
        'purchase',
        'product',
        'portal',
        'mail',
        'uom',
    ],

    'data': [
        'security/ir.model.access.csv',
        'security/rfq_bid_rules.xml',
        'data/sequence.xml',
        'data/mail_templates.xml',
        'views/email.templates.xml',
        'views/menu_views.xml',
        'views/purchase_request_views.xml',
        'views/purchase_rfq_ext_models.xml',
        'views/purchase_rfq_views.xml',
        'views/rfq_vendor_views.xml',
        'views/rfq_bid_views.xml',
        'views/portal_templates.xml',
        'views/portal_vendor_home.xml',
    ],

    'installable': True,
    'application': False,
}
