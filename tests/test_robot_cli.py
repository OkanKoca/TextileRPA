import sys

import pytest

pytest.importorskip("playwright")

from robot.__main__ import main  # noqa: E402


@pytest.mark.parametrize("origin", [
    "https://127.0.0.1:8010",
    "http://example.com:8010",
    "http://10.0.0.5:8010",
    "http://demo@127.0.0.1:8010",
    "http://127.0.0.1:8010/magaza",
    "http://127.0.0.1:8010?no=SIP-1001",
])
def test_robot_refuses_non_local_origin(monkeypatch, capsys, origin):
    monkeypatch.setenv("DEMO_ORIGIN", origin)
    monkeypatch.setattr(sys, "argv", ["robot"])
    with pytest.raises(SystemExit) as stopped:
        main()
    assert stopped.value.code == 2
    assert "Yalnızca yerel simülasyon adresi kullanılabilir." in capsys.readouterr().err
