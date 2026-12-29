from pathlib import Path

from pytest_summary import summarize


def test_skipped_module_is_not_a_pass(tmp_path: Path) -> None:
    report = tmp_path / "report.xml"
    report.write_text(
        '<testsuite><testcase name="tests.test_refund_acceptance"><skipped/></testcase>'
        '<testcase classname="test_refund_samples"/></testsuite>'
    )
    summary = summarize(report)
    assert "Nghiệm thu | 0 | 0 | 0 | 1" in summary
    assert "Kiểm tra khác | 1 | 0 | 0 | 0" in summary
    assert "Chưa chạy nghiệm thu" in summary


def test_failures_and_setup_errors(tmp_path: Path) -> None:
    report = tmp_path / "report.xml"
    report.write_text(
        '<testsuite><testcase classname="test_refund_acceptance"><failure/></testcase>'
        '<testcase classname="test_refund_acceptance"><error/></testcase></testsuite>'
    )
    assert "Nghiệm thu | 0 | 1 | 1 | 0" in summarize(report)
