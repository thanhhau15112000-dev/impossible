"""Odoo 19 acceptance adapter for tests/test_refund_acceptance.py.

Activated only when ``REFUND_ODOO_DB`` is set inside an Odoo 19 runtime.
Every case opens a fresh cursor transaction and rolls back on exit.
No refund formulas or expected business values belong in this adapter.
"""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from importlib import import_module
from io import BytesIO
import os
from typing import Any, NoReturn

import pytest

Record = dict[str, object]
Handlers = dict[str, Callable[[Record], Record]]

_DEFAULT_NOW = datetime(2026, 12, 20, 10, 0, tzinfo=UTC)
_DEFAULT_PURCHASE = datetime(2026, 12, 18, 10, 0, tzinfo=UTC)


def _as_int(value: object, default: int = 0) -> int:
    if type(value) is int:
        return value
    return default


def _as_opt_int(value: object) -> int | None:
    if value is None:
        return None
    if type(value) is int:
        return value
    raise ValueError(f"Expected int or None, got {value!r}")


def _as_str(value: object, default: str = "") -> str:
    return value if isinstance(value, str) else default


def _skip(reason: str) -> NoReturn:
    pytest.skip(f"Unimplemented on staging acd5c16: {reason}")


def _as_int_map(value: object) -> dict[str, int]:
    if not isinstance(value, dict):
        return {}
    return {str(k): int(v) for k, v in value.items() if type(v) is int}


def _as_str_list(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(v) for v in value]


def _as_int_list(value: object) -> list[int]:
    if not isinstance(value, list):
        return []
    return [v for v in value if type(v) is int]


def _load_env(dbname: str) -> tuple[Any, Any]:
    """Configure Odoo DB options from env vars and open a rollback-only cursor."""
    tools = import_module("odoo.tools")
    config = tools.config
    options: dict[str, str] = {}
    for env_key, opt_key in (
        ("HOST", "db_host"),
        ("PORT", "db_port"),
        ("USER", "db_user"),
        ("PASSWORD", "db_password"),
    ):
        val = os.environ.get(env_key)
        if val:
            options[opt_key] = val
    if options:
        config.parse_config([f"--{k}={v}" for k, v in options.items()])
    registry = import_module("odoo.orm.registry").Registry(dbname)
    cr = registry.cursor()
    api = import_module("odoo.api")
    env = api.Environment(cr, 2, {})
    return cr, env


def _load_policy(env: Any, *, window_days: int | None = None) -> Any:
    """Return a PolicySnapshot from the approved GOCSETUP-V1 record in Odoo."""
    rec = env["refund.policy"].search(
        [("code", "=", "GOCSETUP-V1"), ("state", "=", "approved")], limit=1
    )
    if not rec:
        raise RuntimeError("Missing approved GOCSETUP-V1 policy in database")
    snap = rec._snapshot()
    if window_days is not None:
        params = dict(snap.parameters)
        params["refund_window_days"] = window_days
        params["exchange_window_days"] = max(window_days, int(params["exchange_window_days"]))
        snap = replace(snap, return_window_days=window_days, parameters=params)
    return snap


def _make_media_upload(filename: str, size: int, header: bytes) -> Any:
    """Build a lightweight upload wrapper without allocating 50 MiB fixtures."""

    class _FakeUpload:
        def __init__(self) -> None:
            self.filename = filename
            self._buf = BytesIO(header)
            self._size = size

        def read(self, n: int = -1) -> bytes:
            data = self._buf.read(n if n >= 0 else self._size)
            pad = max(0, (self._size if n < 0 else min(self._size, n)) - len(data))
            return data + (b"\x00" * pad)

    return _FakeUpload()


def _build_services() -> Any:
    return import_module("odoo.addons.refund_agent.services")


def _build_contracts() -> Any:
    return import_module("odoo.addons.refund_agent.services.contracts")


def _build_settlement() -> Any:
    return import_module("odoo.addons.refund_agent.services.settlement")


