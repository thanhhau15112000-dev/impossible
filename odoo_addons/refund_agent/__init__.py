"""Addon hỗ trợ hoàn tiền refund_agent trên Odoo 19 Community."""

import importlib
import importlib.util

# Chỉ nạp ORM models khi chạy trong môi trường có Odoo để giữ services/ thuần Python.
if importlib.util.find_spec("odoo") is not None:
    models = importlib.import_module(".models", __name__)
    wizard = importlib.import_module(".wizard", __name__)
    controllers = importlib.import_module(".controllers", __name__)
