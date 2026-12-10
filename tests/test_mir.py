"""Мир поселений (app/mir.py): основать, занять поместье, войти в род по ссылке, мосты, яркость на карте."""
import os
from contextlib import closing

os.environ.setdefault("BOT_TOKEN", "1:test")

from fastapi.testclient import TestClient  # noqa: E402

from app import mir, nunu, pause  # noqa: E402
from tests.test_nunu_server import init_data  # noqa: E402


def test_mir_flow(tmp_path, monkeypatch):
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    cl = TestClient(pause.app)
    A, B, Cc, D = (init_data(i, n) for i, n in [(1, "Аня"), (2, "Олег"), (3, "Петя"), (4, "Боря")])

    assert cl.post("/mir/api/new", json={"name": "Долина", "vid": "reka", "lon": 22.7, "lat": 48.4}).status_code == 401
    assert cl.post("/mir/api/new", json={"name": "Долина", "vid": "gory", "lon": 22.7, "lat": 48.4}, headers=A).status_code == 400
    pid = cl.post("/mir/api/new", json={"name": "  Долина  ", "vid": "reka", "lon": 22.7, "lat": 48.4}, headers=A).json()["id"]
    [s] = cl.get("/mir/api/list").json()
    assert s["name"] == "Долина" and s["taken"] == 1 and s["plots"] == 24 and not s["bright"]  # заявка
    assert cl.post("/mir/api/new", json={"name": "Ещё", "vid": "holmy", "lon": 0, "lat": 0}, headers=A).status_code == 400  # уже живёт

    p = cl.get(f"/mir/api/p/{pid}", headers=A).json()
    assert p["mine"]["n"] == 1 and p["mine"]["owner"] == 1 and p["plots"][0]["owner"] == "Аня"
    k = p["mine"]["k"]
    assert "names" in p["plots"][0] and cl.get(f"/mir/api/p/{pid}").json()["plots"][0]["names"] == []  # гость имён не видит

    assert cl.post(f"/mir/api/p/{pid}/take", json={"n": 1}, headers=B).status_code == 403  # занято, без приглашения
    assert cl.post(f"/mir/api/p/{pid}/take", json={"n": 1, "k": k}, headers=B).json()["ok"]  # в род по ссылке
    assert cl.post(f"/mir/api/p/{pid}/take", json={"n": 99}, headers=Cc).status_code == 400
    assert cl.post(f"/mir/api/p/{pid}/take", json={"n": 2}, headers=Cc).json()["ok"]
    assert cl.post(f"/mir/api/p/{pid}/take", json={"n": 3}, headers=D).json()["ok"]
    assert cl.get("/mir/api/list").json()[0]["bright"]  # 3 поместья заняты

    with closing(nunu._db()) as c, c:  # мост Ани и Пети: разные поместья — виден; Аня и Олег в одном роду — нет
        c.executemany("INSERT INTO friends(a, b) VALUES(?, ?)", [(1, 3), (1, 2)])
        c.execute("INSERT INTO deeds(a, b, n) VALUES(1, 3, 4)")
    assert cl.get(f"/mir/api/p/{pid}", headers=Cc).json()["mosty"] == [{"a": 1, "b": 2, "n": 4}]

    assert cl.post("/mir/api/leave", headers=A).json()["ok"]  # хозяин ушёл — хозяином стал Олег
    p = cl.get(f"/mir/api/p/{pid}", headers=B).json()
    assert p["mine"]["owner"] == 1 and p["mine"]["k"] != k
    assert cl.get("/mir").status_code == 200 and cl.get(f"/poselenie?p={pid}").status_code == 200
    assert mir.PLOTS == {"ravnina": 24, "holmy": 25, "reka": 24}