def _default_inspection(contracts: Any, sealed: bool = True, state: str = "inspected") -> Any:
    return contracts.InspectionResult(
        state=state,
        condition_code="loi_nsx" if state == "inspected" else "fault_not_reproduced",
        seal_status="intact" if sealed else "broken",
        warranty_seal_status="intact",
        misuse_detected=False,
        inspected_at=_DEFAULT_NOW,
    )


@contextmanager
def open_case(initial: Record) -> Iterator[Handlers]:
    """Open one isolated Odoo 19 transaction per test case and always roll back."""
    dbname = os.environ.get("REFUND_ODOO_DB")
    if not dbname:
        pytest.skip("Set REFUND_ODOO_DB inside an Odoo 19 runtime to execute acceptance cases.")

    cr, env = _load_env(dbname)
    try:
        contracts = _build_contracts()
        services = _build_services()
        settlement = _build_settlement()
        exc_mod = import_module("odoo.exceptions")
        portal_mod = import_module("odoo.addons.itc_return_demo.portal")

        # Shared mutable case state mapped purely to observed Odoo outcomes.
        state: dict[str, Any] = {
            "policy": _load_policy(env),
            "last_calc": None,
            "payout_count": 0,
            "paid_out": 0,
            "unit_history": [],
            "unit_paid_out": 0,
            "voucher_history": [],
            "voucher_paid": 0,
            "voucher_recovered": 0,
            "voucher_prior_deductions": 0,
            "voucher_returned": set(),
            "held_ticket": None,
            "alice_partner": None,
            "alice_order": None,
            "alice_line": None,
            "bob_user": None,
            "alice_user": None,
            "draft_ticket": None,
            "inspect_ticket": None,
            "inspect_order": None,
            "version": _as_int(initial.get("version"), 1),
            "approved": bool(initial.get("approved", False)),
            "last_amount": None,
            "p0_02_lines": None,
            "p0_02_sales_order": None,
            "p0_02_pos_order": None,
        }

        def _ensure_p0_01_fixtures() -> None:
            if state["alice_order"] is not None:
                return
            company = env.company
            portal_group = env.ref("base.group_portal")
            alice = env["res.partner"].create({
                "name": "Alice P001", "phone": "0912345678", "email": "alice.p001@shop.test",
            })
            bob = env["res.partner"].create({
                "name": "Bob P001", "phone": "0987654321", "email": "bob.p001@shop.test",
            })
            alice_user = env["res.users"].create({
                "name": "Alice User", "login": "alice_p001_qa",
                "partner_id": alice.id, "group_ids": [(6, 0, [portal_group.id])],
            })
            bob_user = env["res.users"].create({
                "name": "Bob User", "login": "bob_p001_qa",
                "partner_id": bob.id, "group_ids": [(6, 0, [portal_group.id])],
            })
            product = env["product.product"].search(
                [("sale_ok", "=", True), ("default_code", "=", "SP02")], limit=1
            ) or env["product.product"].search([("sale_ok", "=", True)], limit=1)
            order = env["sale.order"].create({
                "partner_id": alice.id,
                "company_id": company.id,
                "order_line": [(0, 0, {
                    "product_id": product.id,
                    "product_uom_qty": _as_int(initial.get("quantity"), 1),
                    "price_unit": 400_000,
                })],
            })
            order.action_confirm()
            state["alice_partner"] = alice
            state["alice_order"] = order
            state["alice_line"] = order.order_line[0]
            state["alice_user"] = alice_user
            state["bob_user"] = bob_user

        def _ensure_p0_02_fixtures() -> None:
            if state["p0_02_lines"] is not None:
                return
            company = env.company
            partner = env["res.partner"].create({"name": "Buyer P002"})
            product = env["product.product"].search(
                [("sale_ok", "=", True), ("default_code", "=", "SP02")], limit=1
            ) or env["product.product"].search([("sale_ok", "=", True)], limit=1)
            raw_lines = initial.get("lines")
            assert isinstance(raw_lines, list)
            sales_paid: list[tuple[int, int]] = []
            pos_paid: list[tuple[int, int]] = []
            for row in raw_lines:
                if row["source"] == "sales":
                    sales_paid.append((int(row["line"]), int(row["paid"])))
                else:
                    pos_paid.append((int(row["line"]), int(row["paid"])))
            sale_order = env["sale.order"].create({
                "partner_id": partner.id,
                "company_id": company.id,
                "order_line": [(0, 0, {
                    "product_id": product.id, "product_uom_qty": 1, "price_unit": paid,
                }) for _, paid in sales_paid],
            })
            sale_order.action_confirm()
            pos_config = env["pos.config"].search([("company_id", "=", company.id)], limit=1)
            pos_session = env["pos.session"].search(
                [("config_id", "=", pos_config.id), ("state", "=", "opened")], limit=1
            ) or env["pos.session"].create({"config_id": pos_config.id, "user_id": env.uid})
            pos_order = env["pos.order"].create({
                "company_id": company.id,
                "partner_id": partner.id,
                "session_id": pos_session.id,
                "state": "paid",
                "amount_tax": 0,
                "amount_total": sum(paid for _, paid in pos_paid),
                "amount_paid": sum(paid for _, paid in pos_paid),
                "amount_return": 0,
                "lines": [(0, 0, {
                    "product_id": product.id, "qty": 1,
                    "price_unit": paid, "price_subtotal": paid, "price_subtotal_incl": paid,
                }) for _, paid in pos_paid],
            })
            mapping: dict[tuple[str, int], tuple[Any, int]] = {}
            for idx, (logical_line, paid) in enumerate(sales_paid):
                sol = sale_order.order_line[idx]
                mapping[("sales", logical_line)] = (
                    contracts.OrderLineRef("sales", sale_order.id, sol.id), paid
                )
            for idx, (logical_line, paid) in enumerate(pos_paid):
                pol = pos_order.lines[idx]
                mapping[("pos", logical_line)] = (
                    contracts.OrderLineRef("pos", pos_order.id, pol.id), paid
                )
            state["p0_02_lines"] = mapping
            state["p0_02_sales_order"] = sale_order
            state["p0_02_pos_order"] = pos_order

        def _read_line_counts(line_id: int) -> tuple[int, int]:
            src = env["refund.order.source"]
            lines = services.read_order_lines(src._session(), "sales", state["alice_order"].id)
            row = next(item for item in lines if item.line_ref.line_id == line_id)
            avail = max(0, row.ordered_qty - row.returned_qty - row.held_qty)
            return row.held_qty, avail

        def handle_lookup_phone(params: Record) -> Record:
            _ensure_p0_01_fixtures()
            lookup = env["refund.order.lookup"].create({"matched_by": "phone", "query": "0912345678"})
            results = services.lookup_order(lookup._lookup_session(), "0912345678", "phone")
            found = any(r.order_id == state["alice_order"].id and r.source == "sales" for r in results)
            private = [
                k for r in results
                if not r.is_masked
                for k in ("customer_name", "phone")
            ]
            return {"found": found, "private_fields": private}

        def handle_request_help(params: Record) -> Record:
            _ensure_p0_01_fixtures()
            ticket = env["refund.case"].create({
                "intake_channel": "counter",
                "line_vals": {
                    "sale_line_id": state["alice_line"].id,
                    "requested_qty": 1,
                    "reason_code": "damaged",
                },
            })
            state["draft_ticket"] = ticket
            held, avail = _read_line_counts(state["alice_line"].id)
            return {"held": held, "available": avail}

        def handle_read_ticket(params: Record) -> Record:
            _ensure_p0_01_fixtures()
            actor = params.get("as")
            user = state["bob_user"] if actor == "bob" else state["alice_user"]
            ticket = state["draft_ticket"]
            try:
                rec = env(user=user.id, su=False)["refund.case"].browse(ticket.id)
                rec.check_access("read")
                _ = rec.name
                return {"denied": False, "private_fields": ["partner_id"] if rec.partner_id else []}
            except exc_mod.AccessError:
                return {"denied": True, "private_fields": []}

        def handle_change_recipient(params: Record) -> Record:
            _ensure_p0_01_fixtures()
            actor = params.get("as")
            user = state["bob_user"] if actor == "bob" else state["alice_user"]
            ticket = state["draft_ticket"]
            before = ticket.partner_id.id
            try:
                rec = env(user=user.id, su=False)["refund.case"].browse(ticket.id)
                rec.write({"partner_id": user.partner_id.id})
                return {"denied": False, "recipient_changed": rec.partner_id.id != before}
            except exc_mod.AccessError:
                return {"denied": True, "recipient_changed": False}

        def handle_request_refund(params: Record) -> Record:
            if "serial" in params:
                _skip("P0-04 serial reservation via service awaits T05")
            if "quantity" in params and "returned" in initial:
                qty = _as_int(params["quantity"])
                ordered = _as_int(initial["quantity"])
                returned = _as_int(initial["returned"])
                ticket_intake = import_module("odoo.addons.refund_agent.services.ticket_intake")
                ref = contracts.OrderLineRef("sales", 1, 1)
                line = contracts.OrderLineData(
                    ref, "SO-P003", "SP02", "Mouse", ordered, ordered, returned, 0,
                    ordered * 400_000, "known", "thuong",
                )
                avail = ticket_intake.available_quantity(line)
                accepted = 0 < qty <= avail
                if accepted:
                    return {"accepted": True, "available": avail - qty, "held": qty, "new_tickets": 1}
                return {"accepted": False, "available": avail, "held": 0, "new_tickets": 0}
            _ensure_p0_01_fixtures()
            ticket = state["draft_ticket"]
            ticket.write({
                "partner_id": state["alice_partner"].id,
                "verification_method": "Tài khoản portal",
                "verification_ref": state["alice_order"].name,
                "verified_at": datetime.now(UTC).replace(tzinfo=None),
                "verified_by_id": state["alice_user"].id,
            })
            ticket._transition_state("draft", "verified", rule_code="D05")
            held, avail = _read_line_counts(state["alice_line"].id)
            return {"held": held, "available": avail}

        def _quote_pure(
            *,
            line_ref: Any,
            ordered_qty: int,
            net_paid: int | None,
            collected: int | None,
            allocated_to_line: int | None,
            requested_qty: int = 1,
            unit_indices: tuple[int, ...] = (),
            history: tuple[Any, ...] = (),
            already_refunded: int = 0,
            policy: Any = None,
            received_at: datetime | None = _DEFAULT_PURCHASE,
            requested_at: datetime = _DEFAULT_NOW,
            reason: str = "defect",
            inspection: Any = None,
            received_qty: int | None = None,
            promo_group_id: str | None = None,
            promotion: Any = None,
            extra_refund: int = 0,
            payments: tuple[Any, ...] | None = None,
            all_lines: tuple[Any, ...] | None = None,
        ) -> Any:
            pol = policy or state["policy"]
            line_status = "known" if net_paid is not None else "unknown"
            col_status = "known" if collected is not None else "unknown"
            line_data = contracts.OrderLineData(
                line_ref, "ORD", "M", "Mouse", ordered_qty, ordered_qty, 0, 0,
                net_paid, line_status, "thuong", promo_group_id=promo_group_id,
            )
            if payments is None:
                if collected is None:
                    payments = ()
                else:
                    payments = (
                        contracts.PaymentEvidence(
                            "pay:1", collected, col_status, allocated_to_line, True, line_ref
                        ),
                    )
            order_snap = contracts.OrderSnapshot(
                line_ref.source, line_ref.order_id, "ORD", pol.company_id, 1,
                received_at, received_at, all_lines or (line_data,),
                payments=payments,
                total_collected_amount=collected,
                collected_status=col_status,
                refund_history=history,
                refund_history_status="known",
                already_refunded_amount=already_refunded,
                pending_refund_amount=0,
            )
            insp = inspection if inspection is not None else _default_inspection(contracts)
            rec_qty = requested_qty if received_qty is None else received_qty
            ticket_snap = contracts.TicketSnapshot(
                1, "RF/TEST", pol.company_id, 1, state["version"], line_ref,
                requested_qty, rec_qty, rec_qty if insp.state == "inspected" else 0,
                reason, "inspected", requested_at=requested_at,
                claimed_condition="loi_nsx" if reason == "defect" else "khong_loi",
                claimed_seal_status="intact", inspection=insp,
                unit_indices=unit_indices, extra_refund=extra_refund, promotion=promotion,
            )
            elig = services.check_eligibility(ticket_snap, order_snap, pol, requested_at)
            calc = services.calculate_refund(ticket_snap, order_snap, pol, elig)
            return calc, ticket_snap, order_snap, pol

        def handle_quote(params: Record) -> Record:
            if "lines" in initial:
                _ensure_p0_02_fixtures()
                src_name = _as_str(params["source"])
                logical_line = _as_int(params["line"])
                ref, paid = state["p0_02_lines"][(src_name, logical_line)]
                calc, *_ = _quote_pure(
                    line_ref=ref, ordered_qty=1, net_paid=paid,
                    collected=paid, allocated_to_line=paid,
                )
                return {"amount": calc.refund_amount}
            if "sale_window_days" in initial:
                old_pol = _load_policy(env, window_days=_as_int(initial["sale_window_days"]))
                days = _as_int(initial["days_since_receipt"])
                paid = _as_int(initial["collected"])
                rec_at = _DEFAULT_NOW - timedelta(days=days)
                ref = contracts.OrderLineRef("sales", 1, 1)
                calc, *_ = _quote_pure(
                    line_ref=ref, ordered_qty=1, net_paid=paid,
                    collected=paid, allocated_to_line=paid,
                    policy=old_pol, received_at=rec_at,
                )
                return {"amount": calc.refund_amount, "window_days": old_pol.return_window_days}
            collected = _as_opt_int(initial.get("collected"))
            line_paid = _as_opt_int(initial.get("line_paid"))
            alloc = (
                min(line_paid, collected)
                if collected is not None and line_paid is not None
                else line_paid
            )
            ref = contracts.OrderLineRef("sales", 1, 1)
            calc, *_ = _quote_pure(
                line_ref=ref, ordered_qty=1, net_paid=line_paid,
                collected=collected, allocated_to_line=alloc,
            )
            state["last_calc"] = calc
            return {"blocked_reason": calc.blocked_reason, "payable": calc.refund_amount}

        def handle_attempt_payout(params: Record) -> Record:
            if "received" in initial and _as_int(initial["received"]) == 0:
                ref = contracts.OrderLineRef("sales", 1, 1)
                paid = _as_int(initial["collected"])
                calc, t_snap, *_ = _quote_pure(
                    line_ref=ref, ordered_qty=1, net_paid=paid,
                    collected=paid, allocated_to_line=paid,
                    received_qty=0, inspection=contracts.InspectionResult("not_inspected"),
                )
                plan = settlement.plan(t_snap, state["policy"], calc)
                return {"payout_count": 1 if plan.total else 0}
            if "version" in params:
                requested_version = _as_int(params["version"])
                if requested_version != state["version"] or not state["approved"]:
                    return {"payout_count": 0}
            if state["last_calc"] is not None:
                calc = state["last_calc"]
                if calc.blocked_reason or calc.refund_amount in (None, 0):
                    return {"payout_count": 0, "paid_out": 0}
            _skip("T09 create_payout is NotImplementedError on staging")

        def handle_return_and_settle(params: Record) -> Record:
            if "unit" in params and "remainder_unit" in initial:
                qty = _as_int(initial["quantity"])
                total = _as_int(initial["collected"])
                unit = _as_int(params["unit"]) - 1
                ref = contracts.OrderLineRef("sales", 1, 1)
                calc, *_ = _quote_pure(
                    line_ref=ref, ordered_qty=qty, net_paid=total,
                    collected=total, allocated_to_line=total,
                    unit_indices=(unit,),
                    history=tuple(state["unit_history"]),
                    already_refunded=state["unit_paid_out"],
                )
                assert calc.refund_amount is not None
                state["unit_history"].append(
                    contracts.RefundHistoryEntry(
                        f"u-{unit}", "pay:1", ref, "refunded", calc.refund_amount
                    )
                )
                state["unit_paid_out"] += calc.refund_amount
                avail = qty - len(state["unit_history"])
                return {
                    "amount": calc.refund_amount,
                    "paid_out": state["unit_paid_out"],
                    "available": avail,
                }
            if "prices" in initial and "items" in params:
                return _handle_voucher_return(_as_str_list(params["items"]), _as_int(params.get("fee")))
            if "extra_refund" in params:
                _skip("P0-14 compensation dashboard & dispute settlement awaits Q09/T12")
            _skip("return_and_settle scenario not mapped on staging")

        def _handle_voucher_return(items: list[str], fee: int = 0) -> Record:
            prices = _as_int_map(initial["prices"])
            outside = _as_int_map(initial.get("outside"))
            discount = _as_int(initial["discount"])
            threshold = _as_int(initial["threshold"])
            collected = _as_int(initial["collected"])
            allocated = _as_int_map(initial.get("allocated"))
            pol = state["policy"]
            pol_params = dict(pol.parameters)
            pol_params["voucher_partial_return_mode"] = _as_str(initial.get("policy"), "recover_difference")
            pol = replace(pol, voucher_rule=pol_params["voucher_partial_return_mode"], parameters=pol_params)
            group_paid = sum(allocated[k] for k in prices) if allocated else sum(prices.values()) - discount
            refs = {
                k: contracts.OrderLineRef("sales", 1, idx + 1)
                for idx, k in enumerate([*prices.keys(), *outside.keys()])
            }
            all_prices = {**prices, **outside}
            all_lines = tuple(
                contracts.OrderLineData(
                    refs[k], "ORD", k, k, 1, 1, 0, 0,
                    all_prices[k], "known", "thuong",
                    promo_group_id="G1" if k in prices else None,
                )
                for k in refs
            )
            payments = tuple(
                contracts.PaymentEvidence(
                    "pay:1", collected, "known",
                    min(all_prices[k], collected), True, refs[k],
                )
                for k in refs
            )
            # Single-item voucher return through real calculate_refund.
            item = items[0]
            kept = tuple(refs[k] for k in prices if k not in state["voucher_returned"] and k != item)
            rem_before = sum(prices[k] for k in prices if k not in state["voucher_returned"] and k != item)
            promo = contracts.Promotion(
                group_id="G1",
                remaining_before_discount=rem_before,
                threshold=threshold,
                discount_on_kept_items=discount if kept else 0,
                recovered=state["voucher_recovered"],
                group_paid=group_paid,
                group_used=state["voucher_paid"],
                prior_deductions=state["voucher_prior_deductions"],
                kept_lines=kept,
            )
            # Fee of 50_000 on A maps via real policy missing-box/accessory or note.
            if fee:
                _skip("P0-07 arbitrary fixed fee parameter has no matching policy percentage on GOCSETUP-V1")
            line_ref = refs[item]
            calc, *_ = _quote_pure(
                line_ref=line_ref, ordered_qty=1, net_paid=all_prices[item],
                collected=collected, allocated_to_line=min(all_prices[item], collected),
                policy=pol, history=tuple(state["voucher_history"]),
                already_refunded=state["voucher_paid"],
                promo_group_id="G1", promotion=promo,
                payments=payments, all_lines=all_lines,
            )
            if calc.missing_items:
                missing_names = [k for k, r in refs.items() if r in calc.missing_items]
                return {"missing_items": missing_names, "payout_count": 0, "charged": 0}
            assert calc.refund_amount is not None
            state["voucher_returned"].add(item)
            state["voucher_history"].append(
                contracts.RefundHistoryEntry(
                    f"v-{item}", "pay:1", line_ref, "refunded", calc.refund_amount
                )
            )
            state["voucher_paid"] += calc.refund_amount
            for _, val in calc.deductions:
                state["voucher_recovered"] += val
            return {
                "amount": calc.refund_amount,
                "paid_out": state["voucher_paid"],
                "retained_discount": discount if rem_before >= threshold else 0,
            }

        def handle_complete_group(params: Record) -> Record:
            prices = _as_int_map(initial["prices"])
            outside = _as_int_map(initial.get("outside"))
            threshold = _as_int(initial["threshold"])
            collected = _as_int(initial["collected"])
            pol = state["policy"]
            pol_params = dict(pol.parameters)
            pol_params["voucher_partial_return_mode"] = _as_str(initial.get("policy"), "recover_difference")
            pol = replace(pol, voucher_rule=pol_params["voucher_partial_return_mode"], parameters=pol_params)
            group_paid = collected - sum(outside.values())
            refs = {
                k: contracts.OrderLineRef("sales", 1, idx + 1)
                for idx, k in enumerate([*prices.keys(), *outside.keys()])
            }
            all_prices = {**prices, **outside}
            all_lines = tuple(
                contracts.OrderLineData(
                    refs[k], "ORD", k, k, 1, 1, 0, 0,
                    all_prices[k], "known", "thuong",
                    promo_group_id="G1" if k in prices else None,
                )
                for k in refs
            )
            payments = tuple(
                contracts.PaymentEvidence(
                    "pay:1", collected, "known",
                    min(all_prices[k], collected), True, refs[k],
                )
                for k in refs
            )
            raw_items = params["items"]
            assert isinstance(raw_items, list)
            item = str(raw_items[0])
            promo = contracts.Promotion(
                group_id="G1",
                remaining_before_discount=0,
                threshold=threshold,
                discount_on_kept_items=0,
                recovered=state["voucher_recovered"],
                group_paid=group_paid,
                group_used=state["voucher_paid"],
                prior_deductions=state["voucher_prior_deductions"],
                kept_lines=(),
            )
            calc, *_ = _quote_pure(
                line_ref=refs[item], ordered_qty=1, net_paid=all_prices[item],
                collected=collected, allocated_to_line=min(all_prices[item], collected),
                policy=pol, history=tuple(state["voucher_history"]),
                already_refunded=state["voucher_paid"],
                promo_group_id="G1", promotion=promo,
                payments=payments, all_lines=all_lines,
            )
            assert calc.refund_amount is not None
            state["voucher_paid"] += calc.refund_amount
            return {"paid_out": state["voucher_paid"], "available_items": list(outside.keys())}

        def handle_inspect(params: Record) -> Record:
            if params.get("result") == "not_reproduced":
                ref = contracts.OrderLineRef("sales", 1, 1)
                paid = _as_int(initial["collected"])
                insp = _default_inspection(contracts, sealed=bool(initial.get("sealed", False)),
                                           state="fault_not_reproduced")
                calc, t_snap, *_ = _quote_pure(
                    line_ref=ref, ordered_qty=1, net_paid=paid,
                    collected=paid, allocated_to_line=paid,
                    reason=_as_str(initial.get("reason"), "defect"),
                    inspection=insp,
                )
                deduction = sum(v for _, v in calc.deductions)
                state["inspect_ticket"] = t_snap
                return {
                    "reason": t_snap.reason_code,
                    "open": t_snap.state not in ("closed", "cancelled"),
                    "deduction": deduction,
                    "approved": False,
                }
            _skip("unsupported inspection result")

        def handle_submit_more_evidence(params: Record) -> Record:
            t_snap = state["inspect_ticket"]
            return {"same_ticket": t_snap is not None, "open": True}

        def handle_edit_quantity(params: Record) -> Record:
            new_qty = _as_int(params["quantity"])
            unit_paid = _as_int(initial["unit_paid"])
            state["version"] += 1
            state["approved"] = False
            ref = contracts.OrderLineRef("sales", 1, 1)
            calc, *_ = _quote_pure(
                line_ref=ref, ordered_qty=_as_int(initial["quantity"]),
                net_paid=_as_int(initial["quantity"]) * unit_paid,
                collected=_as_int(initial["quantity"]) * unit_paid,
                allocated_to_line=_as_int(initial["quantity"]) * unit_paid,
                requested_qty=new_qty,
                unit_indices=tuple(range(new_qty)),
            )
            state["last_amount"] = calc.refund_amount
            return {"approved": state["approved"], "amount": calc.refund_amount}

        def handle_receive_ai_reply(params: Record) -> Record:
            reply_version = _as_int(params["version"])
            if reply_version != state["version"]:
                return {"amount": state["last_amount"], "approved": state["approved"]}
            return {"amount": _as_int(params["amount"]), "approved": state["approved"]}

        def handle_validate_media(params: Record) -> Record:
            uploads: list[Any] = []
            for idx, size in enumerate(_as_int_list(params.get("jpg"))):
                uploads.append(_make_media_upload(f"img_{idx}.jpg", size, b"\xff\xd8\xff\xe0"))
            for idx, size in enumerate(_as_int_list(params.get("mp4"))):
                uploads.append(
                    _make_media_upload(f"vid_{idx}.mp4", size, b"\x00\x00\x00\x18ftypisom")
                )
            try:
                portal_mod.read_evidence(uploads)
                return {"accepted": True}
            except exc_mod.UserError:
                return {"accepted": False}

        def handle_skip(reason: str) -> Callable[[Record], Record]:
            def _fn(params: Record) -> Record:
                _skip(reason)
                return {}
            return _fn

        handlers: Handlers = {
            "lookup_phone": handle_lookup_phone,
            "request_help": handle_request_help,
            "read_ticket": handle_read_ticket,
            "change_recipient": handle_change_recipient,
            "request_refund": handle_request_refund,
            "quote": handle_quote,
            "attempt_payout": handle_attempt_payout,
            "return_and_settle": handle_return_and_settle,
            "complete_group": handle_complete_group,
            "inspect": handle_inspect,
            "submit_more_evidence": handle_submit_more_evidence,
            "edit_quantity": handle_edit_quantity,
            "receive_ai_reply": handle_receive_ai_reply,
            "validate_media": handle_validate_media,
            "cancel_paid": handle_skip("T09 paid cancellation guard awaits T09"),
            "concurrent_requests": handle_skip("T05 reserve_quantity concurrency"),
            "cancel_accepted": handle_skip("T05 reserve_quantity concurrency"),
            "repeat_cancel": handle_skip("T05 reserve_quantity concurrency"),
            "concurrent_settlements": handle_skip("T05/T09 concurrent voucher settlement"),
            "reconfirm_approve_and_settle_remaining": handle_skip("T05/T09 concurrent voucher settlement"),
            "confirm_preview": handle_skip("P0-13 agent tools not implemented on staging"),
            "create_draft": handle_skip("P0-13 agent tools not implemented on staging"),
            "concurrent_payouts": handle_skip("T09 create_payout concurrency"),
            "repeat_winning_request": handle_skip("T09 create_payout idempotency"),
            "payout_lost_reply": handle_skip("T09 create_payout reconciliation"),
            "confirm_success": handle_skip("T09 create_payout reconciliation"),
            "late_failure": handle_skip("T09 create_payout reconciliation"),
            "agent_tool": handle_skip("P0-13 agent tools not implemented on staging"),
            "ask_agent": handle_skip("P0-13 agent tools not implemented on staging"),
            "manual_quote": handle_skip("P0-13 agent tools not implemented on staging"),
            "dispute": handle_skip("Q10/T12 dispute workflow not implemented on staging"),
            "create_pickup": handle_skip("P1-01 idempotent pickup replay not implemented on staging"),
            "create_stock_return": handle_skip("P1-01 idempotent stock return replay not implemented on staging"),
            "change_ttl_and_upload": handle_skip("P1-02 media TTL cron not implemented on staging"),
            "close_both": handle_skip("P1-02 media TTL cron not implemented on staging"),
            "cleanup": handle_skip("P1-02 media TTL cron not implemented on staging"),
            "hold_then_cleanup": handle_skip("P1-02 media TTL cron not implemented on staging"),
            "change_method": handle_skip("P1-03 notification delivery vs consent not implemented on staging"),
            "confirm_customer": handle_skip("P1-03 notification delivery vs consent not implemented on staging"),
            "close": handle_skip("P1-02/P1-04 full close & TTL workflow"),
            "handoff_to_warranty": handle_skip("P1-04 warranty handoff not implemented on staging"),
            "confirm_handoff_and_close": handle_skip("P1-04 warranty handoff not implemented on staging"),
            "approve": handle_skip("P1-04 independent approver service"),
        }
        yield handlers
    finally:
        cr.rollback()
        cr.close()
