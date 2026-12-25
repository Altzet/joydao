import pytest


@pytest.fixture(autouse=True)
def vhod_open(request, monkeypatch):
    """Вход через тест (app/vhod.py) проверяет test_vhod.py. В остальных тестах люди сразу участники."""
    if request.module.__name__.split(".")[-1] not in ("test_vhod", "test_more"):
        from app import vhod
        monkeypatch.setattr(vhod, "on", lambda: False)
