"""Đăng nhập MCP qua trình duyệt: OAuth 2.1 authorization code kèm PKCE.

Ứng dụng AI tự đăng ký, mở trình duyệt để người dùng đăng nhập Odoo và đồng ý, rồi đổi mã lấy
token. Token là API key phạm vi ``refund_agent.mcp``, nên thu hồi và phân quyền như key thường.
"""

import base64
import hashlib
import json
import secrets
from typing import Any
from urllib.parse import urlencode, urlsplit

from odoo import fields, http
from odoo.exceptions import AccessDenied
from odoo.http import request
from odoo.tools.misc import hash_sign, verify_hash_signed

from ..models.ir_http import MCP_SCOPE

CLIENT_SCOPE = "refund_agent.mcp_client"
LOOPBACK = ("localhost", "127.0.0.1", "::1")
TOKEN_DAYS = 7
CODE_SECONDS = 300


def _url(path: str) -> str:
    return request.httprequest.host_url.rstrip("/") + path


def _resource() -> str:
    return _url("/refund_agent/mcp")


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def _challenge(verifier: str) -> str:
    return base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()


def _redirect_key(uri: Any) -> tuple[str, str, str] | None:
    """Địa chỉ trả về trên máy người dùng, không tính cổng. None nếu không chấp nhận."""
    if not isinstance(uri, str) or len(uri) > 500:
        return None
    try:
        parts = urlsplit(uri)
        parts.port  # noqa: B018 - cổng sai thì ném lỗi
    except ValueError:
        return None
    if parts.scheme != "http" or parts.hostname not in LOOPBACK or parts.fragment or "@" in parts.netloc:
        return None
    return parts.hostname, parts.path, parts.query


def _client(client_id: Any) -> dict[str, Any] | None:
    try:
        return verify_hash_signed(request.env(su=True), CLIENT_SCOPE, client_id)
    except Exception:  # noqa: BLE001 - chuỗi do bên ngoài gửi, sai kiểu gì cũng là không hợp lệ
        return None


def _token_days(env: Any) -> int:
    limit = max(env.user.all_group_ids.mapped("api_key_duration"), default=0) or 1
    return int(min(TOKEN_DAYS, limit))


def _may_connect(env: Any) -> bool:
    return env.user.active and env.user._is_internal() and env["refund.agent.tools"]._allowed()


def _json(data: dict[str, Any], status: int = 200) -> Any:
    return request.make_json_response(data, headers=[("Cache-Control", "no-store")], status=status)


def _oauth_error(code: str, message: str) -> Any:
    return _json({"error": code, "error_description": message}, status=400)


