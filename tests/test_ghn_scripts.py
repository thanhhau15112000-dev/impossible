"""Unit tests for scripts/set_ghn_key.py and scripts/ghn_example.py."""

from __future__ import annotations

import importlib.util
import io
import json
from pathlib import Path
import sys
from typing import Any
import urllib.error
import urllib.request

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_script(name: str, filename: str) -> Any:
    path = REPO_ROOT / "scripts" / filename
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


set_ghn_key = _load_script("set_ghn_key_script", "set_ghn_key.py")
ghn_example = _load_script("ghn_example_script", "ghn_example.py")


class _FakeResponse:
    def __init__(self, payload: dict[str, Any]) -> None:
        self._data = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._data

    def __enter__(self) -> _FakeResponse:
        return self

    def __exit__(self, *args: object) -> None:
        return None


def test_parse_env_choice() -> None:
    assert set_ghn_key.parse_env_choice("") == "staging"
    assert set_ghn_key.parse_env_choice("1") == "staging"
    assert set_ghn_key.parse_env_choice("2") == "production"
    assert set_ghn_key.parse_env_choice("PROD") == "production"
    with pytest.raises(ValueError):
        set_ghn_key.parse_env_choice("3")


def test_validate_token_and_shop_id() -> None:
    assert set_ghn_key.validate_token("  abc-123  ") == "abc-123"
    with pytest.raises(ValueError):
        set_ghn_key.validate_token("   ")
    with pytest.raises(ValueError):
        set_ghn_key.validate_token("bad token")
    with pytest.raises(ValueError):
        set_ghn_key.validate_token("bad\ntoken")

    assert set_ghn_key.validate_shop_id("") == ""
    assert set_ghn_key.validate_shop_id("00196560") == "196560"
    with pytest.raises(ValueError):
        set_ghn_key.validate_shop_id("0")
    with pytest.raises(ValueError):
        set_ghn_key.validate_shop_id("-5")
    with pytest.raises(ValueError):
        set_ghn_key.validate_shop_id("abc")


def test_upsert_env_file_preserves_existing_keys_and_values(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("# comment\nODOO_SECRET=a=b==\nGHN_TOKEN=old", encoding="utf-8")

    set_ghn_key.upsert_env_file(
        env_file,
        {
            "GHN_ENV": "staging",
            "GHN_TOKEN": "new-token",
            "GHN_SHOP_ID": "12345",
        },
    )

    text = env_file.read_text(encoding="utf-8")
    assert "# comment" in text
    assert "ODOO_SECRET=a=b==" in text
    assert "GHN_TOKEN=new-token" in text
    assert "GHN_ENV=staging" in text
    assert "GHN_SHOP_ID=12345" in text
    assert text.endswith("\n")


def test_save_ghn_config_clears_shop_id_on_env_switch(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    set_ghn_key.save_ghn_config(env_file, "staging", "tok-staging", "196560")

    same_env = set_ghn_key.save_ghn_config(env_file, "staging", "tok-staging-2", "")
    assert same_env["GHN_SHOP_ID"] == "196560"

    switched = set_ghn_key.save_ghn_config(env_file, "production", "tok-prod", "")
    assert switched["GHN_ENV"] == "production"
    assert switched["GHN_API_BASE_URL"] == "https://online-gateway.ghn.vn"
    assert switched["GHN_SHOP_ID"] == ""


def test_load_env_file_strips_quotes(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("A='x=y'\nB=\"tok\"\n# ignore\nC=plain\n", encoding="utf-8")
    assert ghn_example.load_env_file(env_file) == {"A": "x=y", "B": "tok", "C": "plain"}


def test_ghn_get_headers_and_error_does_not_leak_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[urllib.request.Request] = []

    def fake_urlopen(req: urllib.request.Request, timeout: int = 15) -> _FakeResponse:
        seen.append(req)
        return _FakeResponse({"code": 200, "message": "Success", "data": []})

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    ghn_example.ghn_get("https://dev-online-gateway.ghn.vn/", "/shiip/test", "secret-tok")
    assert seen[0].full_url == "https://dev-online-gateway.ghn.vn/shiip/test"
    assert seen[0].get_header("Token") == "secret-tok"
    assert seen[0].get_header("Shopid") is None

    ghn_example.ghn_get(
        "https://dev-online-gateway.ghn.vn",
        "/shiip/test2",
        "secret-tok",
        shop_id="92837",
    )
    assert seen[1].get_header("Shopid") == "92837"

    def fake_http_error(req: urllib.request.Request, timeout: int = 15) -> _FakeResponse:
        raise urllib.error.HTTPError(
            req.full_url,
            401,
            "Unauthorized",
            {},  # type: ignore[arg-type]
            io.BytesIO(b'{"message":"Invalid token"}'),
        )

    monkeypatch.setattr(urllib.request, "urlopen", fake_http_error)
    with pytest.raises(ghn_example.GhnApiError) as exc_info:
        ghn_example.ghn_get("https://dev-online-gateway.ghn.vn", "/shiip/test", "secret-tok")
    assert "HTTP 401" in str(exc_info.value)
    assert "secret-tok" not in str(exc_info.value)


def test_ghn_example_main_missing_token(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.delenv("GHN_TOKEN", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text("", encoding="utf-8")

    code = ghn_example.main(env_file)
    assert code == 1
    assert "set_ghn_key.py" in capsys.readouterr().err


def test_ghn_example_main_happy_path_auto_picks_active_shop(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.delenv("GHN_TOKEN", raising=False)
    monkeypatch.delenv("GHN_SHOP_ID", raising=False)
    monkeypatch.delenv("GHN_ENV", raising=False)
    monkeypatch.delenv("GHN_API_BASE_URL", raising=False)

    env_file = tmp_path / ".env"
    env_file.write_text("GHN_ENV=staging\nGHN_TOKEN=dummy-token\n", encoding="utf-8")

    def fake_urlopen(req: urllib.request.Request, timeout: int = 15) -> _FakeResponse:
        if "/v2/shop/all" in req.full_url:
            return _FakeResponse(
                {
                    "code": 200,
                    "message": "Success",
                    "data": {
                        "shops": [
                            {"_id": 111, "name": "Inactive", "status": 0},
                            {"_id": 222, "name": "Active Shop", "status": 1},
                        ]
                    },
                }
            )
        assert req.get_header("Shopid") == "222"
        return _FakeResponse(
            {
                "code": 200,
                "message": "Success",
                "data": [{"_id": 1000001, "name": "Ho Chi Minh"}],
            }
        )

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    code = ghn_example.main(env_file)
    out = capsys.readouterr().out
    assert code == 0
    assert "Active Shop" in out
    assert "GHN_SHOP_ID=222" in out
    assert "Ho Chi Minh" in out
    assert "dummy-token" not in out
