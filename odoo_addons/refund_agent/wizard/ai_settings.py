"""Cấu hình trợ lý AI (chính & danh sách dự phòng) cho từng công ty."""

import json
import uuid

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from ..models.agent import _post, read_fallbacks
from ..services.agent import AgentError
from ..services.llm import DEFAULT_ANTHROPIC_MODEL, DEFAULT_GROQ_MODEL, normalize_base_url, open_conversation

PROVIDERS = [("anthropic", "Anthropic"), ("openai", "OpenAI"), ("groq", "Groq")]
CUSTOM_MODEL = "__custom__"
MODEL_CHOICES: dict[str, list[tuple[str, str]]] = {
    "anthropic": [
        ("claude-sonnet-5-6", "Claude Sonnet 5.6"),
        ("claude-opus-5-6", "Claude Opus 5.6"),
        ("claude-fable-5-2", "Claude Fable 5.2"),
        ("claude-sonnet-5-5", "Claude Sonnet 5.5"),
        ("claude-haiku-5-5", "Claude Haiku 5.5"),
        (CUSTOM_MODEL, "Khác"),
    ],
    "openai": [
        ("gpt-4.1", "GPT-4.1"),
        ("gpt-4.1-mini", "GPT-4.1 mini"),
        ("gpt-4o", "GPT-4o"),
        ("gpt-4o-mini", "GPT-4o mini"),
        (CUSTOM_MODEL, "Khác"),
    ],
    "groq": [
        ("openai/gpt-oss-20b", "GPT-OSS 20B"),
        ("openai/gpt-oss-120b", "GPT-OSS 120B"),
        ("llama-3.3-70b-versatile", "Llama 3.3 70B Versatile"),
        ("llama-3.1-8b-instant", "Llama 3.1 8B Instant"),
        (CUSTOM_MODEL, "Khác"),
    ],
}
DEFAULT_MODELS: dict[str, str] = {
    "anthropic": "claude-sonnet-5-6",
    "openai": "gpt-4.1-mini",
    "groq": DEFAULT_GROQ_MODEL,
}
LEGACY_KEYS = (
    "provider", "api_key", "model", "base_url",
    "fallback_provider", "fallback_api_key", "fallback_model", "fallback_base_url",
)
CHECK_PROBLEMS = {
    "auth": "Nhà cung cấp từ chối API key.",
    "rate_limit": "Nhà cung cấp đang giới hạn lượt gọi.",
    "timeout": "Nhà cung cấp không trả lời kịp.",
    "network": "Không kết nối được tới nhà cung cấp.",
}


def _preset_ids(provider: str) -> set[str]:
    return {value for value, _label in MODEL_CHOICES.get(provider, []) if value != CUSTOM_MODEL}


def _choice_for(provider: str, model: str) -> str:
    if not model:
        return DEFAULT_MODELS.get(provider, CUSTOM_MODEL)
    return model if model in _preset_ids(provider) else CUSTOM_MODEL


