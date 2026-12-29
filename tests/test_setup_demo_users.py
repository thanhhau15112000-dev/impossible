"""Unit tests cho tools/setup_demo_users.py (chạy giả lập RPC, không đụng Odoo thật)."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

TOOLS_DIR = Path(__file__).resolve().parent.parent / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import setup_demo_users as sdu  # noqa: E402


class FakeClient:
    def __init__(self, xml_map: dict[str, int], users: list[dict[str, Any]]) -> None:
        self.xml_map = dict(xml_map)
        self.users = [dict(u) for u in users]
        self.next_id = max((u["id"] for u in users), default=10) + 1
        self.writes: list[tuple[list[int], dict[str, Any]]] = []
        self.creates: list[dict[str, Any]] = []

    def call_kw(
        self,
        model: str,
        method: str,
        args: list[Any] | None = None,
        kwargs: dict[str, Any] | None = None,
    ) -> Any:
        args = args or []
        if model == "ir.model.data" and method == "search_read":
            rows = []
            for key, res_id in self.xml_map.items():
                module, name = key.split(".", 1)
                rows.append({"module": module, "name": name, "res_id": res_id, "model": "x"})
            return rows

        if model == "res.users" and method == "search_read":
            domain = args[0] if args else []
            matched = []
            for u in self.users:
                ok = True
                for cond in domain:
                    field, op, val = cond
                    if op == "=" and u.get(field) != val:
                        ok = False
                    elif op == "in" and u.get(field) not in val:
                        ok = False
                    elif op == "not in" and u.get(field) in val:
                        ok = False
                if ok:
                    matched.append(dict(u))
            return matched

        if model == "res.users" and method == "write":
            ids, vals = args[0], args[1]
            self.writes.append((list(ids), dict(vals)))
            for u in self.users:
                if u["id"] in ids:
                    u.update({k: v for k, v in vals.items() if k != "password"})
            return True

        if model == "res.users" and method == "create":
            vals = dict(args[0])
            uid = self.next_id
            self.next_id += 1
            vals["id"] = uid
            vals.setdefault("company_id", [1, "Co"])
            self.creates.append(vals)
            self.users.append(vals)
            return uid

        raise AssertionError(f"Unexpected call: {model}.{method}({args})")


def _base_xml_map() -> dict[str, int]:
    mapping = {
        "base.user_root": 1,
        "base.user_admin": 2,
        "base.public_user": 3,
        "base.template_portal_user_id": 4,
        "gocsetup_demo.portal_user_kh01": 7,
    }
    gid = 100
    for spec in sdu.DEMO_USERS:
        for xml_id in spec.group_xml_ids:
            if xml_id not in mapping:
                mapping[xml_id] = gid
                gid += 1
    return mapping


def test_is_local_url_rejects_remote_hosts() -> None:
    assert sdu.is_local_url("http://127.0.0.1:8069")
    assert sdu.is_local_url("http://localhost:8069")
    assert sdu.is_local_url("http://[::1]:8069")
    assert not sdu.is_local_url("https://staging.example.com")
    assert not sdu.is_local_url("ftp://localhost:8069")


def test_validate_group_ids_reports_missing_groups() -> None:
    xml_map = _base_xml_map()
    xml_map.pop("refund_agent.group_refund_manager")
    with pytest.raises(RuntimeError, match="group_refund_manager"):
        sdu.validate_group_ids(sdu.DEMO_USERS, xml_map)


def test_sync_is_idempotent_and_reuses_kh01_and_archives_old() -> None:
    users = [
        {"id": 1, "login": "__system__", "name": "Bot", "active": False, "company_id": [1, "Co"]},
        {"id": 2, "login": "admin", "name": "Admin", "active": True, "company_id": [1, "Co"]},
        {"id": 3, "login": "public", "name": "Public", "active": False, "company_id": [1, "Co"]},
        {"id": 4, "login": "portaltemplate", "name": "Tpl", "active": False, "company_id": [1, "Co"]},
        {"id": 7, "login": "kh01@example.com", "name": "KH01", "active": True, "company_id": [1, "Co"]},
        {"id": 39, "login": "tiepnhan@gocsetup.example", "name": "Old", "active": True, "company_id": [1, "Co"]},
    ]
    client = FakeClient(_base_xml_map(), users)

    res1 = sdu.sync_demo_users(client, "demo_pw", cleanup_old=True)
    assert any("kh01@example.com -> khach.demo" in a for a in res1["actions"])
    assert res1["archived"] == ["39:tiepnhan@gocsetup.example"]
    assert len(client.creates) == 4

    # Chạy lần hai không tạo thêm bất kỳ user nào.
    res2 = sdu.sync_demo_users(client, "demo_pw", cleanup_old=True)
    assert len(client.creates) == 4
    assert all(line.startswith("UPDATE ") for line in res2["actions"])
    assert res2["archived"] == []

    # Đảm bảo Odoo 19 field group_ids được dùng (không phải groups_id).
    for _, vals in client.writes:
        assert "groups_id" not in vals


def test_dry_run_performs_no_writes_or_creates() -> None:
    users = [
        {"id": 2, "login": "admin", "name": "Admin", "active": True, "company_id": [1, "Co"]},
        {"id": 7, "login": "kh01@example.com", "name": "KH01", "active": True, "company_id": [1, "Co"]},
        {"id": 39, "login": "old@gocsetup.example", "name": "Old", "active": True, "company_id": [1, "Co"]},
    ]
    client = FakeClient(_base_xml_map(), users)

    res = sdu.sync_demo_users(client, "", dry_run=True, cleanup_old=True)
    assert client.writes == []
    assert client.creates == []
    assert len(res["actions"]) == 5
    assert res["archived"] == ["39:old@gocsetup.example"]
