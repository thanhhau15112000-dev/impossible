{
    "name": "GocSetUp Demo",
    "version": "19.0.1.0.0",
    "summary": "Cửa hàng merchant mẫu GocSetUp trên Odoo 19 Community",
    "category": "Sales",
    "author": "Impossible Team",
    "license": "LGPL-3",
    "depends": [
        "base",
        "l10n_vn",
        "sale_management",
        "sale_stock",
        "point_of_sale",
        "account",
        "stock",
        "portal",
        "website",
        "website_sale",
    ],
    "data": [
        "data/store_config.xml",
        "views/website_templates.xml",
    ],
    "assets": {
        "web.assets_frontend": [
            "gocsetup_demo/static/src/scss/gocsetup_theme.scss",
        ],
    },
    "post_init_hook": "post_init_hook",
    "installable": True,
    "application": True,
}
