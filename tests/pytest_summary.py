"""Render pytest JUnit results in the GitHub Actions job summary."""

import sys
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree


def summarize(path: Path) -> str:
    groups: dict[str, Counter[str]] = {
        "Nghiệm thu": Counter(),
        "Kiểm tra khác": Counter(),
    }
    for case in ElementTree.parse(path).iter("testcase"):
        module = case.get("classname") or case.get("name") or ""
        group = "Nghiệm thu" if "test_refund_acceptance" in module else "Kiểm tra khác"
        status = next(
            (tag for tag in ("error", "failure", "skipped") if case.find(tag) is not None),
            "passed",
        )
        groups[group][status] += 1

    lines = [
        "### Kết quả pytest", "",
        "| Nhóm | Đạt | Thất bại | Lỗi | Bỏ qua |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for label, stats in groups.items():
        lines.append(
            f"| {label} | {stats['passed']} | {stats['failure']} | "
            f"{stats['error']} | {stats['skipped']} |"
        )
    stats = groups["Nghiệm thu"]
    if stats.total() == stats["skipped"]:
        lines.extend(["", "Chưa chạy nghiệm thu. Pytest có thể bỏ qua cả mô-đun."])
    return "\n".join(lines)


if __name__ == "__main__":
    print(summarize(Path(sys.argv[1])))
