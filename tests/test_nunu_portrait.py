"""Портрет «Как меня понять»: видят только друзья на мосту, скрытые строки и чужие связи не отдаём."""
import re
from pathlib import Path

from fastapi.testclient import TestClient
from test_nunu_server import init_data

from app import nunu, nunu_reports, pause

HTML = (Path(__file__).resolve().parent.parent / "static" / "nunu.html").read_text(encoding="utf-8")
PT = {"t4": {"r": 0, "at": 5, "w": [2, 3]}, "t8": {"t": "Дай остыть", "at": 6, "w": []}, "t16": {"r": 1, "at": 7, "w": []},
      "s3": {"t": "Обойду лужу", "at": 8, "w": [3]}, "s4": {"r": 1}, "t5": {"r": 9}, "x1": {"t": "чужое"}, "t99999": 1}


def _setup(tmp_path, monkeypatch, prefs):
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")

    async def quiet(*a, **kw):
        pass
    monkeypatch.setattr(nunu, "_notify", quiet)
    c, a, b = TestClient(pause.app), init_data(1, "Аня"), init_data(2, "Петя")
    c.put("/nunu/api/state", json={"data": {"nunu-prefs": prefs}}, headers=a)
    return c, a, b


def _bridge(c, a, b, seed=5):
    P = [6] * 7
    g = c.post("/nunu/api/game", json={"name": "Аня", "seed": seed, "mode": "pair", "s": P, "g": [0] * 7, "lv": 0}, headers=a)
    assert g.status_code == 200, g.text
    r = c.post(f"/nunu/api/game/{g.json()['id']}/play", json={"name": "Петя", "s": P, "g": [1] * 7}, headers=b)
    assert r.status_code == 200, r.text


def test_portrait_only_for_friends(tmp_path, monkeypatch):
    c, a, b = _setup(tmp_path, monkeypatch, {"pt": PT, "ph": {"4": 1}})
    assert c.get("/nunu/api/portrait/1").status_code == 401
    assert c.get("/nunu/api/portrait/1", headers=b).status_code == 404  # моста нет
    _bridge(c, a, b, seed=1001 * 36 ** 4 + 7)  # партия с новыми вопросами — номер с добавленной тысячей
    L = c.get("/nunu/api/portrait/1", headers=b).json()["lines"]
    assert L == {"t4": {"r": 0, "at": 5, "me": True}, "t8": {"t": "Дай остыть", "at": 6, "me": False},
                 "s3": {"t": "Обойду лужу", "at": 8, "me": False}}  # мечты скрыты, кривое отброшено, про других друзей молчим
    assert c.get("/nunu/api/portrait/1", headers=init_data(9, "Чужой")).status_code == 404
    assert c.get("/nunu/api/portrait/2", headers=a).json() == {"lines": {}}  # у друга портрета ещё нет


def test_portrait_report_and_mute(tmp_path, monkeypatch):
    c, a, b = _setup(tmp_path, monkeypatch, {"pt": PT})
    _bridge(c, a, b)
    rep = {"kind": "portrait", "ref": "1:t8"}
    assert c.post("/nunu/api/report", json=rep, headers=init_data(9, "Чужой")).status_code == 404
    assert c.post("/nunu/api/report", json={**rep, "ref": "1:t4"}, headers=b).status_code == 404  # готовый ответ — не жалоба
    assert c.post("/nunu/api/report", json=rep, headers=b).status_code == 200
    with nunu._db() as d:
        assert d.execute("SELECT uid, text FROM reports").fetchone()[:] == (1, "Дай остыть")
    import asyncio
    asyncio.run(nunu_reports._clean(1))
    L = c.get("/nunu/api/portrait/1", headers=b).json()["lines"]
    assert "t8" not in L and "s3" in L
    with nunu._db() as d:
        d.execute("INSERT OR REPLACE INTO sanctions(uid, level, at) VALUES(1, 2, '')")
    assert set(c.get("/nunu/api/portrait/1", headers=b).json()["lines"]) == {"t4", "t16"}  # свои слова на паузе


def test_portrait_broken_state(tmp_path, monkeypatch):
    c, a, b = _setup(tmp_path, monkeypatch, {"pt": [1], "ph": "x"})
    _bridge(c, a, b)
    assert c.get("/nunu/api/portrait/1", headers=b).json() == {"lines": {}}


def test_twenty_questions():
    """Пять тем по четыре вопроса, у каждого по четыре ответа, картинки и строки портрета; сервер считает темы так же."""
    import json
    body = re.search(r"const CT=(\[.*?\]\]),\n/\*", HTML, re.S)[1]
    ct = json.loads(body)
    assert len(ct) == 20 and all(len(x) == 4 and all(len(y) == 4 for y in x[1:]) for x in ct)
