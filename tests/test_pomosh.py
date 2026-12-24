"""«Нужна помощь»: просьбу видят только те, кого попросили; дальше — с разрешения автора; помогли — +3 доски один раз."""
import json
import os

os.environ.setdefault("BOT_TOKEN", "1:test")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import doverie, nunu, pause, pomosh  # noqa: E402
from tests.test_nunu_server import init_data  # noqa: E402

A, O, M, E, X = 1, 2, 3, 4, 5  # Антон просит; Оля и Марина — его друзья; Евген — друг Оли; X — чужой


@pytest.fixture
def g(tmp_path, monkeypatch):
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    monkeypatch.setattr(nunu, "_DAY", {})
    sent = []

    async def note(uid, text, url, **kw):
        sent.append((uid, text, kw))
    monkeypatch.setattr(nunu, "_notify", note)

    def bg(coro):
        try:
            coro.send(None)
        except StopIteration:
            pass
    monkeypatch.setattr(nunu, "_bg", bg)
    c = TestClient(pause.app)
    h = {i: init_data(i, n) for i, n in ((A, "Антон"), (O, "Оля"), (M, "Марина"), (E, "Евген"), (X, "Чужой"))}
    with nunu._db() as db:
        db.executemany("INSERT INTO friends(a, b) VALUES(?, ?)", [(A, O), (A, M), (O, E)])
        db.executemany("INSERT INTO users(tg_id, name) VALUES(?, ?)", [(A, "Антон"), (O, "Оля"), (M, "Марина"), (E, "Евген"), (X, "Чужой")])

    def go(who, path="", body=None):
        r = c.post("/nunu/api/help" + path, json=body, headers=h[who]) if body is not None else c.get("/nunu/api/help" + path, headers=h[who])
        return r
    go.sent, go.world = sent, lambda who: c.get("/nunu/api/world", headers=h[who]).json()
    go.c, go.h = c, h
    return go


def ask(g, to=(O, M), when="today"):
    r = g(A, "", {"text": " Отвезти маме  лекарство ", "when": when, "to": list(to)})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def test_ask_and_help(g):
    assert g(A, "", {"text": "x", "when": "today", "to": [X]}).status_code == 404  # не друг
    assert g(A, "", {"text": "  ", "when": "today", "to": [O]}).status_code == 422
    assert g(A, "", {"text": "x", "when": "today", "to": []}).status_code == 422
    assert not g.sent
    hid = ask(g)
    assert [s[0] for s in g.sent] == [O, M]
    assert g.sent[0][1] == "Антон просит помочь\n\n«Отвезти маме лекарство»\n\nСегодня"
    assert [b[1] for b in g.sent[0][2]["btns"]] == [f"hp:{k}:{hid}" for k in "ykn"] and g.sent[0][2]["rows"]
    assert g(X, f"/{hid}").status_code == 404 and g(X, f"/{hid}/answer", {"ans": "y"}).status_code == 404
    assert g(O, f"/{hid}").json()["name"] == "Антон"
    assert g.world(O)["help"]["asks"][0]["name"] == "Антон" and g.world(A)["help"]["mine"][0]["id"] == hid
    g.sent.clear()

    text, notes = pomosh.button(f"hp:n:{hid}", O, "")  # «сейчас не могу»: автору пока молчим — Марина ещё не ответила
    assert "Причину объяснять не нужно" in text and not notes
    assert g.world(O)["help"]["asks"] == []
    assert g(A, f"/{hid}/say", {"text": "привет", "to": O}).status_code == 403
    r = g(M, f"/{hid}/answer", {"ans": "y"}).json()
    assert r["ans"] == "y" and g.sent[-1][0] == A and "Марина поможет" in g.sent[-1][1] and "tg://user?id=3" in g.sent[-1][1]
    n = len(g.sent)
    g(M, f"/{hid}/answer", {"ans": "y"})
    assert len(g.sent) == n  # повтор автору не пишет
    g(M, f"/{hid}/say", {"text": "Буду к <пяти>"})
    assert g.sent[-1][0] == A and "&lt;пяти&gt;" in g.sent[-1][1]
    g(A, f"/{hid}/say", {"text": "Код 12", "to": M})
    me = {k["id"]: k for k in g(A, f"/{hid}").json()["calls"]}
    assert me[M]["note"] == "Буду к <пяти>" and me[M]["reply"] == "Код 12" and me[O]["ans"] == "n"
    assert g.world(A)["help"]["mine"][0]["yes"] == ["Марина"]

    assert g(M, f"/{hid}/done", {"who": [M]}).status_code == 404  # отмечает только автор
    assert g(A, f"/{hid}/done", {"who": [O]}).status_code == 422  # Оля не откликалась
    assert g(A, f"/{hid}/done", {"who": [M]}).json()["calls"][1]["helped"]
    assert g(A, f"/{hid}/done", {"who": [M]}).status_code == 409
    w = g.world(A)
    assert {f["id"]: f["boards"] for f in w["friends"]} == {M: 3, O: 0} and w["help"] == {"mine": [], "asks": []}
    assert next(f for f in w["friends"] if f["id"] == M)["st"] == [0, 1, 0]  # в паспорте — дело
    with nunu._db() as db:  # доверие — по обычным правилам: отметка автора и принятое дело
        db.execute("UPDATE outcomes SET at='2020-01-01 00:00:00'")
        assert doverie.trust(db, M)["done"] == 1
    g(A, f"/{hid}/thanks", {"text": "Спасибо тебе!"})
    n = len(g.sent)
    assert g.sent[-1][0] == M and "Спасибо тебе!" in g.sent[-1][1]
    g(A, f"/{hid}/thanks", {"text": "ещё"})
    assert len(g.sent) == n and g(M, f"/{hid}").json()["thanks"] == "Спасибо тебе!"
    assert "уже закрыта" in pomosh.button(f"hp:y:{hid}", O, "")[0]


