{
    "name": "Refund Agent",
    "version": "19.0.1.0.0",
    "summary": "Hỗ trợ trả hàng và hoàn tiền cho Odoo 19 Community",
    "category": "Sales",
    "license": "LGPL-3",
    "depends": ["base", "sale", "point_of_sale", "stock", "account", "portal"],
    "data": [
        "security/groups.xml", "security/ir.model.access.csv",
        "security/rules.xml", "views/menus.xml", "views/policy.xml",
        "views/assessment.xml",
    ],
    "installable": True,
    "application": True,
}
