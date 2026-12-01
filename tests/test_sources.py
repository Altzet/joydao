"""Метки источника: открытия дверей считаются без людей, первая метка вошедшего — одна, «вернулся» — 2 разных дня."""
import os

os.environ.setdefault("BOT_TOKEN", "1:test")

from fastapi.testclient import TestClient  # noqa: E402

from app import config, nunu, nunu_admin, pause  # noqa: E402
from tests.test_nunu_server import init_data  # noqa: E402

K = {"X-Admin-Key": "k" * 20}


def test_sources(tmp_path, monkeypatch):
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    monkeypatch.setattr(config, "NUNU_ADMIN_KEY", "k" * 20)
    nunu_admin._fails.clear()
    c = TestClient(pause.app)
    for _ in range(3):
        assert c.post("/nunu/api/hit", json={"src": "chat1", "door": "ugadai"}).json() == {"ok": True}
    assert c.post("/nunu/api/hit", json={"src": "Bad tag!", "door": "ugadai"}).status_code == 422
    assert c.post("/nunu/api/hit", json={"src": "chat1", "door": "nowhere"}).status_code == 422

    anna, bob = init_data(1, "Аня"), init_data(2, "Боря")
    c.get("/nunu/api/state", headers=anna | {"X-Src": "chat1:ugadai"})
    c.get("/nunu/api/state", headers=anna | {"X-Src": "other:sad"})  # первая метка не меняется
    c.get("/nunu/api/state", headers=bob | {"X-Src": "chat1:ugadai"})
    with nunu._db() as db:  # Аня заходила и вчера
        db.execute("INSERT INTO visit_days(tg_id, day) VALUES(1, date('now','-1 day'))")
    rows = c.get("/nunu/admin/api/stats", headers=K).json()["sources"]
    assert rows == [{"src": "chat1", "door": "ugadai", "opened": 3, "came": 2, "back": 1}]
