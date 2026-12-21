"""Independent inputs for acceptance tests. No service calls or refund calculations."""

import json
from pathlib import Path
from typing import Any

DATA = Path(__file__).with_name("data")
Record = dict[str, Any]


def refund_input(case_id: str) -> Record:
    """Read a fresh case without passing the reference outcome to the driver."""
    inputs = json.loads((DATA / "inputs.json").read_text(encoding="utf8"))
    policies = json.loads((DATA / "policies.json").read_text(encoding="utf8"))
    code = "GOCSETUP-V1"
    if case_id.startswith("TM-"):
        code = "TECHMART-V1"
        case = json.loads((DATA / "techmart.json").read_text(encoding="utf8"))[case_id]
        initial = inputs[case["base"]] if "base" in case else case["initial"]
    else:
        initial = inputs[case_id]
    policy = next(item for item in policies if item["code"] == code)
    return {**initial, "sale_policy": policy}


def actors() -> dict[str, Record]:
    """Synthetic identities only. Odoo groups are assigned by the addon fixture."""
    return {
        "alice": {"role": "customer", "verified": True},
        "guest": {"role": "customer", "verified": False},
        "bob": {"role": "customer", "verified": True},
        **{role: {"role": role} for role in (
            "reception", "warehouse", "approver", "cashier", "manager"
        )},
    }


def special_orders() -> dict[str, Record]:
    return {
        "channels": {"lines": [
            {"source": "sales", "order": 1, "line": 1, "sku": "M", "paid": 400_000},
            {"source": "sales", "order": 1, "line": 2, "sku": "M", "paid": 350_000},
            {"source": "pos", "order": 1, "line": 2, "sku": "M", "paid": 320_000},
        ]},
        "partial": {"quantity": 2, "returned": 1},
        "serial": {"serials": ["A", "B"], "open_serials": ["A"]},
        "voucher": {
            "prices": {"A": 600_000, "B": 400_000}, "discount": 100_000,
            "threshold": 1_000_000, "policy": "recover_difference", "collected": 900_000,
            "allocated": {"A": 540_000, "B": 360_000},
        },
    }
