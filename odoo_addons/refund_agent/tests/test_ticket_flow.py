"""Kiểm thử chuyển trạng thái Ticket trên Odoo (T04)."""

from datetime import timedelta
from unittest.mock import patch
from typing import Any

from psycopg2.errors import LockNotAvailable

from odoo import SUPERUSER_ID, api, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import BaseCase, TransactionCase, get_db_name, new_test_user, tagged
from odoo.modules.registry import Registry
from odoo.tools import mute_logger

from ..models.refund_case import ROLE_GROUPS
from ..services.settlement import SettlementState
from ..wizard.return_flow import _CORRECTION


def _create_order_line(env: Any) -> Any:
    """Đơn nháp là đủ để lập Ticket, không sinh phiếu kho hay hóa đơn."""
    product = env["product.product"].create({"name": "Chuột T04", "type": "consu"})
    return env["sale.order"].create({
        "partner_id": env["res.partner"].create({"name": "Khách T04"}).id,
        "order_line": [fields.Command.create({"product_id": product.id, "product_uom_qty": 2})],
    }).order_line


@tagged("post_install", "-at_install")
class TestTicketFlow(TransactionCase):
    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.sale_line = _create_order_line(cls.env)
        # Mỗi vai trò một tài khoản, không ai kiêm nhiệm.
        cls.users = {
            role: new_test_user(cls.env, login=f"t04_{role}", groups=f"base.group_user,{group}")
            for role, group in ROLE_GROUPS.items()
        }
        cls.admin = new_test_user(
            cls.env, login="t04_admin", groups="base.group_user,refund_agent.group_refund_admin"
        )
        cls.reporter = new_test_user(
            cls.env, login="t04_report", groups="base.group_user,refund_agent.group_refund_report"
        )

    def setUp(self) -> None:
        super().setUp()
        self.case = self._create()

    def _create(self, **values: Any) -> Any:
        return self.env["refund.case"].with_user(self.users["intake"]).create({
            "verification_method": "invoice",
            "verified_by_id": self.users["intake"].id,
            "verified_at": fields.Datetime.now(),
            "line_vals": {
                "sale_line_id": self.sale_line.id, "requested_qty": 1, "reason_code": "damaged",
            },
            **values,
        })

    def test_late_handover(self):
        self.env["refund.policy"].create({
            "name": "Trễ hạn", "code": "LATE", "effective_from": fields.Datetime.now() - timedelta(days=2),
            "return_handover_days": 2,
            "clauses": [fields.Command.create({"code": "CS-2.1", "summary": "Thử"})],
        }).action_approve()
        self._go_to("waiting_return")
        case = self.case.with_user(self.users["manager"])
        self.assertFalse(case.is_overdue)
        due = case.step_deadline
        self.assertTrue(due)
        self.assertEqual(due.strftime("%H:%M:%S"), "16:59:59")
        with patch.object(fields.Datetime, "now", return_value=due):
            case.invalidate_recordset()
            self.assertFalse(case.is_overdue)
        with patch.object(fields.Datetime, "now", return_value=due + timedelta(hours=1)):
            case.invalidate_recordset()
            self.assertIn(case, case.search([("is_overdue", "=", True)]))
            self.assertIn(case, case.search(case.action_open_role_home("manager")["domain"]))
            self.assertEqual(case.state, "waiting_return")
            with self.assertRaises(UserError):
                case.sudo()._validate_receipt()
            with self.assertRaises(AccessError):
                self._move("intake", "cancelled", "Quá hạn")
            with self.assertRaises(AccessError):
                self.case.action_late_return()
            wizard = case.env["refund.late.return"].create({"case_id": case.id, "reason": " "})
            for action in ("extend", "cancel"):
                wizard.decision = action
                with self.assertRaises(UserError):
                    wizard.action_apply()
            wizard.write({"decision": "extend", "reason": "Khách hẹn lại", "days": 2})
            wizard.action_apply()
            self.assertFalse(case.is_overdue)
            self.assertEqual(case.step_deadline, due + timedelta(days=3))
        with patch.object(fields.Datetime, "now", return_value=due + timedelta(days=4)):
            wizard.write({"decision": "cancel", "reason": "Khách không gửi"})
            wizard.action_apply()
            self.assertEqual(case.state, "cancelled")
            self.assertFalse(case.step_deadline)

    def test_frequency_counts_paid_cases_once(self):
        partner = self.sale_line.order_id.partner_id.id
        self.case = self._create(partner_id=partner)
        for _ in range(2):
            other = self._create(partner_id=partner)
            for _ in range(2):
                other._log_event("state_changed", {"state": {"old": "approved", "new": "paid"}})
        self.assertEqual(self.case._refund_number(30), 3)
        with patch.object(fields.Datetime, "now", return_value=fields.Datetime.now() + timedelta(days=31)):
            self.assertEqual(self.case._refund_number(30), 1)

    def _move(
        self, role: str, new_state: str, reason: str = "", settlement: SettlementState | None = None
    ) -> None:
        """Chuyển bước. Ghi đã chi, hoặc đóng Ticket đã chi thì kèm giao dịch thành công."""
        case = self.case.with_user(self.users[role])
        if new_state == "paid" or (new_state == "closed" and self.case._was_paid()):
            settlement = settlement or SettlementState(payout="succeeded")
        case._transition_state(case.state, new_state, reason=reason, settlement=settlement)

    def _inspect(self, **values: Any) -> None:
        line = self.case.line_id.with_user(self.users["inspection"])
        if self.case.state not in ("waiting_return", "received"):
            # Kết quả đã ghi nhận thì chỉ sửa được qua nút Chỉnh sửa.
            line = line.with_context(correction=_CORRECTION)
        line.write({
            "received_qty": 1,
            "eligible_qty": 1,
            "inspection_state": "inspected",
            "condition_code": "Hỏng nút trái",
            **values,
        })

    def _go_to(self, state: str) -> None:
        """Đi đường chính tới trạng thái cần thử, mỗi bước đúng người làm."""
        for role, new_state in (
            ("intake", "verified"),
            ("intake", "waiting_return"),
            ("inspection", "received"),
            ("inspection", "inspected"),
            ("intake", "waiting_confirm"),
            ("intake", "waiting_approval"),
            ("manager", "approved"),
            ("payout", "paid"),
            ("intake", "closed"),
        ):
            if new_state == "inspected":
                self._inspect()
            self._move(role, new_state)
            if new_state == state:
                return

    def test_main_path_logs_every_step(self) -> None:
        """Đi đúng thứ tự từ nháp tới đóng, lịch sử ghi đúng người và bước."""
        self._go_to("closed")
        self.assertEqual(self.case.state, "closed")
        moves = self.case.event_ids.filtered(lambda e: e.event_type == "state_changed")
        self.assertEqual(len(moves), 9)
        approved = moves.filtered(lambda e: '"new": "approved"' in e.changes)
        self.assertEqual(approved.actor_id, self.users["manager"])
        self.assertEqual(approved.version, self.case.version)

    def test_version_goes_up_only_when_data_basis_changes(self) -> None:
        """Xác minh thì tăng phiên bản, hủy thì không."""
        self._move("intake", "verified")
        self.assertEqual(self.case.version, 2)
        self.assertEqual(self.case.event_ids[0].version, 2)
        self._move("intake", "cancelled", "Khách đổi ý")
        self.assertEqual(self.case.version, 2)
        self.assertEqual(self.case.event_ids[0].reason, "Khách đổi ý")

    def test_skipping_steps_is_blocked(self) -> None:
        """Nhảy cóc bị chặn, trạng thái và lịch sử giữ nguyên."""
        events = len(self.case.event_ids)
        for state in ("inspected", "approved", "paid", "closed"):
            with self.subTest(state=state), self.assertRaisesRegex(UserError, "chuyển thẳng"):
                self._move("intake", state)
        self.assertEqual(self.case.state, "draft")
        self.assertEqual(len(self.case.event_ids), events)

    def test_finished_ticket_does_not_move(self) -> None:
        """Ticket đã đóng chỉ được mở lại, Ticket đã hủy thì đứng yên."""
        self._go_to("closed")
        for state in ("draft", "approved", "paid", "cancelled"):
            with self.subTest(state=state), self.assertRaisesRegex(UserError, "chuyển thẳng"):
                self._move("intake", state, "lý do")
        self.case = self._create()
        self._move("intake", "cancelled", "Tạo nhầm")
        with self.assertRaisesRegex(UserError, "chuyển thẳng"):
            self._move("intake", "verified")

    def test_wrong_role_is_blocked(self) -> None:
        """Tiếp nhận, Xác nhận chi không duyệt được; Quản lý không tự chi."""
        with self.assertRaises(AccessError):
            self._move("manager", "verified")
        self._go_to("waiting_approval")
        for role in ("intake", "payout"):
            with self.subTest(role=role), self.assertRaises(AccessError):
                self._move(role, "approved")
        self._move("manager", "approved")
        with self.assertRaises(AccessError):
            self._move("manager", "paid")
        with self.assertRaises(AccessError):
            self.case.with_user(self.reporter)._transition_state("approved", "paid")

    def test_manager_can_approve_but_admin_cannot(self) -> None:
        """#21: Quản lý có sẵn quyền duyệt, Quản trị cấu hình thì không làm được bước nào."""
        self._go_to("waiting_approval")
        as_admin = self.case.with_user(self.admin)
        with self.assertRaises(AccessError):
            as_admin._transition_state("waiting_approval", "approved")
        self._move("manager", "approved")
        self.assertEqual(self.case.state, "approved")
        for state in ("paid", "cancelled"):
            with self.subTest(state=state), self.assertRaises(AccessError):
                as_admin._transition_state("approved", state, reason="Khách đổi ý")

    def test_cancel_request_blocks_approval_and_payout(self) -> None:
        """K05, K11: đang xin hủy thì dừng cả hai, rút hủy thì duyệt bản mới và chờ gỡ giữ."""
        if "cancel_hold" not in self.case._fields:
            self.skipTest("Chưa có trường giữ chi của Q07.")
        self._go_to("waiting_approval")
        case = self.case.sudo()
        case.write({"cancel_hold": "requested", "cancel_version": case.version})
        with self.assertRaisesRegex(UserError, "đang xin hủy"):
            self._move("manager", "approved")
        case.cancel_hold = "withdrawn_hold"
        with self.assertRaisesRegex(UserError, "lập lại phương án"):
            self._move("manager", "approved")
        self._move("intake", "waiting_confirm")
        self._move("intake", "waiting_approval")
        self._move("manager", "approved")
        with self.assertRaisesRegex(UserError, "gỡ giữ"):
            self._move("payout", "paid")
        case.cancel_hold = "requested"
        with self.assertRaisesRegex(UserError, "đang xin hủy"):
            self._move("payout", "paid")
        case.cancel_hold = "none"
        self._move("payout", "paid")
        self.assertEqual(self.case.state, "paid")

    def test_one_person_can_hold_two_roles(self) -> None:
        """Kiêm nhiệm được khi được cấp cả hai nhóm."""
        self._go_to("waiting_approval")
        self.users["intake"].group_ids += self.env.ref(ROLE_GROUPS["manager"])
        self._move("intake", "approved")
        self.assertEqual(self.case.state, "approved")

    def test_state_cannot_be_set_from_outside(self) -> None:
        """Không ghi thẳng trạng thái hay phiên bản được, kể cả gửi kèm cờ nội bộ."""
        case = self.case.with_user(self.users["intake"]).with_context(
            refund_allow_state_write=True, refund_internal_version_bump=True
        )
        for values in ({"state": "paid"}, {"version": 9}):
            with self.subTest(values=values), self.assertRaisesRegex(UserError, "trực tiếp"):
                case.write(values)
        with self.assertRaisesRegex(UserError, "trạng thái nháp"):
            self._create(state="approved")
        with self.assertRaisesRegex(UserError, "trạng thái nháp"):
            self.env["refund.case"].with_context(default_state="approved").create({
                "line_vals": {"sale_line_id": self.sale_line.id, "requested_qty": 1},
            })
        # Tự thêm dòng "đã chi" vào lịch sử cũng không được.
        with self.assertRaises(AccessError):
            self.env["refund.event"].with_user(self.users["intake"]).create({
                "case_id": self.case.id, "version": 1, "event_type": "state_changed",
            })

    def test_edit_always_leaves_history(self) -> None:
        """Gửi kèm cờ nội bộ cũ cũng không sửa lén được."""
        case = self.case.with_user(self.users["intake"]).with_context(refund_creating_case=True)
        case.refund_method = "cash"
        case.line_ids.reason_code = "wrong_item"
        self.assertEqual(self.case.version, 3)
        self.assertEqual(
            self.case.event_ids.sorted("id").mapped("event_type"),
            ["created", "data_updated", "line_updated"],
        )

    def test_change_after_confirmation_needs_new_confirmation(self) -> None:
        """P0-11, D26: sửa sau khi khách xác nhận hoặc sau duyệt thì phải xác nhận, duyệt lại."""
        line = self.case.line_id.with_user(self.users["intake"]).with_context(correction=_CORRECTION)
        self._go_to("waiting_approval")
        line.requested_qty = 2
        with self.assertRaisesRegex(UserError, "đã thay đổi sau khi khách xác nhận"):
            self._move("manager", "approved")
        self._move("intake", "waiting_confirm")
        self._move("intake", "waiting_approval")
        self._move("manager", "approved")
        self.case.with_user(self.users["intake"]).refund_method = "cash"
        with self.assertRaisesRegex(UserError, "đã thay đổi sau khi khách xác nhận"):
            self._move("payout", "paid")
        self._move("intake", "waiting_confirm")
        with self.assertRaisesRegex(UserError, "chuyển thẳng"):
            self._move("payout", "paid")
        self._move("intake", "waiting_approval")
        self._move("manager", "approved")
        self._move("payout", "paid")
        self.assertEqual(self.case.state, "paid")

    def test_cancel_needs_reason(self) -> None:
        with self.assertRaisesRegex(UserError, "lý do"):
            self._move("intake", "cancelled", "  ")
        self.assertEqual(self.case.state, "draft")

    def test_verification_requires_method_actor_and_time(self) -> None:
        for field, value in (
            ("verification_method", "  "), ("verified_by_id", False), ("verified_at", False),
        ):
            with self.subTest(field=field):
                self.case = self._create(**{field: value})
                with self.assertRaisesRegex(UserError, "cách xác minh"):
                    self._move("intake", "verified")
                self.assertEqual(self.case.state, "draft")
                self.assertEqual(self.case.version, 1)

    def test_removed_condition_blocks_proposal_through_payout(self) -> None:
        for state, role, target in (
            ("inspected", "intake", "waiting_confirm"),
            ("waiting_confirm", "intake", "waiting_approval"),
            ("waiting_approval", "manager", "approved"),
            ("approved", "payout", "paid"),
        ):
            with self.subTest(state=state):
                self.case = self._create()
                self._go_to(state)
                self._inspect(condition_code=False)
                with self.assertRaisesRegex(UserError, "tình trạng thực tế"):
                    self._move(role, target)
                self.assertEqual(self.case.state, state)

    def test_inspection_must_be_complete(self) -> None:
        """Kho chưa ghi đủ kết quả thì chưa sang Đã kiểm hàng."""
        self._go_to("received")
        for values, message in (
            ({"inspection_state": "not_inspected"}, "kết quả và tình trạng"),
            ({"condition_code": False}, "kết quả và tình trạng"),
            ({"received_qty": 0, "eligible_qty": 0, "inspection_state": "not_inspected"},
             "kết quả và tình trạng"),
            ({"received_qty": 0}, "đủ điều kiện"),
            ({"received_qty": -1, "eligible_qty": 0}, "đủ điều kiện"),
            ({"eligible_qty": 2}, "đủ điều kiện"),
            ({"received_qty": 3, "eligible_qty": 3}, "khách yêu cầu"),
        ):
            with self.subTest(values=values):
                self._inspect(**values)
                with self.assertRaisesRegex(UserError, message):
                    self._move("inspection", "inspected")

    def test_receiving_is_not_inspecting(self) -> None:
        """D17, D18: kho mới nhận hàng thì chưa kiểm xong, chưa tính tiền được."""
        self._go_to("waiting_return")
        with self.assertRaisesRegex(UserError, "chuyển thẳng"):
            self._move("inspection", "inspected")
        self._move("inspection", "received")
        self.case.line_id.with_user(self.users["inspection"]).received_qty = 1
        with self.assertRaisesRegex(UserError, "kết quả và tình trạng"):
            self._move("inspection", "inspected")
        with self.assertRaisesRegex(UserError, "chuyển thẳng"):
            self._move("intake", "waiting_confirm")
        self.assertEqual(self.case.state, "received")

    def test_one_uninspected_line_holds_the_whole_ticket(self) -> None:
        """D04: Ticket hai dòng hàng, còn một dòng chưa kiểm thì cả Ticket phải chờ."""
        second = self.sale_line.copy({"order_id": self.sale_line.order_id.id})
        self.case = self._create(line_vals=None, line_ids=[
            fields.Command.create({"sale_line_id": line.id, "requested_qty": 1, "reason_code": "damaged"})
            for line in (self.sale_line, second)
        ])
        self._go_to("received")
        done, waiting = self.case.line_ids.with_user(self.users["inspection"])
        result = {"received_qty": 1, "eligible_qty": 1, "inspection_state": "inspected",
                  "condition_code": "Hỏng nút trái"}
        done.write(result)
        with self.assertRaisesRegex(UserError, "kết quả và tình trạng"):
            self._move("inspection", "inspected")
        waiting.write(result)
        self._move("inspection", "inspected")
        self.assertEqual(self.case.state, "inspected")

    def test_fault_not_found_waits(self) -> None:
        """D11c: chưa phát hiện lỗi thì dừng ở Đã kiểm hàng, kiểm lại xong mới đi tiếp."""
        self._go_to("received")
        self._inspect(inspection_state="fault_not_reproduced")
        self._move("inspection", "inspected")
        with self.assertRaisesRegex(UserError, "chưa phát hiện lỗi"):
            self._move("intake", "waiting_confirm")
        self._inspect()
        self._move("intake", "waiting_confirm")
        self.assertEqual(self.case.state, "waiting_confirm")

    def test_empty_parcel_is_inspected_with_zero(self) -> None:
        """Kiện rỗng: đã kiểm và nhận 0 món thì qua Đã kiểm hàng, không hoàn được, đóng được."""
        self._go_to("received")
        self._inspect(received_qty=0, eligible_qty=0, condition_code="Kiện rỗng")
        self._move("inspection", "inspected")
        with self.assertRaisesRegex(UserError, "Không có sản phẩm nào đủ điều kiện"):
            self._move("intake", "waiting_confirm")
        # Cửa hàng không giữ món nào, xác nhận xong nghĩa vụ thì đóng được.
        self._move("intake", "closed", settlement=SettlementState(handoff_confirmed=True))
        self.assertEqual(self.case.state, "closed")

    def test_reinspection_stops_every_later_step(self) -> None:
        """D11c: kho đổi thành chưa phát hiện lỗi thì khách xác nhận, duyệt, chi đều dừng."""
        for state, role, new_state in (
            ("waiting_confirm", "intake", "waiting_approval"),
            ("waiting_approval", "manager", "approved"),
            ("approved", "payout", "paid"),
        ):
            with self.subTest(state=state):
                self.case = self._create()
                self._go_to(state)
                self._inspect(inspection_state="fault_not_reproduced", eligible_qty=0)
                with self.assertRaisesRegex(UserError, "chưa phát hiện lỗi"):
                    self._move(role, new_state)
                self._inspect(eligible_qty=0)
                with self.assertRaisesRegex(UserError, "Không có sản phẩm nào đủ điều kiện"):
                    self._move(role, new_state)
                self.assertEqual(self.case.state, state)

    def test_eligible_quantity_stays_within_request(self) -> None:
        """Kho nhận dư vẫn ghi được, nhưng chỉ hoàn trong số khách yêu cầu."""
        self._go_to("received")
        self._inspect(received_qty=3)
        self._move("inspection", "inspected")
        self._inspect(received_qty=3, eligible_qty=2)
        with self.assertRaisesRegex(UserError, "vượt số lượng"):
            self._move("intake", "waiting_confirm")
        self._inspect(received_qty=3)
        self._move("intake", "waiting_confirm")
        self.assertEqual(self.case.state, "waiting_confirm")

    def test_finished_ticket_data_is_locked(self) -> None:
        """Đã chi, đã đóng, đã hủy thì không sửa được căn cứ hoàn tiền, phiên bản giữ nguyên."""
        self._go_to("paid")
        paid = self.case
        closed, cancelled = self._create(), self._create()
        self.case = closed
        self._go_to("closed")
        self.case = cancelled
        self._move("intake", "cancelled", "Tạo nhầm")
        for case in (paid, closed, cancelled):
            with self.subTest(state=case.state):
                version = case.version
                as_intake = case.with_user(self.users["intake"])
                with self.assertRaisesRegex(UserError, "không sửa được"):
                    as_intake.refund_method = "cash"
                with self.assertRaisesRegex(UserError, "Không đổi dòng hoặc số lượng"):
                    as_intake.line_id.requested_qty = 2
                # Đi qua nút Chỉnh sửa cũng không sửa được kết quả kiểm.
                with self.assertRaisesRegex(UserError, "không sửa được"):
                    case.line_id.with_user(self.users["inspection"]).with_context(
                        correction=_CORRECTION
                    ).eligible_qty = 0
                self.assertEqual(case.version, version)

    def test_customer_confirms_only_the_current_proposal(self) -> None:
        """D26: dữ liệu đổi sau khi lập phương án thì phải tính lại rồi khách mới xác nhận."""
        self._go_to("waiting_confirm")
        self._inspect(condition_code="Hỏng cả hai nút")
        with self.assertRaisesRegex(UserError, "sau khi lập phương án"):
            self._move("intake", "waiting_approval")
        self._move("intake", "waiting_confirm")
        self._move("intake", "waiting_approval")
        self.assertEqual(self.case.state, "waiting_approval")

    def test_only_manager_cancels_once_approved(self) -> None:
        """Đã từng duyệt thì chỉ Quản lý được hủy, kể cả khi đã quay lại chờ khách xác nhận."""
        self._go_to("approved")
        self._move("intake", "waiting_confirm")
        # Kho sửa lại thành không nhận món nào, để không vướng điều kiện trả hàng.
        self._inspect(received_qty=0, eligible_qty=0)
        # Vai duyệt chính là Quản lý, nên chỉ còn thử Tiếp nhận.
        with self.assertRaises(AccessError):
            self._move("intake", "cancelled", "Khách đổi ý")
        self.case.sudo().write({"cancel_hold": "requested", "cancel_version": self.case.version})
        self._move("manager", "cancelled", "Khách đổi ý", SettlementState(
            cancel_hold="requested", cancel_version=self.case.version, previously_approved=True,
            handoff_confirmed=True, receiver_verified=True, cancel_reason="Khách đổi ý",
        ))
        self.assertEqual(self.case.state, "cancelled")

    def test_shop_holding_goods_blocks_closing(self) -> None:
        """D33: đã nhận hàng mà chưa chi hoàn thì không hủy, không đóng."""
        self._go_to("inspected")
        for state in ("cancelled", "closed"):
            with self.subTest(state=state), self.assertRaisesRegex(UserError, "giữ hàng"):
                self._move("intake", state, "Khách đổi ý")
        self._move("intake", "waiting_confirm")
        self._move("intake", "waiting_approval")
        with self.assertRaisesRegex(UserError, "giữ hàng"):
            self._move("manager", "closed", "Không đủ bằng chứng")
        self._move("manager", "approved")
        with self.assertRaises(AccessError):
            self._move("intake", "cancelled", "Khách đổi ý")
        with self.assertRaisesRegex(UserError, "giữ hàng"):
            self._move("manager", "cancelled", "Khách đổi ý")

    def test_reopen_after_payment_cannot_be_paid_again(self) -> None:
        """D34: đã chi rồi mới khiếu nại thì không tính lại trên Ticket gốc."""
        self._go_to("closed")
        self._move("manager", "reopened", "Khách khiếu nại")
        with self.assertRaisesRegex(UserError, "đã chi hoàn"):
            self._move("manager", "waiting_confirm")
        self._move("manager", "closed")
        self.assertEqual(self.case.state, "closed")

    def test_reopen_before_inspection_cannot_skip_it(self) -> None:
        """Đóng sớm rồi mở lại cũng không bỏ qua được bước kiểm hàng (D18)."""
        self._move("intake", "verified")
        self._move("intake", "closed")
        self._move("intake", "reopened", "Khách muốn hoàn tiền")
        with self.assertRaisesRegex(UserError, "Chưa kiểm hàng"):
            self._move("intake", "waiting_confirm")


