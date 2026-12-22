"""Addon hỗ trợ hoàn tiền refund_agent trên Odoo 19 Community."""

import sys
from typing import TYPE_CHECKING

if not TYPE_CHECKING and "odoo" in sys.modules:
    from . import models
