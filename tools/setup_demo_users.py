"""Thiết lập bộ 5 tài khoản demo thống nhất cho môi trường Odoo 19 cục bộ.

Bộ tài khoản: ``khach.demo``, ``cskh.demo``, ``kho.demo``, ``quanly.demo``,
``ketoan.demo`` (giữ nguyên ``admin`` và các user hệ thống).

Ví dụ (Windows PowerShell):
    py -3.12 tools/setup_demo_users.py --db gocsetup_demo --demo-password demo --dry-run
    py -3.12 tools/setup_demo_users.py --db gocsetup_demo --demo-password demo --cleanup-old
"""

from __future__ import annotations

import argparse
import getpass
import http.cookiejar
import json
import os
import sys
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Protocol

LOCAL_HOSTS: frozenset[str] = frozenset({"localhost", "127.0.0.1", "::1"})
SYSTEM_XML_IDS: tuple[str, ...] = (
    "base.user_root",
    "base.user_admin",
    "base.public_user",
    "base.template_portal_user_id",
)


@dataclass(frozen=True)
class DemoUserSpec:
    login: str
    name: str
    group_xml_ids: tuple[str, ...]
    prefer_xml_id: str | None = None
    share: bool = False


DEMO_USERS: tuple[DemoUserSpec, ...] = (
    DemoUserSpec(
        login="khach.demo",
        name="Khách hàng demo",
        group_xml_ids=("base.group_portal",),
        prefer_xml_id="gocsetup_demo.portal_user_kh01",
        share=True,
    ),
    DemoUserSpec(
        login="cskh.demo",
        name="CSKH / Bán hàng",
        group_xml_ids=(
            "base.group_user",
            "point_of_sale.group_pos_user",
            "refund_agent.group_refund_intake",
            "sales_team.group_sale_salesman_all_leads",
            "stock.group_stock_user",
        ),
    ),
    DemoUserSpec(
        login="kho.demo",
        name="Nhân viên Kho",
        group_xml_ids=(
            "base.group_user",
            "point_of_sale.group_pos_user",
            "refund_agent.group_refund_inspection",
            "stock.group_stock_user",
        ),
    ),
    DemoUserSpec(
        login="quanly.demo",
        name="Quản lý",
        group_xml_ids=(
            "base.group_user",
            "point_of_sale.group_pos_user",
            "refund_agent.group_refund_approval",
            "refund_agent.group_refund_manager",
            "refund_agent.group_refund_report",
            "sales_team.group_sale_salesman_all_leads",
        ),
    ),
    DemoUserSpec(
        login="ketoan.demo",
        name="Kế toán",
        group_xml_ids=(
            "account.group_account_readonly",
            "base.group_user",
            "point_of_sale.group_pos_user",
            "refund_agent.group_refund_payout",
            "refund_agent.group_refund_report",
            "sales_team.group_sale_salesman_all_leads",
        ),
    ),
)


class RpcClient(Protocol):
    def call_kw(
        self,
        model: str,
        method: str,
        args: list[Any] | None = None,
        kwargs: dict[str, Any] | None = None,
    ) -> Any: ...


class OdooRpcClient:
    """Client JSON-RPC tối giản chỉ dùng thư viện chuẩn Python."""

    def __init__(self, base_url: str, db: str, timeout: int = 20) -> None:
        self.base_url = base_url.rstrip("/")
        self.db = db
        self.timeout = timeout
        self._opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        )

    def _post(self, path: str, params: dict[str, Any]) -> Any:
        payload = json.dumps(
            {"jsonrpc": "2.0", "method": "call", "params": params, "id": 1}
        ).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}{path}",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        with self._opener.open(req, timeout=self.timeout) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        if "error" in body:
            err = body["error"]
            msg = err.get("data", {}).get("message") or err.get("message") or str(err)
            raise RuntimeError(f"Odoo RPC error: {msg}")
        return body.get("result")

    def authenticate(self, login: str, password: str) -> dict[str, Any]:
        result = self._post(
            "/web/session/authenticate",
            {"db": self.db, "login": login, "password": password},
        )
        if not isinstance(result, dict) or not result.get("uid"):
            raise RuntimeError(f"Đăng nhập thất bại cho '{login}'.")
        return result

    def call_kw(
        self,
        model: str,
        method: str,
        args: list[Any] | None = None,
        kwargs: dict[str, Any] | None = None,
    ) -> Any:
        return self._post(
            "/web/dataset/call_kw",
            {
                "model": model,
                "method": method,
                "args": args or [],
                "kwargs": kwargs or {},
            },
        )