def test_nobody_then_friends_of_friends(g):
    hid = ask(g, to=[O])
    assert g(O, f"/{hid}/pass", {"to": [E]}).status_code == 403  # без разрешения дальше нельзя
    text, notes = pomosh.button(f"hp:k:{hid}", O, "")
    assert "решает" in text and notes[0][0] == A and [b[1][3] for b in notes[0][2]["btns"]] == ["a", "w", "x"]
    assert pomosh.button(f"hp:a:{hid}", X, "")[1] == []  # разрешает только автор
    assert g(O, f"/{hid}").json()["fof"] == 0
    text, notes = pomosh.button(f"hp:a:{hid}", A, "")
    assert [n[0] for n in notes] == [O] and "не называем" in notes[0][1]
    g.sent.clear()
    r = g(O, f"/{hid}/pass", {"to": [E, X, A]}).json()  # чужого и автора молча пропускаем
    assert [k["id"] for k in r["asked"]] == [E] and [s[0] for s in g.sent] == [E]
    assert "Антон" not in g.sent[0][1] and len(g.sent[0][2]["btns"]) == 2
    v = g(E, f"/{hid}").json()
    assert v["name"] is None and v["by"] is None and v["via"] == "Оля" and "Антон" not in json.dumps(g.world(E)["help"], ensure_ascii=False)
    a = g(A, f"/{hid}").json()
    assert a["far"] == 1 and "Евген" not in json.dumps(a, ensure_ascii=False)  # чужое знакомство не раскрываем
    text, notes = pomosh.button(f"hp:y:{hid}", E, "evg")
    assert "Антон" not in text and "Евген поможет" in notes[0][1] and "связывает Оля" in notes[0][1] and "@evg" in notes[0][1]
    g.sent.clear()
    g(A, f"/{hid}/done", {"who": [E]})
    meets = [s for s in g.sent if "знакомит" in s[1]]
    assert {s[0] for s in meets} == {A, E}  # друг друга помог — предлагаем мост, решают оба
    assert g(A, f"/{hid}").json()["calls"][-1]["friend"] is False


def test_nobody_more_off_limits(g):
    hid = ask(g, to=[O])
    _, notes = pomosh.button(f"hp:n:{hid}", O, "")
    assert notes[0][0] == A and "никто не смог" in notes[0][1]
    assert g.world(A)["help"]["mine"][0]["none"]
    g.sent.clear()
    g(A, f"/{hid}/more", {"to": [O, M]})
    assert [s[0] for s in g.sent] == [M]  # Олю второй раз не спрашиваем
    pomosh.button(f"hp:y:{hid}", M, "")
    _, notes = pomosh.button(f"hp:n:{hid}", M, "")  # передумала — автору сразу
    assert "не сможет" in notes[0][1]
    pomosh.button(f"hp:y:{hid}", M, "")
    g.sent.clear()
    assert g(A, f"/{hid}/off", {}).json() == {"ok": True} and [s[0] for s in g.sent] == [M]
    assert g(A, f"/{hid}/more", {"to": [M]}).status_code == 409
    for _ in range(3):
        ask(g, when="week")
    assert g(A, "", {"text": "x", "when": "now", "to": [O]}).status_code == 409
    with nunu._db() as db:  # время вышло: другу уже не показываем, автор ещё видит
        db.execute("UPDATE help_asks SET until=datetime('now', '-1 hour')")
    assert g.world(O)["help"]["asks"] == [] and len(g.world(A)["help"]["mine"]) == 3


def test_report_and_forget(g):
    hid = ask(g, to=[O])
    rep = lambda who: g.c.post("/nunu/api/report", json={"kind": "help", "ref": hid}, headers=g.h[who]).status_code  # noqa: E731
    assert rep(O) == 200 and rep(X) == 404
    with nunu._db() as db:
        for q in nunu.FORGET:
            if "help_" in q:
                db.execute(q, {"u": A})
        assert not db.execute("SELECT 1 FROM help_asks").fetchone() and not db.execute("SELECT 1 FROM help_calls").fetchone()
