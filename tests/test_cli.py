"""Check argument rejection in-process. CI runs --help from the installed wheel."""

import sys

import pytest

from impossible.__main__ import main


def test_cli_rejects_unknown_argument(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "argv", ["impossible", "--unknown"])
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 2
