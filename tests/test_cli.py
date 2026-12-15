import subprocess
import sys

import pytest


@pytest.mark.parametrize("args", [[], ["--help"]])
def test_cli_shows_help(args: list[str]) -> None:
    result = subprocess.run(
        [sys.executable, "-X", "utf8", "-m", "impossible", *args],
        capture_output=True,
        encoding="utf-8",
        check=True,
    )

    assert "python -m impossible" in result.stdout
    assert "--help" in result.stdout


def test_cli_rejects_unknown_argument() -> None:
    result = subprocess.run(
        [sys.executable, "-X", "utf8", "-m", "impossible", "--unknown"],
        capture_output=True,
        encoding="utf-8",
        check=False,
    )

    assert result.returncode == 2
    assert "--unknown" in result.stderr
