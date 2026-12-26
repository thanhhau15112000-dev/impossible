{
    "name": "Refund Agent",
    "version": "19.0.1.0.0",
    "author": "Impossible Team",
    "summary": "Hỗ trợ trả hàng và hoàn tiền cho Odoo 19 Community",
    "category": "Sales",
    "license": "LGPL-3",
    "depends": ["base", "sale", "sale_stock", "point_of_sale", "stock", "account", "portal"],
    "data": [
        "security/groups.xml",
        "security/ir.model.access.csv",
        "data/ir_sequence.xml",
        "views/refund_case_views.xml",
        "views/refund_credit_views.xml",
        "views/menus.xml",
        "wizard/order_lookup_wizard_views.xml",
    ],
    "assets": {
        "web.assets_backend": ["refund_agent/static/src/**/*"],
    },
    "installable": True,
    "application": True,
}