@tagged("post_install", "-at_install")
class TestTwoSessions(BaseCase):
    """Hai phiên thật trên hai kết nối, nên phải ghi dữ liệu thật rồi tự dọn."""

    def setUp(self) -> None:
        super().setUp()
        self.registry = Registry(get_db_name())
        with self.registry.cursor() as cr:
            env = api.Environment(cr, SUPERUSER_ID, {})
            line = _create_order_line(env)
            case = env["refund.case"].create({
                "verification_method": "invoice",
                "verified_by_id": env.uid,
                "verified_at": fields.Datetime.now(),
                "line_vals": {"sale_line_id": line.id, "requested_qty": 1},
            })
            self.case_id = case.id
            self.ids = (line.order_id.id, line.product_id.product_tmpl_id.id, line.order_id.partner_id.id)
        self.addCleanup(self._clean)

    def _clean(self) -> None:
        with self.registry.cursor() as cr:
            env = api.Environment(cr, SUPERUSER_ID, {})
            case = env["refund.case"].browse(self.case_id)
            case.event_ids.unlink()
            case.unlink()
            order, template, partner = self.ids
            env["sale.order"].browse(order).unlink()
            env["product.template"].browse(template).unlink()
            env["res.partner"].browse(partner).unlink()

    def _case(self, cr: Any) -> Any:
        return api.Environment(cr, SUPERUSER_ID, {})["refund.case"].browse(self.case_id)

    def test_only_one_of_two_sessions_wins(self) -> None:
        """Người sau phải chờ người trước, rồi đọc thấy trạng thái mới và bị chặn."""
        with self.registry.cursor() as first, self.registry.cursor() as second:
            self._case(first)._transition_state("draft", "verified")
            self._case(first).env.flush_all()
            # Người trước chưa lưu xong: người sau bị giữ ở khóa.
            second.execute("SET LOCAL lock_timeout = '300ms'")
            with mute_logger("odoo.sql_db"), self.assertRaises(LockNotAvailable):
                self._case(second)._transition_state("draft", "cancelled", reason="Khách hủy")
            second.rollback()
            first.commit()
            with self.assertRaisesRegex(UserError, "đã thay đổi"):
                self._case(second)._transition_state("draft", "cancelled", reason="Khách hủy")
            second.rollback()
            self.assertEqual(self._case(second).state, "verified")
