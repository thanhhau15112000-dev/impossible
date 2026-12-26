import pytest

from refund_agent.services import ValidationError
from refund_agent.services.pos_collection import PosCollection, PosPayment, reconcile_pos_collection


@pytest.mark.parametrize(
    "paid, payments, complete, expected",
    [
        (890_000, (PosPayment(1, 890_000),), True, 890_000),
        (0, (), True, 0),
        (0, (), False, None),
        (890_000, (), True, None),
        (890_000, (PosPayment(1, 890_000, is_deferred=True),), True, 0),
        (890_000, (PosPayment(1, 500_000), PosPayment(2, 390_000)), True, 890_000),
        (890_000, (PosPayment(1, 1_000_000), PosPayment(2, -110_000, is_change=True)), True, 890_000),
        (890_000, (PosPayment(1, 1_000_000), PosPayment(2, -110_000)), True, None),
        (890_000, (PosPayment(1, 445_000), PosPayment(1, 445_000)), True, None),
        (900_000, (PosPayment(1, 900_000),), True, None),
    ],
)
def test_pos_collection(
    paid: int, payments: tuple[PosPayment, ...], complete: bool, expected: int | None
) -> None:
    result = reconcile_pos_collection(
        order_total=890_000, amount_paid=paid, payments=payments, evidence_complete=complete,
    )
    assert result == PosCollection("unknown" if expected is None else "known", expected)


def test_invalid_vnd() -> None:
    with pytest.raises(ValidationError):
        reconcile_pos_collection(
            order_total=1, amount_paid=1, payments=(PosPayment(1, True),), evidence_complete=True,
        )
