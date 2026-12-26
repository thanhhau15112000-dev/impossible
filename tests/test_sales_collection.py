import pytest

from refund_agent.services import ValidationError
from refund_agent.services.sales_collection import SalesCollection, reconcile_sales_collection


@pytest.mark.parametrize(
    "total, outstanding, receipts, complete, expected",
    [
        (6_330_000, 0, ((1, 6_330_000),), True, 6_330_000),
        (890_000, 890_000, (), True, 0),
        (0, 0, (), False, None),
        (890_000, 890_000, (), False, None),
        (890_000, 0, (), True, None),
        (890_000, 90_000, ((1, 300_000), (2, 500_000)), True, 800_000),
        (890_000, 0, ((1, 445_000), (1, 445_000)), True, None),
        (890_000, 0, ((1, 900_000),), True, None),
        (890_000, 0, ((1, 890_000),), False, None),
    ],
)
def test_reconcile_sales_collection(
    total: int, outstanding: int, receipts: tuple[tuple[int, int], ...],
    complete: bool, expected: int | None,
) -> None:
    result = reconcile_sales_collection(
        invoice_total=total, outstanding=outstanding,
        receipts=receipts, evidence_complete=complete,
    )
    assert result == SalesCollection("unknown" if expected is None else "known", expected)


def test_reject_outgoing_amount() -> None:
    with pytest.raises(ValidationError):
        reconcile_sales_collection(
            invoice_total=4_878_000, outstanding=0,
            receipts=((3, 4_878_000), (184, -2_439_000)), evidence_complete=True,
        )
