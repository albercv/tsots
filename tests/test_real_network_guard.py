"""Los tests `lenta` publican con la cuenta real del usuario: seleccionarlos con
`-m` no basta, hace falta además TSOTS_REAL_NETWORK_TESTS=1."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from tests import conftest


def fake_item(*markers):
    return SimpleNamespace(
        get_closest_marker=lambda name: name if name in markers else None
    )


@pytest.mark.parametrize("value", [None, "", "0", "false"])
def test_lenta_se_salta_sin_permiso_explicito(monkeypatch, value):
    if value is None:
        monkeypatch.delenv(conftest.REAL_NETWORK_ENV, raising=False)
    else:
        monkeypatch.setenv(conftest.REAL_NETWORK_ENV, value)
    with pytest.raises(pytest.skip.Exception, match=conftest.REAL_NETWORK_ENV):
        conftest.pytest_runtest_setup(fake_item("lenta"))


def test_lenta_corre_con_la_variable(monkeypatch):
    monkeypatch.setenv(conftest.REAL_NETWORK_ENV, "1")
    conftest.pytest_runtest_setup(fake_item("lenta"))


def test_los_demas_tests_no_necesitan_la_variable(monkeypatch):
    monkeypatch.delenv(conftest.REAL_NETWORK_ENV, raising=False)
    conftest.pytest_runtest_setup(fake_item())
    conftest.pytest_runtest_setup(fake_item("slow"))