def is_local_url(url: str) -> bool:
    """Chỉ cho phép chạy mặc định trên địa chỉ loopback cục bộ."""
    parsed = urllib.parse.urlparse(url)
    host = (parsed.hostname or "").lower()
    return parsed.scheme in ("http", "https") and host in LOCAL_HOSTS


def resolve_xml_ids(client: RpcClient, xml_ids: list[str]) -> dict[str, int]:
    """Ánh xạ ``module.name`` → ``res_id`` từ ``ir.model.data``."""
    resolved: dict[str, int] = {}
    unique_ids = sorted(set(xml_ids))
    if not unique_ids:
        return resolved

    pairs = []
    for xml_id in unique_ids:
        if "." not in xml_id:
            raise ValueError(f"XML ID không hợp lệ: {xml_id}")
        module, name = xml_id.split(".", 1)
        pairs.append((module, name))

    modules = sorted({m for m, _ in pairs})
    names = sorted({n for _, n in pairs})
    rows = client.call_kw(
        "ir.model.data",
        "search_read",
        [[["module", "in", modules], ["name", "in", names]]],
        {"fields": ["module", "name", "res_id", "model"]},
    )
    wanted = set(pairs)
    for row in rows:
        key = (row["module"], row["name"])
        if key in wanted:
            resolved[f"{key[0]}.{key[1]}"] = int(row["res_id"])
    return resolved


def validate_group_ids(
    specs: tuple[DemoUserSpec, ...],
    resolved_groups: dict[str, int],
) -> None:
    """Dừng sớm nếu thiếu bất kỳ nhóm quyền bắt buộc nào."""
    missing = sorted(
        {xml_id for spec in specs for xml_id in spec.group_xml_ids if xml_id not in resolved_groups}
    )
    if missing:
        raise RuntimeError(
            "Thiếu nhóm quyền trong database (kiểm tra refund_agent và gocsetup_demo đã cài chưa): "
            + ", ".join(missing)
        )


def _find_target_user(
    client: RpcClient,
    spec: DemoUserSpec,
    resolved_users: dict[str, int],
) -> dict[str, Any] | None:
    existing = client.call_kw(
        "res.users",
        "search_read",
        [[["login", "=", spec.login], ["active", "in", [True, False]]]],
        {"fields": ["id", "login", "name", "active"], "limit": 1},
    )
    if existing:
        return dict(existing[0])
    if spec.prefer_xml_id and spec.prefer_xml_id in resolved_users:
        uid = resolved_users[spec.prefer_xml_id]
        rows = client.call_kw(
            "res.users",
            "search_read",
            [[["id", "=", uid], ["active", "in", [True, False]]]],
            {"fields": ["id", "login", "name", "active"], "limit": 1},
        )
        if rows:
            return dict(rows[0])
    return None


def sync_demo_users(
    client: RpcClient,
    demo_password: str,
    *,
    dry_run: bool = False,
    cleanup_old: bool = False,
    specs: tuple[DemoUserSpec, ...] = DEMO_USERS,
) -> dict[str, Any]:
    """Đồng bộ 5 tài khoản demo theo kiểu idempotent (chạy nhiều lần không tạo trùng)."""
    all_group_xml_ids = [gid for spec in specs for gid in spec.group_xml_ids]
    prefer_xml_ids = [spec.prefer_xml_id for spec in specs if spec.prefer_xml_id]
    resolved_groups = resolve_xml_ids(client, all_group_xml_ids)
    validate_group_ids(specs, resolved_groups)
    resolved_users = resolve_xml_ids(client, [*SYSTEM_XML_IDS, *prefer_xml_ids])

    admin_rows = client.call_kw(
        "res.users",
        "search_read",
        [[["id", "=", resolved_users.get("base.user_admin", 2)]]],
        {"fields": ["id", "company_id"], "limit": 1},
    )
    company_id = admin_rows[0]["company_id"][0] if admin_rows and admin_rows[0].get("company_id") else None

    keep_ids: set[int] = {
        resolved_users[x] for x in SYSTEM_XML_IDS if x in resolved_users
    }
    actions: list[str] = []

    for spec in specs:
        group_ids = sorted({resolved_groups[gid] for gid in spec.group_xml_ids})
        target = _find_target_user(client, spec, resolved_users)
        if target is not None:
            uid = int(target["id"])
            keep_ids.add(uid)
            vals: dict[str, Any] = {
                "login": spec.login,
                "active": True,
                "group_ids": [(6, 0, group_ids)],
            }
            if not dry_run:
                vals["password"] = demo_password
                client.call_kw("res.users", "write", [[uid], vals])
            actions.append(f"UPDATE uid={uid} ({target['login']} -> {spec.login})")
        else:
            vals = {
                "name": spec.name,
                "login": spec.login,
                "active": True,
                "group_ids": [(6, 0, group_ids)],
            }
            if company_id is not None:
                vals["company_id"] = company_id
                vals["company_ids"] = [(6, 0, [company_id])]
            if not dry_run:
                vals["password"] = demo_password
                uid = int(client.call_kw("res.users", "create", [vals]))
                keep_ids.add(uid)
                actions.append(f"CREATE uid={uid} ({spec.login})")
            else:
                actions.append(f"CREATE ({spec.login})")

    archived: list[str] = []
    if cleanup_old:
        others = client.call_kw(
            "res.users",
            "search_read",
            [[["active", "=", True], ["id", "not in", sorted(keep_ids)]]],
            {"fields": ["id", "login"]},
        )
        if others:
            other_ids = [int(row["id"]) for row in others]
            if not dry_run:
                client.call_kw("res.users", "write", [other_ids, {"active": False}])
            archived = [f"{row['id']}:{row['login']}" for row in others]

    return {"actions": actions, "archived": archived}


