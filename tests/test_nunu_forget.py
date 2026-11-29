"""«Удалить мои данные»: стирается всё о человеке, чужое остаётся."""
import os
from contextlib import closing

os.environ.setdefault("BOT_TOKEN", "1:test")

from fastapi.testclient import TestClient  # noqa: E402

from app import db, nunu, obmen, pause  # noqa: E402
from tests.test_nunu_server import init_data  # noqa: E402


def test_forget(tmp_path, monkeypatch):
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t.db")
    c, me, fr = TestClient(pause.app), init_data(1, "Антон"), init_data(2, "Евген")
    c.put("/nunu/api/state", json={"data": {"seeds": [1]}}, headers=me)
    c.put("/nunu/api/state", json={"data": {"seeds": [2]}}, headers=fr)
    with closing(nunu._db()) as d, d:
        d.executescript(obmen.SCHEMA)
        d.execute("INSERT INTO friends(a, b) VALUES(1, 2)")
        d.execute("INSERT INTO offers(owner, kind, type, title, how, circle) VALUES(1,'give','food','Яблоки','gift','all')")
        d.execute("INSERT INTO offers(owner, kind, type, title, how, circle) VALUES(2,'give','food','Груши','gift','all')")
        d.execute("INSERT INTO offer_replies(offer, by) VALUES(2, 1)")
        d.execute("INSERT INTO sanctions(uid, level) VALUES(1, 1)")

    assert c.post("/nunu/api/forget", json={"sure": "да"}, headers=me).status_code == 400  # без слова — ничего
    assert c.post("/nunu/api/forget", json={"sure": " Удалить "}, headers=me).json() == {"ok": True}

    assert c.get("/nunu/api/state", headers=me).json()["data"] is None
    assert c.get("/nunu/api/state", headers=fr).json()["data"] == {"seeds": [2]}
    with closing(nunu._db()) as d:
        one = lambda q: d.execute(q).fetchone()[0]  # noqa: E731
        assert one("SELECT COUNT(*) FROM friends") == 0  # мост исчез и у друга
        assert one("SELECT group_concat(title) FROM offers") == "Груши"
        assert one("SELECT COUNT(*) FROM offer_replies") == 0
        assert one("SELECT COUNT(*) FROM sanctions") == 1  # ограничение за нарушения остаётся
