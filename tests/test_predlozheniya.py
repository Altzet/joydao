"""Предложения сообщества (app/predlozheniya.py): предложить, ответить, шаги, имена, жалоба, удаление данных, переводы."""
import os
from contextlib import closing

os.environ.setdefault("BOT_TOKEN", "1:test")

from fastapi.testclient import TestClient  # noqa: E402

from app import admin_more, nunu, pause, predlozheniya, vhod  # noqa: E402
from tests.test_i18n_web import ROOT, _dict, _phrases  # noqa: E402
from tests.test_nunu_server import init_data  # noqa: E402

API = "/predlozheniya/api"


def test_flow(tmp_path, monkeypatch):
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    sent = []

    async def quiet(uid, *a, **kw):
        sent.append(uid)
    monkeypatch.setattr(nunu, "_notify", quiet)
    monkeypatch.setattr(vhod, "on", lambda: False)
    monkeypatch.setattr(predlozheniya, "_boss", lambda uid: uid == 7)
    c = TestClient(pause.app)
    A, B, H = init_data(1, "Аня"), init_data(2, "Олег"), init_data(7, "Хозяин")
    lst = lambda h=None: c.get(API + "/list", headers=h or {}).json()  # noqa: E731
    post = lambda p, d, h=None: c.post(API + p, json=d, headers=h or {})  # noqa: E731

    assert [p["seed"] for p in lst()["list"]] == [True] * 3
    assert post("/new", {"title": "Календарь", "who": "Садоводам"}).status_code == 401
    assert post("/new", {"title": " ", "who": "x"}, A).status_code == 400
    pid = post("/new", {"title": "Календарь", "who": "Садоводам"}, A).json()["id"]
    assert post(f"/{pid}/answer", {"kind": "yes"}, A).status_code == 400  # на своё не отвечают
    assert post(f"/{pid}/answer", {"kind": "doubt"}, B).status_code == 400  # сомнение — со словами
    assert post(f"/{pid}/answer", {"kind": "yes"}, B).json()["ok"]
    assert post(f"/{pid}/answer", {"kind": "doubt", "text": "Климат разный"}, B).json()["ok"]  # поменял ответ
    assert sent == [1]  # автору — один раз
    p = lst(B)["list"][0]
    assert p["n"] == {"yes": 0, "add": 0, "doubt": 1} and p["me"] == "doubt" and p["name"] == "Аня"
    g = lst()["list"][0]  # гость видит слова без имён и номеров
    assert g["words"] == [{"kind": "doubt", "text": "Климат разный", "name": "", "own": False}] and g["name"] == ""

    assert post(f"/{pid}/status", {"status": "council"}, A).status_code == 403
    assert post(f"/{pid}/status", {"status": "later", "note": "Ждём весны"}, H).json()["ok"]
    assert lst()["list"][0]["note"] == "Ждём весны" and sent == [1, 1]
    assert post(f"/{pid}/answer", {"kind": "yes"}, B).status_code == 409
    assert post(f"/{pid}/delete", {}, B).status_code == 403
    for i in range(3):
        assert post("/new", {"title": f"Ещё {i}", "who": "x"}, A).status_code == 200
    assert post("/new", {"title": "Четвёртое", "who": "x"}, A).status_code == 400

    r = lambda ref, h: c.post("/nunu/api/report", json={"kind": "predl", "ref": ref, "why": "Другое"}, headers=h).status_code  # noqa: E731
    assert r(str(pid), B) == 200 and r(f"{pid}:2", A) == 200 and r("1", B) == 404 and r("999", B) == 404
    assert c.post("/nunu/api/forget", json={"sure": "удалить"}, headers=A).json()["ok"]
    assert len(lst()["list"]) == 3
    with closing(nunu._db()) as d:
        assert d.execute("SELECT COUNT(*) FROM predl_ans").fetchone()[0] == 0
    for p in lst()["list"]:
        assert post(f"/{p['id']}/delete", {}, H).json()["ok"]
    assert lst()["list"] == []  # убранные хозяином первые предложения не возвращаются


def test_only_members_write(tmp_path, monkeypatch):
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    monkeypatch.setattr(vhod, "on", lambda: True)
    r = TestClient(pause.app).post(API + "/new", json={"title": "x", "who": "x"}, headers=init_data(5, "Гость"))
    assert r.status_code == 403 and r.headers["X-Vhod"]
    with closing(predlozheniya._db()) as c:  # вошёл через Telegram, но ещё не принят: имён не видит
        vhod.admit(c, 6, "test")
        with c:
            pid = c.execute("INSERT INTO predl(by, title, who) VALUES(6, 'Сад', 'Всем')").lastrowid
            c.execute("INSERT INTO predl_ans(pid, uid, kind, text) VALUES(?, 6, 'add', 'слово')", (pid,))
    see = lambda uid: TestClient(pause.app).get(API + "/list", headers=init_data(uid, "Кто-то")).json()["list"][0]  # noqa: E731
    assert see(5)["name"] == "" and see(5)["words"][0]["name"] == "" and "uid" not in see(5)["words"][0]
    assert see(6)["name"] and see(6)["words"][0]["uid"] == 6


def test_boss(monkeypatch):
    monkeypatch.setattr(admin_more, "get", lambda k: {"uid": 0})
    monkeypatch.setattr(predlozheniya.config, "ADMIN_CHAT_ID", "")
    assert not predlozheniya._boss(0) and not predlozheniya._boss(None) and not predlozheniya._boss(5)


def test_page_and_entries(tmp_path, monkeypatch):
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    c = TestClient(pause.app)
    t = c.get("/predlozheniya").text
    assert "Дом для вашего сообщества" in t and "%HEADER" not in t and "%BOT%" not in t
    assert "A house for your community" in c.get("/en/predlozheniya").text and "Дім для вашої спільноти" in c.get("/uk/predlozheniya").text
    for f in ("nunu.html", "mir.html", "more/index.html"):  # три входа
        assert "/predlozheniya" in (ROOT / "static" / f).read_text("utf-8"), f
    assert "/predlozheniya</loc>" in c.get("/sitemap.xml").text


def test_translated():
    d = _dict("en")
    ph = _phrases((ROOT / "static" / "predlozheniya.html").read_text("utf-8")) | {x for s in predlozheniya.SEED for x in s[:4] if x}
    assert not sorted(p for p in ph if p not in d)