class RefundMcpOauthController(http.Controller):
    @http.route(["/.well-known/oauth-protected-resource",
                 "/.well-known/oauth-protected-resource/refund_agent/mcp"],
                type="http", auth="none", methods=["GET"], save_session=False)
    def resource_metadata(self) -> Any:
        return _json({"resource": _resource(), "authorization_servers": [_url("")],
                      "bearer_methods_supported": ["header"]})

    @http.route("/.well-known/oauth-authorization-server", type="http", auth="none", methods=["GET"],
                save_session=False)
    def server_metadata(self) -> Any:
        return _json({
            "issuer": _url(""),
            "authorization_endpoint": _url("/web/refund_agent/authorize"),
            "token_endpoint": _url("/refund_agent/oauth/token"),
            "registration_endpoint": _url("/refund_agent/oauth/register"),
            "response_types_supported": ["code"],
            "grant_types_supported": ["authorization_code"],
            "code_challenge_methods_supported": ["S256"],
            "token_endpoint_auth_methods_supported": ["none"],
        })

    @http.route("/refund_agent/oauth/register", type="http", auth="none", methods=["POST"], csrf=False,
                save_session=False, max_content_length=8 * 1024)
    def register(self) -> Any:
        try:
            body = json.loads(request.httprequest.get_data())
            uris = body["redirect_uris"]
            name = str(body.get("client_name") or "Ứng dụng AI").strip()[:80]
        except (ValueError, KeyError, TypeError, AttributeError):
            return _oauth_error("invalid_client_metadata", "Cần JSON có redirect_uris.")
        if not isinstance(uris, list) or not 0 < len(uris) <= 5 or not all(map(_redirect_key, uris)):
            return _oauth_error("invalid_redirect_uri", "Chỉ nhận địa chỉ http trên máy người dùng.")
        # Không lưu gì: thông tin đăng ký nằm trong client_id có chữ ký.
        client_id = hash_sign(request.env(su=True), CLIENT_SCOPE, {"name": name, "uris": uris})
        return _json({
            "client_id": client_id, "client_name": name, "redirect_uris": uris,
            "grant_types": ["authorization_code"], "response_types": ["code"],
            "token_endpoint_auth_method": "none",
        }, status=201)

    # Đặt dưới /web để trang đăng nhập hiểu đây là trang của nhân viên.
    @http.route("/web/refund_agent/authorize", type="http", auth="user", methods=["GET", "POST"],
                website=True, sitemap=False)
    def authorize(self, **params: str) -> Any:
        client = _client(params.get("client_id"))
        redirect_uri = params.get("redirect_uri")
        key = _redirect_key(redirect_uri)
        if not client or not key or key not in map(_redirect_key, client["uris"]):
            # Chưa biết địa chỉ trả về có đáng tin không thì không chuyển hướng.
            return self._page({"problem": "Yêu cầu đăng nhập không hợp lệ. Hãy kết nối lại từ ứng dụng AI."}, 400)

        def back(**values: str) -> Any:
            if params.get("state"):
                values["state"] = params["state"]
            joint = "&" if urlsplit(redirect_uri).query else "?"
            return request.redirect(redirect_uri + joint + urlencode(values), code=303, local=False)

        if (params.get("response_type") != "code" or params.get("code_challenge_method") != "S256"
                or not 43 <= len(params.get("code_challenge", "")) <= 128
                or params.get("resource", _resource()).rstrip("/") != _resource()):
            return back(error="invalid_request")
        if not _may_connect(request.env):
            return self._page({"problem": "Chỉ nhân viên thuộc nhóm hoàn tiền được kết nối."}, 403)

        wrong_password = False
        if request.httprequest.method == "POST":
            if params.get("decision") != "allow":
                return back(error="access_denied")
            user = request.env.user
            try:
                user._check_credentials(
                    {"type": "password", "login": user.login, "password": params.get("password", "")},
                    {"interactive": True})
            except AccessDenied:
                wrong_password = True
            else:
                code = secrets.token_urlsafe(32)
                request.env["refund.mcp.oauth.code"].sudo().create({
                    "name": _sha256(code), "user_id": user.id, "client_id": params["client_id"],
                    "client_name": client["name"], "redirect_uri": redirect_uri,
                    "challenge": params["code_challenge"],
                    "expires_at": fields.Datetime.add(fields.Datetime.now(), seconds=CODE_SECONDS),
                })
                return back(code=code)

        keep = ("client_id", "redirect_uri", "response_type", "code_challenge", "code_challenge_method",
                "state", "resource", "scope")
        return self._page({
            "client_name": client["name"], "account": request.env.user, "days": _token_days(request.env),
            "hidden": {name: params[name] for name in keep if name in params},
            "wrong_password": wrong_password,
        })

    def _page(self, values: dict[str, Any], status: int = 200) -> Any:
        response = request.render("refund_agent.mcp_consent", values, status=status)
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Content-Security-Policy"] = "frame-ancestors 'none'"
        response.headers["Cache-Control"] = "no-store"
        return response

    @http.route("/refund_agent/oauth/token", type="http", auth="none", methods=["POST"], csrf=False,
                save_session=False, readonly=False, max_content_length=8 * 1024)
    def token(self, **params: str) -> Any:
        if params.get("grant_type") != "authorization_code":
            return _oauth_error("unsupported_grant_type", "Chỉ hỗ trợ authorization_code.")
        sudo = request.env(su=True)
        codes = sudo["refund.mcp.oauth.code"].search([("name", "=", _sha256(params.get("code", "")))], limit=1)
        row = codes.read(["user_id", "client_id", "client_name", "redirect_uri", "challenge", "expires_at"])
        if not row:
            return _oauth_error("invalid_grant", "Mã không hợp lệ hoặc đã dùng.")
        data = row[0]
        # Xóa trước khi kiểm: mã chỉ được thử một lần. Hai yêu cầu song song thì một bên lỗi ghi.
        codes.unlink()
        if (data["expires_at"] < fields.Datetime.now()
                or params.get("client_id") != data["client_id"]
                or params.get("redirect_uri") != data["redirect_uri"]
                or not secrets.compare_digest(_challenge(params.get("code_verifier", "")), data["challenge"])
                or params.get("resource", _resource()).rstrip("/") != _resource()):
            return _oauth_error("invalid_grant", "Mã không khớp yêu cầu hoặc đã hết hạn.")
        env = request.env(user=data["user_id"][0])
        if not _may_connect(env):
            return _oauth_error("invalid_grant", "Tài khoản không còn quyền kết nối.")
        days = _token_days(env)
        # Không sudo: Odoo tự chặn hạn vượt quyền.
        token = env["res.users.apikeys"]._generate(
            MCP_SCOPE, f"MCP: {data['client_name']}", fields.Datetime.add(fields.Datetime.now(), days=days))
        return _json({"access_token": token, "token_type": "Bearer", "expires_in": days * 86400})
