"""Kiểm thử ma trận phân quyền tập trung cho bộ vai trò hiện hành (ITCP-246)."""

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, new_test_user, tagged

from ..models.agent_tools import ROLES as AGENT_ROLES
from ..services.settlement import SettlementState

INTERNAL_ROLES = ("intake", "inspection", "manager", "payout", "admin", "report")


@tagged("post_install", "-at_install")
class TestPermissionsMatrix(TransactionCase):
    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.company = cls.env.company
        cls.other_company = cls.env["res.company"].create({"name": "Công ty khác Matrix"})
        cls.users = {
            role: new_test_user(
                cls.env,
                f"pm_{role}",
                f"base.group_user,refund_agent.group_refund_{role}",
            )
            for role in INTERNAL_ROLES
        }
        cls.users["intake"].write(
            {"group_ids": [Command.link(cls.env.ref("sales_team.group_sale_salesman_all_leads").id)]}
        )
        cls.outsider = new_test_user(cls.env, "pm_outsider", "base.group_user")
        cls.other_co_user = new_test_user(
            cls.env,
            "pm_other_co",
            company_id=cls.other_company.id,
            company_ids=[Command.set(cls.other_company.ids)],
            groups="base.group_user,refund_agent.group_refund_intake",
        )
        cls.system_user = new_test_user(
            cls.env,
            "pm_system",
            "base.group_user,base.group_system",
        )

        cls.currency = cls.env.ref("base.VND")
        cls.currency.active = True
        cls.product = cls.env["product.product"].create(
            {"name": "Bàn phím Matrix", "is_storable": False, "weight": 0.5}
        )
        cls.partner = cls.env["res.partner"].create({"name": "Khách Matrix"})
        cls.order = cls.env["sale.order"].create(
            {
                "partner_id": cls.partner.id,
                "pricelist_id": cls.env["product.pricelist"].create(
                    {"name": "VND Matrix", "currency_id": cls.currency.id}
                ).id,
                "date_order": "2026-12-20 08:00:00",
                "order_line": [
                    Command.create(
                        {
                            "product_id": cls.product.id,
                            "product_uom_qty": 2,
                            "price_unit": 500000,
                        }
                    )
                ],
            }
        )
        cls.order.action_confirm()
        cls.order.picking_ids.move_ids.write({"quantity": 2, "picked": True})
        cls.order.picking_ids.with_context(skip_sms=True, skip_backorder=True).button_validate()

        cls.policy = cls.env["refund.policy"].with_user(cls.users["admin"]).create(
            {
                "name": "Chính sách Matrix",
                "code": "PM-POL",
                "version": "1",
                "effective_from": "2026-01-01 00:00:00",
                "clauses": [
                    Command.create(
                        {
                            "code": "CS-9.9",
                            "summary": "Nội dung điều khoản kiểm thử.",
                        }
                    )
                ],
                "inspection_rule_ids": [
                    Command.create(
                        {
                            "name": "Hộp móp",
                            "kind": "fixed",
                            "amount": 20000,
                            "defect": True,
                            "change": True,
                        }
                    )
                ],
            }
        )

    def _new_case(self, verified: bool = False):
        vals = {
            "line_vals": {
                "sale_line_id": self.order.order_line.id,
                "requested_qty": 1,
                "reason_code": "damaged",
            },
        }
        if verified:
            vals.update(
                {
                    "verification_method": "invoice",
                    "verified_by_id": self.users["intake"].id,
                    "verified_at": fields.Datetime.now(),
                    "verification_ref": self.order.name,
                }
            )
        return self.env["refund.case"].with_user(self.users["intake"]).create(vals)

    def _transition_to(self, case, target_state: str) -> None:
        steps = (
            ("draft", "intake", "verified"),
            ("verified", "intake", "waiting_return"),
            ("waiting_return", "inspection", "received"),
            ("received", "inspection", "inspected"),
            ("inspected", "intake", "waiting_confirm"),
            ("waiting_confirm", "intake", "waiting_approval"),
            ("waiting_approval", "manager", "approved"),
            ("approved", "payout", "paid"),
            ("paid", "intake", "closed"),
        )
        started = False
        for from_state, role, new_state in steps:
            if not started:
                if case.state != from_state:
                    continue
                started = True
            if new_state == "inspected":
                case.line_id.with_user(self.users["inspection"]).write(
                    {
                        "received_qty": 1,
                        "eligible_qty": 1,
                        "inspection_state": "inspected",
                        "condition_code": "loi_nsx",
                    }
                )
            settlement = (
                SettlementState(payout="succeeded")
                if new_state == "paid" or (new_state == "closed" and case._was_paid())
                else None
            )
            case.with_user(self.users[role])._transition_state(
                case.state, new_state, settlement=settlement
            )
            if new_state == target_state:
                return

    def _assert_turn_matrix(self, case, expected_turn_role: str) -> None:
        self.assertEqual(case.turn_role, expected_turn_role)
        for role in INTERNAL_ROLES:
            with self.subTest(state=case.state, role=role):
                as_user = case.with_user(self.users[role])
                as_user.check_access("read")
                self.assertEqual(
                    as_user.turn_mine,
                    role == expected_turn_role,
                    f"state={case.state}, role={role}, turn_role={expected_turn_role}",
                )

    def test_agent_roles_exclude_deprecated_approval(self) -> None:
        self.assertEqual(AGENT_ROLES, INTERNAL_ROLES)
        self.assertNotIn("approval", AGENT_ROLES)

    def test_direct_link_three_states_for_internal_roles(self) -> None:
        case = self._new_case(verified=True)
        # draft: đang tới lượt CSKH; các vai khác xem chỉ đọc (chưa tới lượt).
        self._assert_turn_matrix(case, "intake")

        # waiting_return: đang tới lượt Kho; CSKH đã làm xong bước đầu -> chỉ đọc.
        self._transition_to(case, "waiting_return")
        self._assert_turn_matrix(case, "inspection")

        # waiting_approval: đang tới lượt Quản lý; CSKH/Kho chỉ đọc; Kế toán chưa tới lượt.
        self._transition_to(case, "waiting_approval")
        self._assert_turn_matrix(case, "manager")

        # approved: đang tới lượt Kế toán chi; CSKH/Kho/Quản lý đã xong -> chỉ đọc.
        self._transition_to(case, "approved")
        self._assert_turn_matrix(case, "payout")

        # closed: đã kết thúc -> mọi vai nội bộ chỉ đọc.
        self._transition_to(case, "closed")
        self._assert_turn_matrix(case, "none")

    def test_outsider_and_other_company_blocked(self) -> None:
        case = self._new_case(verified=True)
        with self.assertRaises(AccessError):
            case.with_user(self.outsider).check_access("read")
        with self.assertRaises(AccessError):
            case.with_user(self.outsider).action_flow()
        with self.assertRaises(AccessError):
            self.env["refund.case"].with_user(self.outsider).action_open_role_home()

        other_search = self.env["refund.case"].with_user(self.other_co_user).search(
            [("id", "=", case.id)]
        )
        self.assertFalse(other_search)
        with self.assertRaises(AccessError):
            case.with_user(self.other_co_user).check_access("read")
        with self.assertRaises(AccessError):
            case.with_user(self.other_co_user).action_flow()
        with self.assertRaises(AccessError):
            self.policy.with_user(self.other_co_user).check_access("read")

    def test_wrong_role_rpc_actions_rejected(self) -> None:
        case = self._new_case(verified=True)
        case.with_user(self.users["intake"])._transition_state("draft", "verified")

        # Bước reserve (chọn cách trả hàng) chỉ dành cho intake.
        for role in ("inspection", "manager", "payout", "admin", "report"):
            with self.subTest(action="reserve", role=role):
                with self.assertRaises(AccessError):
                    self.env["refund.flow"].with_user(self.users[role]).create(
                        {
                            "case_id": case.id,
                            "step": "reserve",
                            "revision": case.version,
                            "method": "counter",
                        }
                    ).action_apply()

        # action_cancel_request chỉ cho intake (admin có write trên case nhưng thiếu group_refund_intake).
        for role in ("inspection", "manager", "payout", "report"):
            with self.subTest(action="cancel_request", role=role):
                with self.assertRaises(AccessError):
                    case.with_user(self.users[role]).action_cancel_request()
        with self.assertRaises(UserError):
            case.with_user(self.users["admin"]).action_cancel_request()

        # action_calculate_refund bị chặn với các vai không có quyền write trên refund.case.
        for role in ("inspection", "manager", "payout", "report"):
            with self.subTest(action="calculate_refund", role=role):
                with self.assertRaises(AccessError):
                    case.with_user(self.users[role]).action_calculate_refund()

        # Chuyển sang waiting_return để thử receive và reset_return_method.
        self.env["refund.flow"].with_user(self.users["intake"]).create(
            {
                "case_id": case.id,
                "step": "reserve",
                "revision": case.version,
                "method": "counter",
            }
        ).action_apply()

        for role in ("intake", "manager", "payout", "admin", "report"):
            with self.subTest(action="receive", role=role):
                with self.assertRaises(AccessError):
                    self.env["refund.flow"].with_user(self.users[role]).create(
                        {
                            "case_id": case.id,
                            "step": "receive",
                            "revision": case.version,
                            "quantity": 1,
                        }
                    ).action_apply()

        for role in ("inspection", "manager", "payout", "admin", "report"):
            with self.subTest(action="reset_return_method", role=role):
                with self.assertRaises(AccessError):
                    case.with_user(self.users[role]).action_reset_return_method(
                        case.version, "Thử sai vai"
                    )

        # Chuyển tới waiting_approval: chỉ manager được duyệt sang approved.
        case.with_user(self.users["inspection"])._transition_state("waiting_return", "received")
        case.line_id.with_user(self.users["inspection"]).write(
            {
                "received_qty": 1,
                "eligible_qty": 1,
                "inspection_state": "inspected",
                "condition_code": "loi_nsx",
            }
        )
        case.with_user(self.users["inspection"])._transition_state("received", "inspected")
        case.with_user(self.users["intake"])._transition_state("inspected", "waiting_confirm")
        case.with_user(self.users["intake"])._transition_state("waiting_confirm", "waiting_approval")

        for role in ("intake", "inspection", "payout", "admin", "report"):
            with self.subTest(action="approve", role=role):
                with self.assertRaises(AccessError):
                    case.with_user(self.users[role])._transition_state("waiting_approval", "approved")

        # Chuyển tới approved: chỉ payout được xác nhận đã chi.
        case.with_user(self.users["manager"])._transition_state("waiting_approval", "approved")
        for role in ("intake", "inspection", "manager", "admin", "report"):
            with self.subTest(action="paid", role=role):
                with self.assertRaises(AccessError):
                    case.with_user(self.users[role])._transition_state(
                        "approved", "paid", settlement=SettlementState(payout="succeeded")
                    )

    def test_policy_acl_only_admin_can_modify(self) -> None:
        clause = self.policy.clauses.filtered(lambda c: c.code == "CS-9.9")[:1]
        rule = self.policy.inspection_rule_ids[0]

        for role in ("intake", "inspection", "manager", "payout", "report"):
            user = self.users[role]
            for rec in (self.policy, clause, rule):
                with self.subTest(model=rec._name, role=role):
                    rec.with_user(user).check_access("read")
                    with self.assertRaises(AccessError):
                        rec.with_user(user).check_access("write")
                    with self.assertRaises(AccessError):
                        rec.with_user(user).check_access("create")
                    with self.assertRaises(AccessError):
                        rec.with_user(user).check_access("unlink")

        # Admin có đủ quyền cấu hình trên bản nháp chính sách.
        admin = self.users["admin"]
        self.policy.with_user(admin).write({"name": "Chính sách Matrix đã sửa"})
        clause.with_user(admin).write({"summary": "Điều khoản đã sửa."})
        rule.with_user(admin).write({"name": "Hộp móp góc"})
        self.assertEqual(self.policy.name, "Chính sách Matrix đã sửa")

    def test_email_challenge_acl_locked_to_system(self) -> None:
        challenge_model = self.env["refund.email.challenge"]
        for user in (*self.users.values(), self.outsider, self.other_co_user):
            with self.subTest(user=user.login):
                for op in ("read", "create", "write", "unlink"):
                    with self.assertRaises(AccessError):
                        challenge_model.with_user(user).check_access(op)

        sys_model = challenge_model.with_user(self.system_user)
        row = sys_model.create(
            {
                "recipient_key": "matrix-test-key",
                "digest": "matrix-digest",
                "sent_at": fields.Datetime.now(),
            }
        )
        self.assertEqual(row.read(["recipient_key"])[0]["recipient_key"], "matrix-test-key")
        row.write({"attempts": 1})
        row.unlink()

    def test_resolve_reject_allows_pure_manager_only(self) -> None:
        case = self._new_case(verified=True)
        self._transition_to(case, "inspected")
        assessment = self.env["refund.assessment"].sudo().create(
            {
                "company_id": case.company_id.id,
                "case_id": case.id,
                "case_name": case.name,
                "case_version": case.version,
                "evaluated_at": fields.Datetime.now(),
                "route": "review",
                "amount_status": "unknown",
                "explanation": "Chênh lệch kiểm hàng để thử quyền resolve.",
                "evidence": {
                    "collected": 500000,
                    "calculation": {"blocked_reason": "inspection_mismatch"},
                    "settlement": {"total": 0, "methods": [], "approver": None},
                },
            }
        )
        case.sudo().write({"current_assessment_id": assessment.id})
        self.assertEqual(case._next_step(), "resolve")

        # intake không được từ chối thay Quản lý.
        with self.assertRaises(AccessError):
            self.env["refund.flow"].with_user(self.users["intake"]).create(
                {
                    "case_id": case.id,
                    "step": "resolve",
                    "resolution": "reject",
                    "assessment": assessment.id,
                    "revision": case.version,
                    "decision_note": "Thử sai vai",
                }
            ).action_apply()

        # Quản lý thuần không được gọi accept hoặc recheck (việc của CSKH).
        for intake_res in ("accept", "recheck"):
            with self.subTest(role="manager", resolution=intake_res):
                with self.assertRaises(AccessError):
                    self.env["refund.flow"].with_user(self.users["manager"]).create(
                        {
                            "case_id": case.id,
                            "step": "resolve",
                            "resolution": intake_res,
                            "assessment": assessment.id,
                            "revision": case.version,
                        }
                    ).action_apply()

        # Các vai còn lại (kể cả Admin) không được từ chối ở bước resolve.
        for role in ("inspection", "payout", "admin", "report"):
            with self.subTest(role=role, resolution="reject"):
                with self.assertRaises(AccessError):
                    self.env["refund.flow"].with_user(self.users[role]).create(
                        {
                            "case_id": case.id,
                            "step": "resolve",
                            "resolution": "reject",
                            "assessment": assessment.id,
                            "revision": case.version,
                            "decision_note": "Thử sai vai",
                        }
                    ).action_apply()

        # Quản lý thuần (không kiêm CSKH, không có quyền read đơn bán) từ chối được.
        self.env["refund.flow"].with_user(self.users["manager"]).create(
            {
                "case_id": case.id,
                "step": "resolve",
                "resolution": "reject",
                "assessment": assessment.id,
                "revision": case.version,
                "decision_note": "Hàng không khớp mô tả lỗi.",
            }
        ).action_apply()
        self.assertEqual(case.current_assessment_id.route, "reject")
        self.assertFalse(case.approved_assessment_id)
        self.assertFalse(case.refund_approver_id)

    def test_admin_cannot_write_extra_refund(self) -> None:
        case = self._new_case(verified=True)
        self._transition_to(case, "inspected")
        with self.assertRaises(AccessError):
            case.with_user(self.users["admin"]).write(
                {"extra_refund": 50000, "extra_refund_reason": "Thử ghi bồi thường"}
            )

