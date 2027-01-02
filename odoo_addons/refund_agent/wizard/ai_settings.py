"""Cấu hình trợ lý AI cho từng công ty (lưu vào ir.config_parameter)."""

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from ..models.agent import _post
from ..services.agent import AgentError
from ..services.llm import DEFAULT_ANTHROPIC_MODEL, DEFAULT_GROQ_MODEL, normalize_base_url, open_conversation

PROVIDERS = [("off", "Tắt trợ lý"), ("anthropic", "Anthropic (Claude)"), ("openai", "OpenAI"), ("groq", "Groq")]
CHECK_PROBLEMS = {
    "auth": "Nhà cung cấp từ chối API key.",
    "rate_limit": "Nhà cung cấp đang giới hạn lượt gọi.",
    "timeout": "Nhà cung cấp không trả lời kịp.",
    "network": "Không kết nối được tới nhà cung cấp.",
}


class AiSettings(models.TransientModel):
    _name = "refund.ai.settings"
    _description = "Cấu hình trợ lý AI"

    company_id = fields.Many2one(
        "res.company", string="Công ty", required=True, readonly=True,
        default=lambda self: self.env.company,
    )
    provider = fields.Selection(PROVIDERS, string="Nhà cung cấp", required=True, default="off")
    api_key = fields.Char(string="API key mới")
    model = fields.Char(string="Model")
    base_url = fields.Char(string="Base URL (tùy chọn)")
    has_key = fields.Boolean(string="Đã lưu API key", readonly=True)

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

    @api.model
    def default_get(self, fields_list):
        self._check_admin()
        res = super().default_get(fields_list)
        provider = self._param("provider")
        res["provider"] = provider if provider in dict(PROVIDERS) else "off"
        res["model"] = self._param("model") or False
        res["base_url"] = self._param("base_url") or False
        res["has_key"] = bool(self._param("api_key"))
        return res

    @api.onchange("provider")
    def _onchange_provider(self):
        # Tên model và base URL của nhà cung cấp này không dùng được cho nhà cung cấp kia.
        same = self.provider == self._param("provider")
        self.model = self._param("model") if same else False
        self.base_url = self._param("base_url") if same else False

    def _save(self) -> None:
        self._check_admin()
        self.ensure_one()
        if self.company_id not in self.env.companies:
            raise AccessError("Không được cấu hình cho công ty này.")
        key = (self.api_key or "").strip()
        model = (self.model or "").strip()
        try:
            base_url = normalize_base_url(self.base_url or "")
        except AgentError as exc:
            raise UserError(str(exc)) from exc
        if self.provider == "off":
            for name in ("provider", "api_key", "model", "base_url"):
                self._set_param(name, False)
        else:
            # Không gửi key cũ sang nhà cung cấp hoặc base URL khác.
            changed_target = self.provider != self._param("provider") or base_url != self._param("base_url")
            if not key and (changed_target or not self._param("api_key")):
                raise UserError("Nhập API key của nhà cung cấp / Base URL đã chọn.")
            if any(char.isspace() for char in key):
                raise UserError("API key không được chứa khoảng trắng.")
            if self.provider == "openai" and not model:
                raise UserError("Nhập tên model của OpenAI.")
            self._set_param("provider", self.provider)
            self._set_param("model", model or False)
            self._set_param("base_url", base_url or False)
            if key:
                self._set_param("api_key", key)
        # Không giữ key trong bảng tạm.
        self.write({"api_key": False, "has_key": bool(self._param("api_key"))})

    def _notify(self, message: str, kind: str = "success") -> dict:
        # Lỗi kết nối ở lại trên màn hình vì hộp thoại đã đóng.
        return {
            "type": "ir.actions.client", "tag": "display_notification",
            "params": {"message": message, "type": kind, "sticky": kind != "success",
                       "next": {"type": "ir.actions.act_window_close"}},
        }

    def action_save(self):
        self._save()
        return self._notify("Đã tắt trợ lý." if self.provider == "off" else "Đã lưu cấu hình trợ lý.")

    def action_check(self):
        self._save()
        if self.provider == "off":
            raise UserError("Chọn nhà cung cấp trước khi kiểm tra.")
        try:
            open_conversation(
                self.provider, _post, self._param("api_key"), self._param("model"),
                "Đây là lượt kiểm tra kết nối.", self.env["refund.agent.tools"]._specs(), "Trả lời: OK",
                base_url=self._param("base_url"),
            ).step([], 15)
        except AgentError as exc:
            problem = CHECK_PROBLEMS.get(exc.code, f"Nhà cung cấp báo lỗi ({exc.code}). Kiểm tra lại tên model.")
            # Trả thông báo thay vì ném lỗi để cấu hình vừa nhập vẫn được lưu.
            return self._notify(f"Đã lưu, nhưng chưa kết nối được. {problem}", "warning")
        default = DEFAULT_GROQ_MODEL if self.provider == "groq" else DEFAULT_ANTHROPIC_MODEL
        return self._notify(f"Kết nối được với model {self.model or default}.")