class AiModelFieldsMixin(models.AbstractModel):
    _name = "refund.ai.model.mixin"
    _description = "Chọn model AI theo nhà cung cấp"

    provider = fields.Selection(PROVIDERS, string="Nhà cung cấp", required=True, default="anthropic")
    model = fields.Char(string="Model")
    model_anthropic = fields.Selection(MODEL_CHOICES["anthropic"], string="Model", default="claude-sonnet-5-6")
    model_openai = fields.Selection(MODEL_CHOICES["openai"], string="Model", default="gpt-4.1-mini")
    model_groq = fields.Selection(MODEL_CHOICES["groq"], string="Model", default=DEFAULT_GROQ_MODEL)
    use_custom_url = fields.Boolean(string="API bên thứ 3")
    base_url = fields.Char(string="Link provider")
    is_custom_model = fields.Boolean(compute="_compute_is_custom_model")

    @api.depends("provider", "use_custom_url", "model_anthropic", "model_openai", "model_groq")
    def _compute_is_custom_model(self) -> None:
        for row in self:
            picked = getattr(row, f"model_{row.provider}", "") if row.provider in MODEL_CHOICES else ""
            row.is_custom_model = bool(row.use_custom_url or picked == CUSTOM_MODEL)

    def _sync_dropdown_from_model(self) -> None:
        if self.provider in MODEL_CHOICES:
            setattr(self, f"model_{self.provider}", _choice_for(self.provider, (self.model or "").strip()))

    def _apply_dropdown(self, provider: str) -> None:
        if self.provider != provider or self.use_custom_url:
            return
        picked = getattr(self, f"model_{provider}")
        if picked == CUSTOM_MODEL:
            if (self.model or "").strip() in _preset_ids(provider):
                self.model = False
        elif picked:
            self.model = picked

    @api.onchange("model_anthropic")
    def _onchange_model_anthropic(self) -> None:
        self._apply_dropdown("anthropic")

    @api.onchange("model_openai")
    def _onchange_model_openai(self) -> None:
        self._apply_dropdown("openai")

    @api.onchange("model_groq")
    def _onchange_model_groq(self) -> None:
        self._apply_dropdown("groq")

    @api.onchange("use_custom_url")
    def _onchange_use_custom_url(self) -> None:
        if not self.use_custom_url:
            self.base_url = False
            self._sync_dropdown_from_model()
            picked = getattr(self, f"model_{self.provider}", "") if self.provider in MODEL_CHOICES else ""
            if picked and picked != CUSTOM_MODEL:
                self.model = picked


class AiFallback(models.TransientModel):
    _name = "refund.ai.fallback"
    _inherit = "refund.ai.model.mixin"
    _description = "Mô hình AI dự phòng"
    _order = "sequence, id"

    settings_id = fields.Many2one("refund.ai.settings", required=True, ondelete="cascade")
    sequence = fields.Integer(default=10)
    slot_key = fields.Char(readonly=True)
    provider = fields.Selection(PROVIDERS, string="Nhà cung cấp", required=True, default="openai")
    has_key = fields.Boolean(string="Đã lưu key", readonly=True)
    key_status = fields.Char(string="Key", compute="_compute_key_status")
    api_key = fields.Char(string="API key mới")

    @api.depends("has_key")
    def _compute_key_status(self) -> None:
        for row in self:
            row.key_status = "Đã lưu" if row.has_key else "Chưa có"

    @api.onchange("provider")
    def _onchange_provider(self) -> None:
        if not self.use_custom_url and self.provider in DEFAULT_MODELS:
            default_model = DEFAULT_MODELS[self.provider]
            self.model = default_model
            setattr(self, f"model_{self.provider}", default_model)


