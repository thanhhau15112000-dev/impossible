"""Example script calling read-only GHN APIs using credentials from .env."""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
from typing import Any
import urllib.error
import urllib.request

ENV_URLS: dict[str, str] = {
    "staging": "https://dev-online-gateway.ghn.vn",
    "production": "https://online-gateway.ghn.vn",
}

DEFAULT_ENV_PATH = Path(__file__).resolve().parent.parent / ".env"


class GhnApiError(RuntimeError):
    """Raised when a GHN API call fails without leaking credentials."""


def load_env_file(env_path: Path) -> dict[str, str]:
    """Load key=value pairs from .env without modifying os.environ."""
    if not env_path.exists():
        return {}
    values: dict[str, str] = {}
    for line in env_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        cleaned = value.strip()
        if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in ("'", '"'):
            cleaned = cleaned[1:-1]
        values[key.strip()] = cleaned
    return values


def resolve_config(env_path: Path) -> tuple[str, str, str, str]:
    """Return (env_name, base_url, token, shop_id) with OS env taking precedence."""
    file_env = load_env_file(env_path)

    def get_setting(key: str, default: str = "") -> str:
        return os.environ.get(key, file_env.get(key, default)).strip()

    env_name = (get_setting("GHN_ENV", "staging") or "staging").lower()
    default_url = ENV_URLS.get(env_name, ENV_URLS["staging"])
    base_url = (get_setting("GHN_API_BASE_URL", default_url) or default_url).rstrip("/")
    token = get_setting("GHN_TOKEN")
    shop_id = get_setting("GHN_SHOP_ID")
    return env_name, base_url, token, shop_id


def ghn_get(
    base_url: str,
    path: str,
    token: str,
    shop_id: str | None = None,
    timeout: int = 15,
) -> dict[str, Any]:
    """Send a GET request to GHN and return the decoded JSON payload."""
    headers: dict[str, str] = {
        "Token": token,
        "Content-Type": "application/json",
    }
    if shop_id:
        headers["ShopId"] = shop_id

    url = f"{base_url.rstrip('/')}{path}"
    request = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw_body = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        try:
            err_json = json.loads(detail)
            message = err_json.get("code_message_value") or err_json.get("message") or detail
        except json.JSONDecodeError:
            message = detail
        raise GhnApiError(f"HTTP {exc.code} khi goi {path}: {message}") from None
    except urllib.error.URLError as exc:
        raise GhnApiError(f"Loi ket noi khi goi {path}: {exc.reason}") from None
    except TimeoutError:
        raise GhnApiError(f"Het thoi gian cho ({timeout}s) khi goi {path}.") from None

    try:
        payload = json.loads(raw_body)
    except json.JSONDecodeError as exc:
        raise GhnApiError(f"Phan hoi khong phai JSON hop le tu {path}.") from exc

    if not isinstance(payload, dict):
        raise GhnApiError(f"Phan hoi JSON khong dung dinh dang object tu {path}.")
    if payload.get("code") != 200:
        raise GhnApiError(f"GHN tra code={payload.get('code')}: {payload.get('message')}")
    return payload


def pick_shop_id(shops: list[dict[str, Any]], configured_shop_id: str) -> str:
    """Use configured_shop_id if set, otherwise pick the first active shop."""
    if configured_shop_id:
        return configured_shop_id
    for shop in shops:
        if shop.get("status") == 1 and shop.get("_id"):
            return str(shop["_id"])
    for shop in shops:
        if shop.get("_id"):
            return str(shop["_id"])
    return ""


def main(env_path: Path = DEFAULT_ENV_PATH) -> int:
    """Fetch shops and new 2-level provinces as a read-only smoke test."""
    env_name, base_url, token, configured_shop_id = resolve_config(env_path)
    if not token:
        print(
            "Thieu GHN_TOKEN trong .env. Chay: python scripts/set_ghn_key.py",
            file=sys.stderr,
        )
        return 1

    print(f"Moi truong: {env_name} ({base_url})")
    try:
        shop_resp = ghn_get(base_url, "/shiip/public-api/v2/shop/all?offset=0&limit=20", token)
        shops = shop_resp.get("data", {}).get("shops") or []
        print(f"\n[1/2] Danh sach shop ({len(shops)}):")
        for shop in shops:
            print(
                f"  - _id={shop.get('_id')} | status={shop.get('status')} | name={shop.get('name')}"
            )

        shop_id = pick_shop_id(shops, configured_shop_id)
        if not shop_id:
            print("\nKhong co ShopId de goi API danh muc tinh/thanh.")
            print("Tao shop truoc tren GHN portal hoac dien GHN_SHOP_ID vao .env.")
            return 0

        if not configured_shop_id:
            print(f"\n(Tu chon tam GHN_SHOP_ID={shop_id}. Nen luu vao .env.)")

        province_resp = ghn_get(
            base_url,
            "/shiip/public-api/v3/master-data/province/all?offset=0&limit=200",
            token,
            shop_id=shop_id,
        )
        provinces = province_resp.get("data") or []
        print(f"\n[2/2] Tinh/thanh model moi ({len(provinces)}):")
        for item in provinces[:5]:
            print(f"  - _id={item.get('_id')} | name={item.get('name')}")
        if len(provinces) > 5:
            print(f"  ... va {len(provinces) - 5} tinh/thanh khac.")
    except GhnApiError as exc:
        print(f"Loi API GHN: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