def verify_demo_logins(
    base_url: str,
    db: str,
    demo_password: str,
    specs: tuple[DemoUserSpec, ...] = DEMO_USERS,
) -> list[str]:
    """Đăng nhập thử từng tài khoản demo để xác nhận cấu hình hoạt động thật."""
    verified: list[str] = []
    for spec in specs:
        checker = OdooRpcClient(base_url, db)
        session = checker.authenticate(spec.login, demo_password)
        verified.append(f"{spec.login} (uid={session['uid']})")
    return verified


def _secret(arg_val: str | None, env_name: str, prompt: str) -> str:
    value = arg_val if arg_val is not None else os.environ.get(env_name)
    if value:
        return value
    if sys.stdin.isatty():
        entered = getpass.getpass(prompt)
        if entered:
            return entered
    raise SystemExit(f"Thiếu mật khẩu: truyền cờ tương ứng hoặc đặt biến môi trường {env_name}.")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Tạo hoặc đồng bộ 5 tài khoản demo thống nhất trên Odoo 19 cục bộ.",
    )
    parser.add_argument("--url", default="http://127.0.0.1:8069", help="URL Odoo cục bộ.")
    parser.add_argument("--db", default="gocsetup_demo", help="Tên database Odoo.")
    parser.add_argument("--admin-login", default="admin", help="Tài khoản quản trị Odoo.")
    parser.add_argument("--admin-password", default=None, help="Hoặc đặt ODOO_ADMIN_PASSWORD.")
    parser.add_argument("--demo-password", default=None, help="Hoặc đặt ODOO_DEMO_PASSWORD.")
    parser.add_argument(
        "--cleanup-old",
        action="store_true",
        help="Ẩn (active=False) mọi tài khoản active khác ngoài admin và 5 acc .demo.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Chỉ in kế hoạch, không ghi thay đổi vào database.",
    )
    parser.add_argument(
        "--allow-remote",
        action="store_true",
        help="Cho phép chạy với URL ngoài localhost (cẩn thận với staging/production).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if not args.allow_remote and not is_local_url(args.url):
        raise SystemExit(
            f"Từ chối chạy trên URL không phải localhost ({args.url}). "
            "Chỉ truyền --allow-remote nếu chắc chắn đây là môi trường thử nghiệm."
        )

    admin_pw = _secret(args.admin_password, "ODOO_ADMIN_PASSWORD", "Mật khẩu admin Odoo: ")
    demo_pw = (
        args.demo_password or os.environ.get("ODOO_DEMO_PASSWORD") or ""
        if args.dry_run
        else _secret(args.demo_password, "ODOO_DEMO_PASSWORD", "Mật khẩu cho 5 tài khoản .demo: ")
    )

    client = OdooRpcClient(args.url, args.db)
    client.authenticate(args.admin_login, admin_pw)

    result = sync_demo_users(
        client,
        demo_pw,
        dry_run=args.dry_run,
        cleanup_old=args.cleanup_old,
    )
    prefix = "[DRY-RUN] " if args.dry_run else ""
    for line in result["actions"]:
        print(f"{prefix}{line}")
    if result["archived"]:
        print(f"{prefix}ARCHIVED: {', '.join(result['archived'])}")

    if not args.dry_run:
        verified = verify_demo_logins(args.url, args.db, demo_pw)
        print("VERIFIED:", ", ".join(verified))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
