"""Interactive terminal helper to save GHN API credentials into .env."""

from __future__ import annotations

import getpass
import os
from pathlib import Path
import sys
import tempfile

ENV_URLS: dict[str, str] = {
    "staging": "https://dev-online-gateway.ghn.vn",
    "production": "https://online-gateway.ghn.vn",
}

DEFAULT_ENV_PATH = Path(__file__).resolve().parent.parent / ".env"


def parse_env_choice(raw: str) -> str:
    """Map user input to 'staging' or 'production'."""
    value = raw.strip().lower()
    if value in ("", "1", "staging", "dev", "sandbox"):
        return "staging"
    if value in ("2", "production", "prod"):
        return "production"
    raise ValueError(f"Moi truong khong hop le: {raw!r}. Chon 1 (staging) hoac 2 (production).")


def validate_token(raw: str) -> str:
    """Validate and normalize a GHN API token without echoing it."""
    token = raw.strip()
    if not token:
        raise ValueError("Token khong duoc de trong.")
    if any(ch.isspace() for ch in token):
        raise ValueError("Token khong duoc chua khoang trang hoac ky tu xuong dong.")
    return token


def validate_shop_id(raw: str) -> str:
    """Validate an optional positive integer GHN ShopId."""
    value = raw.strip()
    if not value:
        return ""
    if not value.isascii() or not value.isdigit() or int(value) <= 0:
        raise ValueError("ShopId phai la so nguyen duong (hoac de trong).")
    return str(int(value))


def read_env_values(env_path: Path) -> dict[str, str]:
    """Read key=value pairs from an existing .env file."""
    if not env_path.exists():
        return {}
    values: dict[str, str] = {}
    for line in env_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        values[key.strip()] = value.strip()
    return values


def upsert_env_file(env_path: Path, updates: dict[str, str]) -> None:
    """Update or append keys in env_path while preserving unrelated lines."""
    lines: list[str] = []
    if env_path.exists():
        lines = env_path.read_text(encoding="utf-8").splitlines()

    seen: set[str] = set()
    output: list[str] = []
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            output.append(line)
            continue
        key = stripped.split("=", 1)[0].strip()
        if key in updates:
            output.append(f"{key}={updates[key]}")
            seen.add(key)
        else:
            output.append(line)

    missing = [key for key in updates if key not in seen]
    if missing:
        if output and output[-1].strip():
            output.append("")
        for key in missing:
            output.append(f"{key}={updates[key]}")

    content = "\n".join(output) + "\n"
    env_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=env_path.parent, prefix=".env.tmp.")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
        tmp_path.replace(env_path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def save_ghn_config(env_path: Path, env_name: str, token: str, shop_id: str) -> dict[str, str]:
    """Build and persist GHN settings, clearing stale ShopId when switching env."""
    if env_name not in ENV_URLS:
        raise ValueError(f"Moi truong khong hop le: {env_name!r}")
    existing = read_env_values(env_path)
    previous_env = existing.get("GHN_ENV", "").strip().lower()

    if shop_id:
        resolved_shop_id = shop_id
    elif previous_env and previous_env != env_name:
        resolved_shop_id = ""
    else:
        resolved_shop_id = existing.get("GHN_SHOP_ID", "")

    updates = {
        "GHN_ENV": env_name,
        "GHN_API_BASE_URL": ENV_URLS[env_name],
        "GHN_TOKEN": token,
        "GHN_SHOP_ID": resolved_shop_id,
    }
    upsert_env_file(env_path, updates)
    return updates


def main(env_path: Path = DEFAULT_ENV_PATH) -> int:
    """Prompt the user for GHN credentials and save them to .env."""
    print("=== Luu cau hinh GHN API vao .env ===")
    print("1) staging    (https://dev-online-gateway.ghn.vn) [mac dinh]")
    print("2) production (https://online-gateway.ghn.vn)")
    print("Lay token tai: https://developer.ghn.dev/account (staging)")
    print("           hoac https://developer.ghn.vn/account (production)")
    print()

    try:
        env_name = parse_env_choice(input("Chon moi truong [1]: "))
        token = validate_token(getpass.getpass("Dan GHN Token (ky tu se bi an): "))
        shop_id = validate_shop_id(input("Nhap GHN_SHOP_ID (de trong de bo qua / giu nguyen): "))
    except (KeyboardInterrupt, EOFError):
        print("\nDa huy, khong thay doi .env.")
        return 130
    except ValueError as exc:
        print(f"Loi: {exc}", file=sys.stderr)
        return 1

    saved = save_ghn_config(env_path, env_name, token, shop_id)
    print()
    print(f"Da luu vao: {env_path}")
    print(f"  GHN_ENV          = {saved['GHN_ENV']}")
    print(f"  GHN_API_BASE_URL = {saved['GHN_API_BASE_URL']}")
    print(f"  GHN_TOKEN        = <da luu, {len(saved['GHN_TOKEN'])} ky tu>")
    print(f"  GHN_SHOP_ID      = {saved['GHN_SHOP_ID'] or '<de trong>'}")
    print()
    print("Chay thu example: python scripts/ghn_example.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
