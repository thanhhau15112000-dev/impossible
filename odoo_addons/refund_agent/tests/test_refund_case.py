"""Kiểm thử H04 (ITCP-147 / H04.1 / H04.2): refund.case, refund.case.line, refund.event."""

import json

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged("post_install", "-at_install")
class TestRefundCase(TransactionCase):
    """Xác minh ràng buộc 1–1, XOR Sales/POS, version, refund.event bất biến và quyền D28."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.company = cls.env.company
        cls.partner = cls.env["res.partner"].create({"name": "Khách test H04"})
        cls.product = cls.env["product.product"].create(
            {
                "name": "Chuột test H04",
                "list_price": 450000.0,
                "type": "consu",
                "available_in_pos": True,
            }
        )
        cls.sale_order = cls.env["sale.order"].create(
            {
                "partner_id": cls.partner.id,
                "order_line": [
                    Command.create(
                        {
                            "product_id": cls.product.id,
                            "product_uom_qty": 2,
                            "price_unit": 450000.0,
                        }
                    )
                ],
            }
        )
        cls.sale_line = cls.sale_order.order_line[0]

        cls.pos_config = cls.env["pos.config"].search(
            [("company_id", "=", cls.company.id)],
            limit=1,
        )
        if not cls.pos_config:
            journal = cls.env["account.journal"].search(
                [("type", "=", "cash"), ("company_id", "=", cls.company.id)],
                limit=1,
            ) or cls.env["account.journal"].create(
                {
                    "name": "Cash Test H04",
                    "type": "cash",
                    "code": "CHT4",
                    "company_id": cls.company.id,
                }
            )
            pm = cls.env["pos.payment.method"].create(
                {
                    "name": "Cash H04",
                    "journal_id": journal.id,
                    "is_cash_count": True,
                    "company_id": cls.company.id,
                }
            )
            cls.pos_config = cls.env["pos.config"].create(
                {
                    "name": "POS Test H04",
                    "company_id": cls.company.id,
                    "payment_method_ids": [Command.set([pm.id])],
                }
            )
        cls.pos_session = cls.env["pos.session"].create(
            {"config_id": cls.pos_config.id, "user_id": cls.env.user.id}
        )
        cls.pos_order = cls.env["pos.order"].create(
            {
                "company_id": cls.company.id,
                "session_id": cls.pos_session.id,
                "partner_id": cls.partner.id,
                "amount_tax": 0.0,
                "amount_total": 450000.0,
                "amount_paid": 450000.0,
                "amount_return": 0.0,
                "lines": [
                    Command.create(
                        {
                            "product_id": cls.product.id,
                            "qty": 1,
                            "price_unit": 450000.0,
                            "price_subtotal": 450000.0,
                            "price_subtotal_incl": 450000.0,
                        }
                    )
                ],
            }
        )
        cls.pos_line = cls.pos_order.lines[0]

        cls.intake_user = new_test_user(
            cls.env,
            login="h04_intake",
            groups="base.group_user,refund_agent.group_refund_intake",
        )
        cls.inspection_user = new_test_user(
            cls.env,
            login="h04_inspection",
            groups="base.group_user,refund_agent.group_refund_inspection",
        )
        cls.report_user = new_test_user(
            cls.env,
            login="h04_report",
            groups="base.group_user,refund_agent.group_refund_report",
        )
        cls.approval_user = new_test_user(
            cls.env,
            login="h04_approval",
            groups="base.group_user,refund_agent.group_refund_approval",
        )

    def _create_sales_case(self, qty: int = 1, **extra):
        vals = {
            "partner_id": False,
            "intake_channel": "counter",
            "line_vals": {
                "sale_line_id": self.sale_line.id,
                "requested_qty": qty,
                "reason_code": "damaged",
            },
        }
        vals.update(extra)
        return self.env["refund.case"].with_user(self.intake_user).create(vals)

    def test_create_sales_and_pos_cases_with_sequence_and_allow_multiple_per_line(self) -> None:
        case_sales = self._create_sales_case(qty=1)
        case_sales_2 = self._create_sales_case(qty=1)
        case_pos = self.env["refund.case"].with_user(self.intake_user).create(
            {
                "partner_id": self.partner.id,
                "intake_channel": "counter",
                "line_ids": [
                    Command.create(
                        {
                            "pos_line_id": self.pos_line.id,
                            "requested_qty": 1,
                            "reason_code": "wrong_item",
                        }
                    )
                ],
            }
        )

        self.assertTrue(case_sales.name.startswith("RF/"))
        self.assertNotEqual(case_sales.name, case_sales_2.name)
        self.assertEqual(case_sales.state, "draft")
        self.assertEqual(case_sales.version, 1)
        self.assertEqual(case_sales.purchase_channel, "sales")
        self.assertFalse(case_sales.partner_id)
        self.assertEqual(case_pos.purchase_channel, "pos")
        self.assertEqual(len(case_sales.event_ids), 1)
        self.assertEqual(case_sales.event_ids[0].event_type, "created")

    def test_line_constraints_missing_both_xor_qty_and_unique_case(self) -> None:
        # Không truyền dòng yêu cầu
        with self.assertRaises(ValidationError):
            self.env["refund.case"].with_user(self.intake_user).create({"intake_channel": "counter"})

        # Thiếu cả hai dòng gốc
        with self.assertRaises(ValidationError):
            self.env["refund.case"].with_user(self.intake_user).create(
                {"line_vals": {"requested_qty": 1, "reason_code": "other"}}
            )

        # Có cả hai dòng gốc
        with self.assertRaises(ValidationError):
            self.env["refund.case"].with_user(self.intake_user).create(
                {
                    "line_vals": {
                        "sale_line_id": self.sale_line.id,
                        "pos_line_id": self.pos_line.id,
                        "requested_qty": 1,
                        "reason_code": "other",
                    }
                }
            )

        # requested_qty <= 0
        with self.assertRaises(ValidationError):
            self._create_sales_case(qty=0)

        # Tạo dòng thứ 2 cho cùng Ticket phải bị chặn (1–1)
        case = self._create_sales_case(qty=1)
        with self.assertRaises(Exception):
            with self.env.cr.savepoint():
                self.env["refund.case.line"].create(
                    {
                        "case_id": case.id,
                        "pos_line_id": self.pos_line.id,
                        "requested_qty": 1,
                        "reason_code": "other",
                    }
                )

    def test_version_bump_and_note_does_not_bump_version(self) -> None:
        case = self._create_sales_case(qty=1)
        line = case.line_id

        # Sửa số lượng -> version +1 và sinh event line_updated
        line.with_user(self.intake_user).write({"requested_qty": 2})
        self.assertEqual(case.version, 2)
        latest = case.event_ids.sorted("id", reverse=True)[0]
        self.assertEqual(latest.event_type, "line_updated")
        self.assertEqual(latest.version, 2)
        self.assertEqual(latest.actor_id, self.intake_user)
        payload = json.loads(latest.changes)
        self.assertEqual(payload["requested_qty"], {"old": 1, "new": 2})

        # Sửa customer_note -> KHÔNG tăng version nhưng VẪN ghi event note_updated
        line.with_user(self.intake_user).write({"customer_note": "Khách mô tả vết trầy"})
        self.assertEqual(case.version, 2)
        note_event = case.event_ids.sorted("id", reverse=True)[0]
        self.assertEqual(note_event.event_type, "note_updated")
        self.assertEqual(note_event.version, 2)

        # Kiểm định (không có perm_write trên refund.case) vẫn ghi được inspection_state = fault_not_reproduced
        line.with_user(self.inspection_user).write(
            {"inspection_state": "fault_not_reproduced", "received_qty": 2}
        )
        self.assertEqual(case.version, 3)
        self.assertEqual(case.inspection_state, "fault_not_reproduced")

        # Đổi phương thức hoàn -> version +1
        case.with_user(self.intake_user).write({"refund_method": "bank_transfer"})
        self.assertEqual(case.version, 4)

    def test_event_immutability_role_permissions_and_state_guard(self) -> None:
        case = self._create_sales_case(qty=1)
        event = case.event_ids[0]

        # Cấm sửa/xóa refund.event và cấm xóa refund.case từ user thường (ORM chặn trước với thông báo nghiệp vụ)
        with self.assertRaises(UserError):
            event.with_user(self.intake_user).write({"reason": "Sửa trái phép"})
        with self.assertRaises(UserError):
            event.with_user(self.intake_user).unlink()
        with self.assertRaises(UserError):
            case.with_user(self.intake_user).unlink()

        # Báo cáo & Phê duyệt chỉ đọc
        with self.assertRaises(AccessError):
            case.with_user(self.report_user).write({"refund_method": "cash"})
        with self.assertRaises(AccessError):
            case.with_user(self.approval_user).write({"refund_method": "cash"})

        # Cấm ghi trực tiếp state/version
        with self.assertRaises(UserError):
            case.with_user(self.intake_user).write({"state": "verified"})
        with self.assertRaises(UserError):
            case.with_user(self.intake_user).write({"version": 99})

        # Chuyển trạng thái qua helper có kiểm tra trạng thái kỳ vọng
        case.with_user(self.intake_user).write({
            "verification_method": "invoice",
            "verified_by_id": self.intake_user.id,
            "verified_at": fields.Datetime.now(),
        })
        case.with_user(self.intake_user)._transition_state(
            expected_state="draft",
            new_state="verified",
            reason="Đối chiếu đơn thành công",
        )
        self.assertEqual(case.state, "verified")
        with self.assertRaises(UserError):
            case.with_user(self.intake_user)._transition_state(
                expected_state="draft",
                new_state="cancelled",
            )

    def test_sequence_unique_per_company(self) -> None:
        other_company = self.env["res.company"].create({"name": "Company B H04"})
        name_a = self.env["refund.case"]._next_case_name(self.company.id)
        name_b = self.env["refund.case"]._next_case_name(other_company.id)
        self.assertTrue(name_a.startswith("RF/"))
        self.assertTrue(name_b.startswith("RF/"))
        self.assertTrue(name_b.endswith("/00001"))