class AiSettings(models.TransientModel):
    _name = "refund.ai.settings"
    _inherit = "refund.ai.model.mixin"
    _description = "Cấu hình trợ lý AI"

    company_id = fields.Many2one(
        "res.company", string="Công ty", required=True, readonly=True,
        default=lambda self: self.env.company,
    )
    policy_suggestions = fields.Boolean(string="Gợi ý điều khoản cho nhân viên", default=False)
    enabled = fields.Boolean(string="Bật trợ lý AI", default=True)
    api_key = fields.Char(string="API key mới")
    has_key = fields.Boolean(string="Đã lưu API key", readonly=True)
    change_key = fields.Boolean(string="Đổi API key")
    fallback_ids = fields.One2many("refund.ai.fallback", "settings_id", string="Mô hình dự phòng")

    def _compute_display_name(self) -> None:
        self.display_name = "Trợ lý AI"

    def _check_admin(self) -> None:
        if not self.env.user.has_group("refund_agent.group_refund_admin"):
            raise AccessError("Chỉ Quản trị Hoàn tiền mới được cấu hình trợ lý.")

    def _param(self, key: str) -> str:
        name = f"refund.ai.{self.company_id.id or self.env.company.id}.{key}"
        return (self.env["ir.config_parameter"].sudo().get_param(name) or "").strip()

    def _set_param(self, key: str, value: str | bool) -> None:
        self.env["ir.config_parameter"].sudo().set_param(f"refund.ai.{self.company_id.id}.{key}", value)

    def _reopen(self) -> dict:
        return {
            "type": "ir.actions.act_window",
            "name": "Trợ lý AI",
            "res_model": "refund.ai.settings",
            "res_id": self.id,
            "view_mode": "form",
            "target": "new",
        }

    def action_change_key(self) -> dict:
        self._check_admin()
        self.ensure_one()
        self.change_key = True
        return self._reopen()

    def action_cancel_change_key(self) -> dict:
        self._check_admin()
        self.ensure_one()
        self.write({"change_key": False, "api_key": False})
        return self._reopen()

    @api.model
    def default_get(self, fields_list):
        self._check_admin()
        res = super().default_get(fields_list)
        company_id = self.env.company.id
        provider = self._param("provider")
        base_url = self._param("base_url")
        model = self._param("model")
        has_key = bool(self._param("api_key"))
        is_enabled = provider in dict(PROVIDERS)
        active_provider = provider if is_enabled else "anthropic"
        res.update({
            "enabled": is_enabled,
            "policy_suggestions": provider == "anthropic" and self._param("policy_suggestions") == "1",
            "provider": active_provider,
            "model": model or (DEFAULT_MODELS.get(active_provider, "") if is_enabled else False),
            f"model_{active_provider}": _choice_for(active_provider, model),
            "use_custom_url": bool(base_url),
            "base_url": base_url or False,
            "has_key": has_key,
            "change_key": not has_key,
        })
        if "fallback_ids" in fields_list:
            stored = read_fallbacks(self.env, company_id)
            commands = []
            for idx, item in enumerate(stored):
                fb_provider = item["provider"] if item["provider"] in dict(PROVIDERS) else "openai"
                fb_model = item["model"] or ""
                commands.append(fields.Command.create({
                    "sequence": (idx + 1) * 10,
                    "slot_key": item["id"] or uuid.uuid4().hex,
                    "provider": fb_provider,
                    "model": fb_model or False,
                    f"model_{fb_provider}": _choice_for(fb_provider, fb_model),
                    "use_custom_url": bool(item["base_url"]),
                    "base_url": item["base_url"] or False,
                    "has_key": bool(item["api_key"]),
                }))
            res["fallback_ids"] = commands
        return res

    @api.onchange("provider")
    def _onchange_provider(self) -> None:
        same = self.provider == self._param("provider")
        base_url = self._param("base_url") if same else ""
        model = self._param("model") if same else DEFAULT_MODELS.get(self.provider, "")
        self.model = model or False
        self.use_custom_url = bool(base_url)
        self.base_url = base_url or False
        self._sync_dropdown_from_model()

    @api.onchange("use_custom_url")
    def _onchange_use_custom_url(self) -> None:
        if not self.use_custom_url:
            self.base_url = False
            self._sync_dropdown_from_model()
        elif self.provider == self._param("provider"):
            self.base_url = self._param("base_url") or False

    def _validate_target(self, label: str, provider: str, raw_model: str,
                         use_custom: bool, raw_url: str, raw_key: str,
                         old_provider: str, old_url: str, old_key: str) -> dict[str, str]:
        if provider not in dict(PROVIDERS):
            raise UserError(f"Chọn nhà cung cấp hợp lệ cho {label}.")
        model = (raw_model or "").strip()
        if use_custom:
            try:
                base_url = normalize_base_url(raw_url or "")
            except AgentError as exc:
                raise UserError(f"[{label}] {exc}") from exc
            if not base_url:
                raise UserError(f"Nhập link provider (Base URL) khi bật API bên thứ 3 ({label}).")
        else:
            base_url = ""
        key = (raw_key or "").strip()
        # Không gửi key cũ sang nhà cung cấp hoặc link provider khác.
        changed_target = provider != old_provider or base_url != old_url
        if not key and (changed_target or not old_key):
            raise UserError(f"Nhập API key cho {label}.")
        if any(char.isspace() for char in key):
            raise UserError(f"API key ({label}) không được chứa khoảng trắng.")
        if provider == "openai" and not model:
            raise UserError(f"Nhập tên model của OpenAI ({label}).")
        return {
            "provider": provider,
            "model": model,
            "base_url": base_url,
            "api_key": key or old_key,
        }

    def _save(self) -> None:
        self._check_admin()
        self.ensure_one()
        if self.company_id not in self.env.companies:
            raise AccessError("Không được cấu hình cho công ty này.")
        if not self.enabled:
            for name in (*LEGACY_KEYS, "fallbacks", "policy_suggestions"):
                self._set_param(name, False)
            self.fallback_ids.write({"api_key": False, "has_key": False})
            self.write({"api_key": False, "has_key": False, "change_key": True})
            return

        main = self._validate_target(
            "Chính", self.provider, self.model or "", self.use_custom_url, self.base_url or "",
            self.api_key or "", self._param("provider"), self._param("base_url"), self._param("api_key"),
        )
        old_by_id = {item["id"]: item for item in read_fallbacks(self.env, self.company_id.id) if item["id"]}
        new_fallbacks: list[dict[str, str]] = []
        for idx, row in enumerate(self.fallback_ids.sorted(lambda r: (r.sequence, r.id)), 1):
            old = old_by_id.get(row.slot_key or "", {})
            saved = self._validate_target(
                f"Dự phòng #{idx}", row.provider, row.model or "", row.use_custom_url,
                row.base_url or "", row.api_key or "",
                old.get("provider", ""), old.get("base_url", ""), old.get("api_key", ""),
            )
            slot_key = row.slot_key or uuid.uuid4().hex
            saved["id"] = slot_key
            new_fallbacks.append(saved)
            row.write({"slot_key": slot_key, "api_key": False, "has_key": True})

        suggest = main["provider"] == "anthropic" and self.policy_suggestions
        self._set_param("policy_suggestions", "1" if suggest else False)
        self._set_param("provider", main["provider"])
        self._set_param("model", main["model"] or False)
        self._set_param("base_url", main["base_url"] or False)
        self._set_param("api_key", main["api_key"])
        self._set_param("fallbacks", json.dumps(new_fallbacks, ensure_ascii=False) if new_fallbacks else False)
        # Xóa khóa fallback đơn kiểu cũ sau khi chuyển sang danh sách.
        for name in ("fallback_provider", "fallback_api_key", "fallback_model", "fallback_base_url"):
            self._set_param(name, False)
        # Không giữ key trong bảng tạm.
        self.write({"api_key": False, "has_key": True, "change_key": False})

    def _check_cfg(self, label: str, cfg: dict[str, str]) -> tuple[bool, str]:
        try:
            open_conversation(
                cfg["provider"], _post, cfg["api_key"], cfg["model"],
                "Đây là lượt kiểm tra kết nối.", self.env["refund.agent.tools"]._specs(), "Trả lời: OK",
                base_url=cfg["base_url"],
            ).step([], 15)
        except AgentError as exc:
            problem = CHECK_PROBLEMS.get(
                exc.code, f"Nhà cung cấp báo lỗi ({exc.code}). Kiểm tra tên model hoặc link provider.",
            )
            return False, f"{label}: lỗi ({problem})"
        default = DEFAULT_GROQ_MODEL if cfg["provider"] == "groq" else DEFAULT_ANTHROPIC_MODEL
        return True, f"{label}: OK ({cfg['model'] or default})"

    def _notify(self, message: str, kind: str = "success") -> dict:
        return {
            "type": "ir.actions.client", "tag": "display_notification",
            "params": {"message": message, "type": kind, "sticky": kind != "success",
                       "next": {"type": "ir.actions.act_window_close"}},
        }

    def action_save(self):
        self._save()
        return self._notify("Đã tắt trợ lý." if not self.enabled else "Đã lưu cấu hình trợ lý.")

    def action_check(self):
        self._save()
        if not self.enabled:
            raise UserError("Bật trợ lý trước khi kiểm tra kết nối.")
        main_cfg = {
            "provider": self._param("provider"),
            "api_key": self._param("api_key"),
            "model": self._param("model"),
            "base_url": self._param("base_url"),
        }
        ok_main, msg_main = self._check_cfg("Chính", main_cfg)
        messages = [msg_main]
        all_ok = ok_main
        for idx, fb in enumerate(read_fallbacks(self.env, self.company_id.id), 1):
            ok_fb, msg_fb = self._check_cfg(f"Dự phòng #{idx}", fb)
            messages.append(msg_fb)
            all_ok = all_ok and ok_fb
        summary = " · ".join(messages)
        return self._notify(summary if all_ok else f"Đã lưu. {summary}", "success" if all_ok else "warning")
