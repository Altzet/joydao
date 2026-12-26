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


def test_tablo_needs(tmp_path, monkeypatch):
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    sent = []

    async def quiet(*a, **kw):
        sent.append(a)
    monkeypatch.setattr(nunu, "_notify", quiet)
    cl = TestClient(pause.app)
    A, B, G = (init_data(i, n) for i, n in [(1, "Аня"), (2, "Олег"), (9, "Гость")])
    pid = cl.post("/mir/api/new", json={"name": "Долина", "vid": "holmy", "lon": 1, "lat": 1}, headers=A).json()["id"]
    cl.post(f"/mir/api/p/{pid}/take", json={"n": 2}, headers=B)

    t = cl.get(f"/mir/api/p/{pid}/tablo").json()
    bar = {b["res"]: b for b in t["bars"]}
    assert t["people"] == 2 and bar["energy"]["need"] == 8 and bar["energy"]["model"] and bar["food"]["need"] == 20
    assert cl.post(f"/mir/api/p/{pid}/need", json={"res": "ruki", "text": "Полив теплиц", "qty": 6}, headers=G).status_code == 403
    nid = cl.post(f"/mir/api/p/{pid}/need", json={"res": "ruki", "text": "  Полив   теплиц ", "qty": 6}, headers=A).json()["id"]
    assert cl.post(f"/mir/api/p/{pid}/mark", json={"res": "ruki", "val": 4}, headers=B).json()["ok"]
    assert cl.post(f"/mir/api/p/{pid}/mark", json={"res": "umeniya", "note": "столярка"}, headers=B).json()["ok"]
    t = cl.get(f"/mir/api/p/{pid}/tablo", headers=G).json()
    bar = {b["res"]: b for b in t["bars"]}
    assert bar["ruki"]["have"] == 4 and bar["ruki"]["need"] == 6 and bar["umeniya"]["have"] == 1 and t["skills"] == "столярка"
    assert t["needs"][0]["text"] == "Полив теплиц" and t["needs"][0]["by"] == "Аня" and not t["resident"]

    assert cl.post(f"/mir/api/need/{nid}/otklik", json={"kind": "do"}, headers=A).status_code == 404  # своя нужда
    assert cl.post(f"/mir/api/need/{nid}/otklik", json={"kind": "do"}, headers=G).json()["ok"]  # гость тоже может
    assert cl.post(f"/mir/api/need/{nid}/otklik", json={"kind": "do"}, headers=G).json()["again"]
    with closing(nunu._db()) as c:  # отклик — общее дело: в саду гостя и приглашение автору
        assert c.execute("SELECT to_id FROM deed_calls").fetchone()[0] == 1
        assert c.execute("SELECT tg_id FROM inbox").fetchone()[0] == 9
    assert sent and sent[0][0] == 1
    assert cl.get(f"/mir/api/p/{pid}/tablo", headers=G).json()["needs"][0]["me"] == "do"
    assert cl.post(f"/mir/api/need/{nid}/close", headers=B).status_code == 404
    assert cl.post(f"/mir/api/need/{nid}/close", headers=A).json()["ok"]
    assert cl.get(f"/mir/api/p/{pid}/tablo").json()["needs"] == []


def test_rename(tmp_path, monkeypatch):
    """Название и слово места меняет любой житель, видно, чья правка; прежние названия сохраняются."""
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    cl = TestClient(pause.app)
    A, B, G = (init_data(i, n) for i, n in [(1, "Аня"), (2, "Олег"), (9, "Гость")])
    pid = cl.post("/mir/api/new", json={"name": "Долина", "vid": "reka", "lon": 1, "lat": 1, "slovo": "экодеревня"}, headers=A).json()["id"]
    assert cl.get("/mir/api/list").json()[0]["slovo"] == "Экодеревня"
    url = f"/mir/api/p/{pid}/imya"
    assert cl.post(url, json={"name": "Х"}).status_code == 401
    assert cl.post(url, json={"name": "Х"}, headers=G).status_code == 403  # гость
    assert cl.post(url, json={"name": "  "}, headers=A).status_code == 400
    assert cl.post("/mir/api/p/999/imya", json={"name": "Х"}, headers=A).status_code == 404
    cl.post(f"/mir/api/p/{pid}/take", json={"n": 2}, headers=B)
    assert cl.post(url, json={"name": " Тихий  берег ", "slovo": "община"}, headers=B).json() == {"name": "Тихий берег", "slovo": "Община"}
    p = cl.get(f"/mir/api/p/{pid}", headers=A).json()
    assert (p["name"], p["slovo"], p["edit"]["by"]) == ("Тихий берег", "Община", "Олег")
    assert "edit" not in cl.get(f"/mir/api/p/{pid}").json()  # без входа имён не видно
    assert cl.post(url, json={"name": "Долина"}, headers=A).json()["slovo"] == "Поселение"  # слово по умолчанию
    s = cl.get("/mir/api/list").json()[0]
    assert (s["name"], s["slovo"]) == ("Долина", "Поселение")
    with closing(nunu._db()) as c, c:
        assert c.execute("SELECT COUNT(*) FROM imena WHERE posel=?", (pid,)).fetchone()[0] == 3
        c.execute("DELETE FROM imena")  # поселение, основанное до 26.12
    assert cl.get(f"/mir/api/p/{pid}", headers=A).json()["slovo"] == "Поселение" and cl.get("/mir/api/list").json()[0]["slovo"] == "Поселение"
