"""«Ну-ну» на сервере: вход по initData, игра по ссылке, чужие ответы скрыты до своего хода."""
import asyncio
import hashlib
import hmac
import json
import os
import time
from urllib.parse import urlencode

os.environ.setdefault("BOT_TOKEN", "1:test")

import pytest  # noqa: E402
from fastapi import HTTPException  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import config, nunu, pause  # noqa: E402


def init_data(uid, name, ago=0):
    d = {"auth_date": str(int(time.time()) - ago), "user": json.dumps({"id": uid, "first_name": name})}
    dcs = "\n".join(f"{k}={v}" for k, v in sorted(d.items()))
    key = hmac.new(b"WebAppData", config.BOT_TOKEN.encode(), hashlib.sha256).digest()
    d["hash"] = hmac.new(key, dcs.encode(), hashlib.sha256).hexdigest()
    return {"X-Init-Data": urlencode(d)}


def test_game_by_link(tmp_path, monkeypatch):
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")

    async def quiet(*a, **kw):
        quiet.sent = a
    monkeypatch.setattr(nunu, "_notify", quiet)
    c, anton, evgen = TestClient(pause.app), init_data(1, "Антон"), init_data(2, "Евген")

    assert c.get("/nunu/api/state").status_code == 401  # без Telegram не пускаем
    assert c.get("/nunu/api/state", headers=init_data(1, "Антон", ago=8 * 86400)).status_code == 401  # подпись старше недели
    assert c.put("/nunu/api/state", json={"data": {"seeds": [1]}}, headers=anton).status_code == 200
    assert c.get("/nunu/api/state", headers=anton).json() == {"data": {"seeds": [1]}, "rev": 1, "name": "Антон", "inbox": []}

    g = c.post("/nunu/api/game", json={"name": "Антон", "seed": 5, "mode": "duo", "s": [0] * 10, "g": [1] * 10},
               headers=anton).json()
    assert g["link"].endswith("startapp=" + g["id"])
    v = c.get(f"/nunu/api/game/{g['id']}", headers=evgen).json()
    assert v["seed"] == 5 and "s" not in v  # до своего хода ответы Антона не видны

    v = c.post(f"/nunu/api/game/{g['id']}/play", json={"name": "Евген", "s": [2] * 10, "g": [0] * 10},
               headers=evgen).json()
    assert v["s"] == [0] * 10 and quiet.sent[0] == 1  # Евген видит Антона, Антону ушло сообщение
    assert quiet.sent[2].endswith(f"startapp={g['id']}_2")  # ссылка сразу на мост с Евгеном
    own = c.get(f"/nunu/api/game/{g['id']}", headers=anton).json()
    assert own["plays"] == [{"id": 2, "name": "Евген", "s": [2] * 10, "g": [0] * 10, "guess": None, "mark": None, "gn": ""}]
    assert c.post(f"/nunu/api/game/{g['id']}/play", json={"name": "Я", "s": [0] * 10, "g": [0] * 10},
                  headers=anton).status_code == 409
    assert c.post("/nunu/api/game", json={"name": "А", "seed": 5, "mode": "duo", "s": [9] * 10},
                  headers=anton).status_code == 422


def test_world_map(tmp_path, monkeypatch):
    """Карта: партия другу с карты → у него «твой ход», после ответа мост копится по аккаунтам."""
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")

    async def quiet(*a, **kw):
        quiet.sent = a
    monkeypatch.setattr(nunu, "_notify", quiet)
    c, anton, evgen = TestClient(pause.app), init_data(1, "Антон"), init_data(2, "Евген")
    c.put("/nunu/api/state", json={"data": {"nunu-seeds": [{"z": 0, "life": {"same": True}}, {"z": 0}, {"z": 2},
                                                           {"z": 2, "life": {"same": False}}, {"z": -1}]}}, headers=evgen)
    stranger = c.post("/nunu/api/game", json={"name": "Антон", "seed": 7, "mode": "duo", "s": [0] * 10, "g": [1] * 10,
                                              "to": 2}, headers=anton).json()
    assert not hasattr(quiet, "sent") and c.get("/nunu/api/world", headers=evgen).json()["friends"] == []  # не друг: to не действует
    with nunu._db() as db:  # мост (приглашение) — теперь друзья
        db.execute("DELETE FROM games WHERE id=?", (stranger["id"],))
        db.execute("INSERT INTO friends(a, b) VALUES(1, 2)")
    g = c.post("/nunu/api/game", json={"name": "Антон", "seed": 7, "mode": "duo", "s": [0] * 10, "g": [1] * 10,
                                       "to": 2}, headers=anton).json()
    assert quiet.sent[0] == 2  # Евгену сразу сообщение
    w = c.get("/nunu/api/world", headers=evgen).json()
    assert {k: v for k, v in w["friends"][0].items() if k not in ("trust", "st", "ob", "isl")} == {"id": 1, "name": "Антон", "boards": 0, "turn": "me", "gid": g["id"],
                                    "last": None, "mark": None, "island": [0, 0, 0], "bloom": [0, 0, 0], "gn": "", "net": []}
    c.post(f"/nunu/api/game/{g['id']}/play", json={"name": "Евген", "s": [2] * 10, "g": [0] * 10}, headers=evgen)
    assert c.post(f"/nunu/api/game/{g['id']}/boards", json={"friend": 1, "n": 5.5}, headers=evgen).json()["total"] == 5.5
    r = c.post(f"/nunu/api/game/{g['id']}/boards", json={"friend": 2, "n": 9}, headers=anton)
    assert r.json()["total"] == 5.5  # второе не пишется, и партия не считается дважды
    c.post("/nunu/api/friend/2/deed", headers=anton)
    f = c.get("/nunu/api/world", headers=anton).json()["friends"][0]
    assert (f["name"], f["boards"], f["turn"], f["last"], f["island"], f["bloom"]) == ("Евген", 8.5, None, g["id"], [2, 0, 2], [1, 0, 0])


def test_two_answers(tmp_path, monkeypatch):
    """В «Кто я, по-твоему?» можно два образа; повтор и третий — нельзя."""
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    c, anton = TestClient(pause.app), init_data(1, "Антон")
    s = [[0, 2], 1] + [3] * 8
    ok = c.post("/nunu/api/game", json={"name": "А", "seed": 1, "mode": "duo", "s": s, "g": s}, headers=anton)
    assert ok.status_code == 200
    assert c.get(f"/nunu/api/game/{ok.json()['id']}", headers=anton).json()["s"][0] == [0, 2]
    for bad in ([1, 1], [0, 1, 2], [6, 0]):
        r = c.post("/nunu/api/game", json={"name": "А", "seed": 1, "mode": "duo", "s": [bad] + [0] * 9, "g": s},
                   headers=anton)
        assert r.status_code == 422


def test_invite_first(tmp_path, monkeypatch):
    """Позвать: друг сначала приходит на карту (мост без досок), позвавшему — сообщение."""
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")

    async def quiet(*a, **kw):
        quiet.sent = a
    monkeypatch.setattr(nunu, "_notify", quiet)
    c, anton, evgen = TestClient(pause.app), init_data(1, "Антон"), init_data(2, "Евген")
    i = c.post("/nunu/api/invite", headers=anton).json()
    assert i["link"].endswith("startapp=" + i["id"]) and i["id"].startswith("i")
    assert c.post(f"/nunu/api/invite/{i['id']}/accept", headers=anton).json() == {"friend": None}
    assert c.post(f"/nunu/api/invite/{i['id']}/accept", headers=evgen).json() == {"friend": {"id": 1, "name": "Антон", "gn": ""}}
    assert quiet.sent[0] == 1
    f = c.get("/nunu/api/world", headers=anton).json()["friends"]
    assert [(x["name"], x["boards"], x["last"]) for x in f] == [("Евген", 0, None)]
    g = c.post("/nunu/api/invite?plot=1", headers=anton).json()["id"]  # «В гости»: хвост p — клиент открывает участок
    assert g.endswith("p") and c.post(f"/nunu/api/invite/{g}/accept", headers=evgen).json()["friend"]["id"] == 1
    assert c.get("/nunu/api/visit/1", headers=evgen).status_code == 200


def test_own_story(tmp_path, monkeypatch):
    """Своя ситуация: друг угадывает своими словами, ответ автора виден только после догадки,
    отметка «понял» — доска мосту, отметить можно один раз."""
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")

    async def quiet(*a, **kw):
        quiet.sent = a
    monkeypatch.setattr(nunu, "_notify", quiet)
    c, anton, evgen = TestClient(pause.app), init_data(1, "Антон"), init_data(2, "Евген")
    story = {"q": "Сосед просит дрель, прошлую вернул сломанной", "a": "Дал, но до вечера", "real": True}
    g = c.post("/nunu/api/game", json={"name": "Антон", "seed": 3, "mode": "duo", "s": [0] * 10, "g": [0] * 10,
                                       "to": 2, "story": story}, headers=anton).json()
    v = c.get(f"/nunu/api/game/{g['id']}", headers=evgen).json()
    assert v["story"] == {"q": story["q"], "real": True, "only": False}  # ответа автора ещё не видно
    v = c.post(f"/nunu/api/game/{g['id']}/play", json={"name": "Евген", "s": [1] * 10, "g": [0] * 10,
                                                        "guess": "Дал бы, куда деваться"}, headers=evgen).json()
    assert v["story"]["a"] == "Дал, но до вечера" and v["my"]["guess"] == "Дал бы, куда деваться"
    assert "ответил в JoyDAO на твою ситуацию" in quiet.sent[1]
    w = c.get("/nunu/api/world", headers=anton).json()["friends"][0]
    assert w["mark"] == g["id"]
    assert c.post(f"/nunu/api/game/{g['id']}/mark", json={"player": 2, "mark": 2}, headers=evgen).status_code == 404
    assert c.post(f"/nunu/api/game/{g['id']}/mark", json={"player": 2, "mark": 2}, headers=anton).json() == {"ok": True}
    assert c.post(f"/nunu/api/game/{g['id']}/mark", json={"player": 2, "mark": 0}, headers=anton).json() == {"ok": False}
    w = c.get("/nunu/api/world", headers=anton).json()["friends"][0]
    assert (w["mark"], w["boards"]) == (None, 1.0)
    assert c.get(f"/nunu/api/game/{g['id']}", headers=evgen).json()["my"]["mark"] == 2


def test_bottle(tmp_path, monkeypatch):
    """Бутылка: ловит незнакомец, на карте его нет, пока оба не захотели мост; жалоба прячет бутылку."""
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    sent = []

    async def quiet(*a, **kw):
        sent.append(a)
    monkeypatch.setattr(nunu, "_notify", quiet)
    c, anton, olya, boris = TestClient(pause.app), init_data(1, "Антон"), init_data(5, "Оля"), init_data(6, "Боря")
    assert c.post("/nunu/api/game", json={"name": "А", "seed": 1, "mode": "duo", "s": [0] * 10, "g": [0] * 10,
                                          "bottle": True}, headers=anton).status_code == 422
    g = c.post("/nunu/api/game", json={"name": "Антон", "seed": 9, "mode": "hero", "s": [1] * 10, "bottle": True},
               headers=anton).json()
    assert c.get("/nunu/api/bottle", headers=anton).json() == {"gid": None}  # свою не ловим
    assert c.get("/nunu/api/bottle", headers=olya).json() == {"gid": g["id"]}
    v = c.post(f"/nunu/api/game/{g['id']}/play", json={"name": "Оля", "g": [1] * 10}, headers=olya).json()
    assert v["bottle"] and v["my"]["wish"] == {"me": False, "them": False, "friends": False}
    assert "бутылку выловил Оля" in sent[-1][1]
    assert c.get("/nunu/api/bottle", headers=olya).json() == {"gid": None}  # второй раз ту же — нет
    w = c.get("/nunu/api/world", headers=anton).json()
    assert w["friends"] == [] and w["fog"] == 1  # незнакомка не на карте, только в тумане — числом
    assert c.post(f"/nunu/api/bottle/{g['id']}/wish", json={"other": 1}, headers=olya).json()["friends"] is False
    assert c.get(f"/nunu/api/game/{g['id']}", headers=anton).json()["plays"][0]["wish"]["them"] is True
    assert c.post(f"/nunu/api/bottle/{g['id']}/wish", json={"other": 6}, headers=anton).status_code == 404
    assert c.post(f"/nunu/api/bottle/{g['id']}/wish", json={"other": 5}, headers=anton).json()["friends"] is True
    w = c.get("/nunu/api/world", headers=olya).json()
    assert [f["name"] for f in w["friends"]] == ["Антон"] and w["fog"] == 0
    c.post(f"/nunu/api/bottle/{g['id']}/report", headers=boris)
    assert c.get("/nunu/api/bottle", headers=boris).json() == {"gid": None}


def test_bottles_limit(tmp_path, monkeypatch):
    """Плавают до трёх своих бутылок; место освобождают пять уловов или «Вернуть на берег», улов при этом остаётся."""
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")

    async def quiet(*a, **kw):
        pass
    monkeypatch.setattr(nunu, "_notify", quiet)
    c, anton, olya = TestClient(pause.app), init_data(1, "Антон"), init_data(5, "Оля")
    throw = lambda h=anton: c.post("/nunu/api/game", headers=h, json={"name": "А", "seed": 9, "mode": "hero", "s": [1] * 3, "bottle": True, "lv": 9})  # noqa: E731
    mine = lambda h=anton: c.get("/nunu/api/bottle/mine", headers=h).json()  # noqa: E731
    play = lambda gid, u: c.post(f"/nunu/api/game/{gid}/play", json={"name": "Н", "g": [1] * 3}, headers=init_data(u, "Н"))  # noqa: E731
    assert mine() == {"sea": 0, "max": 3, "cap": 5, "list": []}
    a, b, d = (throw().json()["id"] for _ in range(3))
    assert throw().status_code == 409 and throw(olya).status_code == 200  # предел у каждого свой
    assert c.post("/nunu/api/game", headers=anton, json={"name": "А", "seed": 9, "mode": "hero", "s": [1] * 3}).status_code == 200  # партии друзьям идут
    assert mine()["sea"] == 3 and [x["id"] for x in mine()["list"]] == [d, b, a]
    for u in range(10, 15):
        play(a, u)
    assert mine()["sea"] == 2 and mine()["list"][-1] | {"d": ""} == {"id": a, "d": "", "q": 3, "n": 5, "sea": False}
    assert throw().status_code == 200 and throw().status_code == 409
    play(b, 10)
    assert c.post(f"/nunu/api/bottle/{b}/back", headers=olya).status_code == 404  # чужую вернуть нельзя
    for gid in (b, d):
        assert c.post(f"/nunu/api/bottle/{gid}/back", headers=anton).json() == {"ok": True}
    v = c.get(f"/nunu/api/game/{b}", headers=anton).json()
    assert v["back"] and len(v["plays"]) == 1
    m = mine()
    assert m["sea"] == 1 and b in [x["id"] for x in m["list"]] and d not in [x["id"] for x in m["list"]]  # пустая возвращённая не мешает
    assert throw().status_code == 200


def test_story_only_with_options(tmp_path, monkeypatch):
    """Только своя ситуация с вариантами: верный не виден до ответа, выбор варианта отмечается сам."""
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")

    async def quiet(*a, **kw):
        quiet.sent = a
    monkeypatch.setattr(nunu, "_notify", quiet)
    c, anton, evgen, boris = TestClient(pause.app), init_data(1, "Антон"), init_data(2, "Евген"), init_data(3, "Боря")
    story = {"q": "Сосед просит дрель", "a": "Дал до вечера", "real": True, "o": ["Не дал", "Дал до вечера", ""],
             "only": True}
    g = c.post("/nunu/api/game", json={"name": "Антон", "seed": 3, "mode": "hero", "s": [6] * 10, "story": story},
               headers=anton).json()
    v = c.get(f"/nunu/api/game/{g['id']}", headers=evgen).json()["story"]
    assert v["only"] and sorted(v["c"]) == ["Дал до вечера", "Не дал"] and "a" not in v  # повтор и пустой убраны
    v = c.post(f"/nunu/api/game/{g['id']}/play", json={"name": "Евген", "g": [6] * 10, "guess": "Дал до вечера"},
               headers=evgen).json()
    assert v["my"]["mark"] == 2 and "понял тебя" in quiet.sent[1]
    v = c.post(f"/nunu/api/game/{g['id']}/play", json={"name": "Боря", "g": [6] * 10, "guess": "Не дал"},
               headers=boris).json()
    assert v["my"]["mark"] == 0 and "по-своему" in quiet.sent[1]
    fr = {f["id"]: f["boards"] for f in c.get("/nunu/api/world", headers=anton).json()["friends"]}
    assert fr == {2: 1.0, 3: 0.0}


def test_joint_deed(tmp_path, monkeypatch):
    """Общее дело: другу сообщение и семя в сад; отметили оба — доски один раз."""
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    sent = []

    async def quiet(*a, **kw):
        sent.append(a)
    monkeypatch.setattr(nunu, "_notify", quiet)
    c, anton, evgen, boris = TestClient(pause.app), init_data(1, "Антон"), init_data(2, "Евген"), init_data(3, "Боря")
    g = c.post("/nunu/api/game", json={"name": "Антон", "seed": 3, "mode": "duo", "s": [0] * 10, "g": [0] * 10, "to": 2},
               headers=anton).json()
    c.post("/nunu/api/game", json={"name": "Боря", "seed": 3, "mode": "duo", "s": [0] * 10, "g": [0] * 10, "to": 1},
           headers=boris)  # партия без ответа — ещё не связь
    c.post(f"/nunu/api/game/{g['id']}/play", json={"name": "Евген", "s": [2] * 10, "g": [0] * 10}, headers=evgen)
    plan = {"pid": "abc12345", "text": "Сходим в баню", "due": "2026-11-20", "wx": {"t": 5, "ll": "48.44, 22.72", "pp": "<b>", "x": 1}}
    assert c.post("/nunu/api/friend/3/plan", json=plan, headers=anton).status_code == 404  # не друг
    assert c.post("/nunu/api/friend/2/plan", json=plan, headers=anton).json()["ok"]
    assert "общее дело" in sent[-1][1] and "Сходим в баню" in sent[-1][1]
    inbox = c.get("/nunu/api/state", headers=evgen).json()["inbox"]
    assert inbox[0]["pid"] == "abc12345" and inbox[0]["fid"] == 1 and inbox[0]["due"] == "2026-11-20"
    assert inbox[0]["wx"] == {"t": 5, "ll": "48.44, 22.72", "pp": None}  # тот же заказ погоды у друга, чужое — отброшено
    assert c.get("/nunu/api/state", headers=evgen).json()["inbox"] == []  # отдаётся один раз
    assert nunu.deed_answer("jd:y:abc12345", 3)[1] is None  # Боря не звали
    reply, note = nunu.deed_answer("jd:y:abc12345", 2)  # Евген нажал «Принимаю» — Антону весть
    assert "Антон узнает" in reply and note[0] == 1 and "Евген принял общее дело" in note[1] and "Сходим в баню" in note[1]
    assert nunu.deed_answer("jd:n:abc12345", 2)[1] is None  # передумал — Антону второй раз не пишем
    c.post("/nunu/api/friend/2/deed", json={"pid": "abc12345"}, headers=anton)
    c.post("/nunu/api/friend/1/deed", json={"pid": "abc12345"}, headers=evgen)
    assert c.get("/nunu/api/world", headers=anton).json()["friends"][0]["boards"] == 3.0


def test_reminders(tmp_path, monkeypatch):
    """День дела — одно напоминание; про сад не чаще раза в неделю; выключено — молчим."""
    from datetime import date
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    seeds = [{"r": "Позвоню маме", "d": "2026-11-01", "life": None, "due": "2026-11-11", "pid": "a1"},
             {"r": "x", "d": "2026-11-10", "life": None}]
    with nunu.closing(nunu._db()) as c, c:
        c.execute("INSERT INTO state(tg_id,data) VALUES(1,?)", (json.dumps({"nunu-seeds": seeds}),))
        c.execute("INSERT INTO state(tg_id,data) VALUES(2,?)",
                  (json.dumps({"nunu-seeds": seeds, "nunu-prefs": {"remind": False}}),))
        c.execute("INSERT INTO state(tg_id,data) VALUES(3,?)",
                  (json.dumps({"nunu-seeds": [{"r": "y", "d": "2026-10-01", "life": {"same": 1}}]}),))
        c.execute("INSERT INTO state(tg_id,data) VALUES(4,?)",  # ответ партии без «Это было со мной» — не в саду, поливать нечего
                  (json.dumps({"nunu-seeds": [{"r": "z", "z": 0, "d": "2026-10-01", "life": None}]}),))
    r = nunu.reminders_due(date(2026, 11, 11))
    assert [u for u, _ in r] == [1, 1, 3, 4]
    assert "Сегодня" in r[0][1] and "полить" in r[1][1] and "новую цель" in r[2][1] and "полить" not in r[3][1]
    assert nunu.reminders_due(date(2026, 11, 11)) == []
    assert nunu.reminders_due(date(2026, 11, 15)) == []
    assert len(nunu.reminders_due(date(2026, 11, 18))) == 3


def test_meet_friends(tmp_path, monkeypatch):
    """Позвать друзей друг к другу: мост только когда открыли оба; чужие связи не раскрываются."""
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    sent = []

    async def quiet(*a, **kw):
        sent.append(a)
    monkeypatch.setattr(nunu, "_notify", quiet)
    c = TestClient(pause.app)
    anton, evgen, olya, max_ = (init_data(k, n) for k, n in ((1, "Антон"), (2, "Евген"), (3, "Оля"), (4, "Макс")))
    i = c.post("/nunu/api/invite", headers=anton).json()["id"]
    for h in (evgen, olya):
        c.post(f"/nunu/api/invite/{i}/accept", headers=h)
    sent.clear()
    assert c.get("/nunu/api/world", headers=anton).json()["paired"] == []  # «Общие связи»: пару ещё можно предложить
    assert c.post("/nunu/api/friend/2/meet", json={"other": 4}, headers=anton).status_code == 404  # Макс не друг
    assert c.post("/nunu/api/friend/2/meet", json={"other": 3}, headers=anton).json() == {"ok": True}
    assert sorted(a[0] for a in sent) == [2, 3] and "ты и Оля" in [a[1] for a in sent if a[0] == 2][0]
    mid = sent[0][2].split("startapp=")[1]
    assert c.get("/nunu/api/world", headers=anton).json()["paired"] == [[2, 3]]  # уже звал — больше не предлагаем
    assert c.post("/nunu/api/friend/3/meet", json={"other": 2}, headers=anton).json() == {"ok": True}
    assert len(sent) == 2  # повтор никому не пишет
    assert c.get("/nunu/api/state", headers=olya).json()["meets"] == [{"id": mid, "by": "Антон", "other": "Евген"}]  # открыла игру из меню — спросим
    assert c.post(f"/nunu/api/meet/{mid}/accept", headers=max_).status_code == 404
    assert c.post(f"/nunu/api/meet/{mid}/accept", headers=evgen).json() == {"friend": {"id": 3, "name": "Оля", "gn": ""}, "bridge": False}
    assert [f["id"] for f in c.get("/nunu/api/world", headers=evgen).json()["friends"]] == [1]
    assert c.post(f"/nunu/api/meet/{mid}/accept", headers=olya).json() == {"friend": {"id": 2, "name": "Евген", "gn": ""}, "bridge": True}
    assert sorted(f["id"] for f in c.get("/nunu/api/world", headers=evgen).json()["friends"]) == [1, 3]
    assert any(a[0] == 1 and "на одном мосту" in a[1] for a in sent)  # знакомившему — весть
    assert "meets" not in c.get("/nunu/api/state", headers=olya).json()
    assert c.get("/nunu/api/world", headers=anton).json()["links"] == [[2, 3]]  # знакомившему мост виден на карте
    assert c.get("/nunu/api/world", headers=evgen).json()["links"] == []
    assert sum("Мост готов: ты и" in a[1] for a in sent) == 2  # обоим — «Мост готов» со ссылкой на мост


def test_meet_bot_buttons(tmp_path, monkeypatch):
    """Знакомство принимается кнопкой прямо в боте; «Позже» ничего не меняет."""
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    sent = []

    async def quiet(*a, **kw):
        sent.append((a, kw))
    monkeypatch.setattr(nunu, "_notify", quiet)
    c = TestClient(pause.app)
    anton, evgen, olya = (init_data(k, n) for k, n in ((1, "Антон"), (2, "Евген"), (3, "Оля")))
    i = c.post("/nunu/api/invite", headers=anton).json()["id"]
    for h in (evgen, olya):
        c.post(f"/nunu/api/invite/{i}/accept", headers=h)
    sent.clear()
    c.post("/nunu/api/friend/2/meet", json={"other": 3}, headers=anton)
    a, kw = sent[0]
    mid = kw["btns"][0][1][5:]
    assert kw["btns"][0][1].startswith("mt:y:") and kw["html"] and "<b>Антон знакомит вас: ты и" in a[1]
    assert nunu.meet_button("mt:n:" + mid, 2, "Евген")[1] == []
    assert nunu.meet_button("mt:y:nope", 2, "Евген")[0].startswith("Это приглашение")
    assert nunu.meet_button("mt:y:" + mid, 4, "Макс")[0].startswith("Это приглашение")  # чужое
    t, notes = nunu.meet_button("mt:y:" + mid, 2, "Евген")
    assert t.startswith("Готово 🤝 Ждём, когда Оля") and notes == []
    t, notes = nunu.meet_button("mt:y:" + mid, 3, "Оля")
    assert t == "" and sorted(n[0] for n in notes) == [1, 2, 3]
    assert {n[3].get("open") for n in notes} == {None, "Открыть мост: Оля", "Открыть мост: Евген"}
    assert nunu.meet_button("mt:y:" + mid, 2, "Евген") == ("Мост уже готов: ты и Оля 🌉", [])


def test_timed_reminder(tmp_path, monkeypatch):
    """Дело с часом: в свою минуту по времени игрока, один раз; утренний проход его не трогает."""
    from datetime import date, datetime
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    # 18:30 в Киеве (UTC+2, getTimezoneOffset = -120) = 16:30 UTC
    seeds = [{"r": "Пицца в печи", "d": "2026-11-11", "life": None, "due": "2026-11-11", "at": "18:30", "tz": -120, "pid": "t1"}]
    with nunu.closing(nunu._db()) as c, c:
        c.execute("INSERT INTO state(tg_id,data) VALUES(1,?)", (json.dumps({"nunu-seeds": seeds}),))
    d = date(2026, 11, 11)
    assert nunu.reminders_due(d) == []  # утром — рано
    assert nunu.reminders_due(d, datetime(2026, 11, 11, 16, 29), daily=False) == []
    r = nunu.reminders_due(d, datetime(2026, 11, 11, 16, 30), daily=False)
    assert len(r) == 1 and "Пора" in r[0][1]
    assert nunu.reminders_due(d, datetime(2026, 11, 11, 16, 31), daily=False) == []


def test_slope(monkeypatch):
    """Уклон участка: плоскость по сетке высот; короткая ссылка Google Карт раскрывается в координаты."""
    pct, az, rms = nunu.slope_fit([(e, n, 100 + 0.02 * e - 0.01 * n) for e in (-60, 0, 60) for n in (-60, 0, 60)])
    assert abs(pct - 2.236) < 0.01 and abs(az - 296.6) < 0.2 and rms < 1e-9  # растёт на восток → вниз на запад-северо-запад
    assert nunu._coords("48.439200, 22.717800") == (48.4392, 22.7178)
    assert nunu._coords("просто текст") is None
    calls = []

    def fake(url, timeout=8):
        calls.append(url)
        if "goo.gl" in url:
            return "https://www.google.com/maps/place/X/@48.4392,22.7178,17z/data=!3d48.4391!4d22.7177", b""
        if "eudem25m" in url:  # Украины нет в EU-DEM → берём SRTM
            return url, json.dumps({"results": [{"elevation": None}] * 25}).encode()
        locs = [tuple(map(float, p.split(","))) for p in url.split("locations=")[1].split("&")[0].split("|")]
        return url, json.dumps({"results": [{"elevation": 120 - (la - 48.4391) * 111320 * 0.03} for la, lo in locs]}).encode()

    async def no_sleep(*a):
        pass
    monkeypatch.setattr(nunu, "_get", fake)
    monkeypatch.setattr(nunu.asyncio, "sleep", no_sleep)
    nunu._slope_cache.clear()
    c = TestClient(pause.app)
    assert c.post("/nunu/api/slope", json={"q": "x"}).status_code == 401
    r = c.post("/nunu/api/slope", json={"q": "https://maps.app.goo.gl/cz1cRvGeCRHZYRr48"}, headers=init_data(1, "А")).json()
    assert r["lat"] == 48.4391 and r["src"] == "SRTM 30 м" and abs(r["pct"] - 3) < 0.1 and abs(r["az"]) % 360 < 1  # вниз на север
    assert c.post("/nunu/api/slope", json={"q": "нет"}, headers=init_data(1, "А")).status_code == 422


def test_state_versions(tmp_path, monkeypatch):
    """Два устройства: устаревшая копия не затирает свежую — 409 с данными сервера; без изменений — без данных."""
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    c, me = TestClient(pause.app), init_data(7, "Я")
    assert c.get("/nunu/api/state", headers=me).json()["rev"] == 0
    assert c.put("/nunu/api/state", json={"data": {"a": 1}, "base": 0}, headers=me).json()["rev"] == 1  # телефон
    assert c.put("/nunu/api/state", json={"data": {"a": 2}, "base": 1}, headers=me).json()["rev"] == 2  # телефон ещё
    r = c.put("/nunu/api/state", json={"data": {"b": 1}, "base": 1}, headers=me)  # ноутбук со старой версией
    assert r.status_code == 409 and r.json()["detail"] == {"rev": 2, "data": {"a": 2}}
    assert c.get("/nunu/api/state?since=2", headers=me).json() == {"same": True, "rev": 2, "name": "Я", "inbox": []}
    assert c.get("/nunu/api/state?since=1", headers=me).json()["data"] == {"a": 2}


def test_tile(tmp_path, monkeypatch):
    """Спутниковая плитка: только крупные масштабы, тянется один раз и дальше с диска; не-картинку не кэшируем;
    заглушку «нет снимка» (как посреди океана или повтор на другом месте) отдаём 404 — клиент возьмёт масштаб крупнее."""
    monkeypatch.setattr(nunu, "TILES", tmp_path / "t")
    nunu._NOTILE.clear(); nunu._SEEN.clear()
    calls = []

    def fake(url, timeout=8):
        calls.append(url)
        if "/19/1/" in url:
            return url, b"<html>"
        if "/19/262144/" in url or "/18/" in url:  # океан и мой участок на 18 — одна и та же заглушка
            return url, b"\xff\xd8blank"
        return url, b"\xff\xd8" + url.encode()
    monkeypatch.setattr(nunu, "_get", fake)
    c = TestClient(pause.app)
    assert c.get("/nunu/api/tile/12/1/1").status_code == 404
    r = c.get("/nunu/api/tile/19/300000/180000")
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"
    n = len(calls)
    assert c.get("/nunu/api/tile/19/300000/180000").status_code == 200 and len(calls) == n  # с диска
    assert c.get("/nunu/api/tile/19/1/1").status_code == 502
    assert c.get("/nunu/api/tile/18/150000/90000").status_code == 404  # заглушка = океан


def test_mood_aura_seen_by_friends(tmp_path, monkeypatch):
    """Цвет вокруг острова: друг видит его по умолчанию, чужой — никогда, «только мне» прячет;
    старая отметка (без v, сделана под словами «видишь только ты») видна лишь при явном «Да»."""
    from datetime import datetime, timedelta, timezone
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")

    async def quiet(*a, **kw):
        pass
    monkeypatch.setattr(nunu, "_notify", quiet)
    c, anton, evgen = TestClient(pause.app), init_data(1, "Антон"), init_data(2, "Евген")
    i = c.post("/nunu/api/invite", headers=anton).json()
    c.post(f"/nunu/api/invite/{i['id']}/accept", headers=evgen)
    now = datetime.now(timezone.utc)
    mood = [{"id": "m1", "t": (now - timedelta(hours=5)).isoformat(), "q": 1},
            {"id": "m0", "t": (now - timedelta(days=5)).isoformat(), "q": 3}]  # старше 3 дней — не в счёт
    seed = {"z": 0, "d": str(now.date()), "life": {"same": True, "d": str(now.date())}}
    new = [{**mood[0], "v": 1}, mood[1]]

    def seen(marks, prefs, who=anton):
        c.put("/nunu/api/state", json={"data": {"nunu-mood": marks, "nunu-seeds": [seed], "nunu-prefs": prefs}}, headers=evgen)
        w = c.get("/nunu/api/world", headers=who).json()
        return next((f for f in w["friends"] if f["id"] == 2), {})
    f = seen(new, {})
    assert [q for q, _ in f["mood"]] == [1] and 4.5 < f["mood"][0][1] < 5.5 and f["act"] == [1, 1]
    assert "mood" not in seen(mood, {}) and "act" not in seen(mood, {})
    assert "mood" not in seen(new, {"moodShare": False})
    assert [q for q, _ in seen(mood, {"moodShare": 1})["mood"]] == [1]
    vera = init_data(3, "Вера")  # чужая: моста нет — острова и цвета в ответе нет
    assert seen(new, {}, vera) == {} and '"mood"' not in c.get("/nunu/api/world", headers=vera).text


def test_gender_words():
    from app.nunu import gw
    assert gw("f", "сделал", "сделала", "сделано") == "сделала"
    assert gw("n", "сделал", "сделала", "сделано") == "сделано"
    assert gw("", "сделал", "сделала", "сделано") == "сделал"  # не выбрано — как раньше
    assert gw("n", "он", "она") == "он"  # нейтрального варианта нет — мужской


def test_gender_reaches_friend(tmp_path, monkeypatch):
    """Выбор «Как к тебе обращаться» виден другу и меняет слова в сообщении бота."""
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")

    async def quiet(*a, **kw):
        quiet.sent = a
    monkeypatch.setattr(nunu, "_notify", quiet)
    c, anton, evgen = TestClient(pause.app), init_data(1, "Аня"), init_data(2, "Евген")
    c.put("/nunu/api/state", json={"data": {"nunu-prefs": {"gn": "f"}}}, headers=anton)
    with nunu._db() as db:
        db.execute("INSERT INTO friends(a, b) VALUES(1, 2)")
    g = c.post("/nunu/api/game", json={"name": "Аня", "seed": 7, "mode": "duo", "s": [0] * 10, "g": [1] * 10,
                                       "to": 2}, headers=anton).json()
    assert "прислала" in quiet.sent[1]
    assert c.get(f"/nunu/api/game/{g['id']}", headers=evgen).json()["gn"] == "f"


def test_share_prepared(tmp_path, monkeypatch):
    """«Отправить в Telegram»: бот готовит сообщение только со ссылкой на наш бот."""
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    from aiogram import Bot

    class M:
        id = "pm1"

    async def fake(self, **kw):
        assert kw["result"].reply_markup.inline_keyboard[0][0].url.startswith("https://t.me/")
        r = kw["result"]  # 18.12 личная карточка: фото/имя/доверие того, кто зовёт; ссылка только в кнопке
        assert "/nunu/api/story/" in r.photo_url and r.caption == "Сыграй"
        assert r.reply_markup.inline_keyboard[0][0].text == "🤝 Принять приглашение"
        return M()

    async def nophoto(self, *a, **kw):
        raise RuntimeError("нет сети")
    monkeypatch.setattr(Bot, "save_prepared_inline_message", fake)
    monkeypatch.setattr(Bot, "get_user_profile_photos", nophoto)
    c = TestClient(pause.app)
    h = init_data(1, "Антон")
    assert c.post("/nunu/api/share", json={"text": "Сыграй", "url": "https://evil.example/x"}, headers=h).status_code == 422
    assert c.post("/nunu/api/share", json={"text": "Сыграй", "url": nunu.link("g1")}, headers=h).json() == {"id": "pm1"}
    sid = next(nunu._story_dir().glob("*.jpg")).stem
    assert c.get(f"/nunu/api/story/{sid}.jpg").content[:2] == b"\xff\xd8"


def test_invite_consent(tmp_path, monkeypatch):
    """18.12: по ссылке-приглашению сначала видно, кто зовёт; мост — только после «Принять»."""
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    c = TestClient(pause.app)
    a, b = init_data(1, "Антон"), init_data(2, "Боря")
    iid = c.post("/nunu/api/invite?plot=1", headers=a).json()["id"]
    v = c.get(f"/nunu/api/invite/{iid}", headers=b).json()
    assert v["name"] == "Антон" and v["plot"] and not v["known"] and v["trust"]
    assert c.get(f"/nunu/api/invite/{iid}", headers=a).json()["known"]  # своё приглашение
    assert c.get("/nunu/api/invite/inope", headers=b).status_code == 404
    c.post(f"/nunu/api/invite/{iid}/accept", headers=b)
    assert c.get(f"/nunu/api/invite/{iid}", headers=b).json()["known"]


def test_invite_page(tmp_path, monkeypatch):
    """18.12: скопированная ссылка joydao.org/i/<id> — превью с личной карточкой и переход в Telegram."""
    from aiogram import Bot

    async def nophoto(self, *a, **kw):
        raise RuntimeError("нет сети")
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    monkeypatch.setattr(Bot, "get_user_profile_photos", nophoto)
    c = TestClient(pause.app)
    a = init_data(1, "Антон")
    c.post("/nunu/api/state", json={"data": {}}, headers=a)
    iid = c.post("/nunu/api/invite", headers=a).json()["id"]
    p = c.get(f"/i/{iid}").text
    assert "приглашает в JoyDAO" in p and "Сообщество для друзей" in p and f"/i/{iid}.jpg" in p and nunu.link(iid) in p
    assert c.get(f"/i/{iid}.jpg").content[:2] == b"\xff\xd8"
    assert c.get("/i/i00000000").status_code == 404 and c.get("/i/zzz").status_code == 404


def test_seed_pictures(tmp_path, monkeypatch):
    """Картинки бота: своё фото к делу (JPEG), напоминание берёт его, без фото — картинка по умолчанию; уборка через месяц."""
    import base64
    import os as _os
    from contextlib import closing
    from datetime import date
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    c = TestClient(pause.app)
    h = init_data(1, "Антон")
    import io
    from PIL import Image
    buf, exif = io.BytesIO(), Image.Exif()
    exif[0x010F] = "Камера с местом съёмки"
    Image.new("RGB", (40, 30), "green").save(buf, "JPEG", exif=exif)
    jpg = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    fake = "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8\xff\xe0" + b"0" * 100).decode()
    assert c.put("/nunu/api/seedpic/p1abcd", json={"data": fake}, headers=h).status_code == 422  # не картинка
    assert c.put("/nunu/api/seedpic/a.b-c", json={"data": jpg}, headers=h).status_code == 422
    assert c.put("/nunu/api/seedpic/p1abcd", json={"data": base64.b64encode(b"GIF89a").decode()}, headers=h).status_code == 422
    assert c.put("/nunu/api/seedpic/p1abcd", json={"data": jpg}, headers=h).json() == {"ok": True}
    assert nunu.seed_pic(1, "p1abcd") and nunu.seed_pic(1, "nope") is None
    assert not Image.open(nunu.seed_pic(1, "p1abcd")).getexif()  # EXIF не сохраняется
    g = c.get("/nunu/api/seedpic/p1abcd", headers=h)  # фото в саду — только хозяину
    assert g.status_code == 200 and g.content.startswith(b"\xff\xd8")
    assert c.get("/nunu/api/seedpic/p1abcd", headers=init_data(2, "Боря")).status_code == 404
    with closing(nunu._db()) as db, db:
        seeds = [{"r": "с фото", "d": "2026-11-01", "due": "2026-11-11", "pid": "p1abcd", "life": None},
                 {"r": "без фото", "d": "2026-11-01", "due": "2026-11-11", "pid": "p2abcd", "life": None}]
        db.execute("INSERT INTO state(tg_id,data) VALUES(1,?)", (json.dumps({"nunu-seeds": seeds}),))
    r = {x[1].split("\n\n")[1]: x.pic for x in nunu.reminders_due(date(2026, 11, 11)) if "дело" in x[1]}
    assert str(r["с фото"]).endswith("p1abcd.jpg") and r["без фото"] == "deed"
    assert all(nunu.pic_file(k).exists() for k in ("deed", "garden", "party", "guess", "joint", "most1", "most2", "most3", "most4", "mutual", "help", "meet",
                                                          "bottle", "visit", "exchange", "mood", "note", "sun", "rain", "snow", "frost", "wind"))
    f = nunu.seed_pic(1, "p1abcd")
    _os.utime(f, (0, 0))
    assert nunu.pic_gc() == 0  # дело ещё ждёт — фото живёт
    with closing(nunu._db()) as db, db:
        db.execute("UPDATE state SET data=? WHERE tg_id=1", (json.dumps({"nunu-seeds": [seeds[0] | {"life": {"same": 1}}]}),))
    assert nunu.pic_gc() == 1 and nunu.seed_pic(1, "p1abcd") is None


def test_short_games(tmp_path, monkeypatch):
    """Короткие партии (25.11): с другом 3 ответа, бутылка 3–9, старые по 10 работают; играющий отвечает столько же, сколько хозяин."""
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")

    async def quiet(*a, **kw):
        pass
    monkeypatch.setattr(nunu, "_notify", quiet)
    c = TestClient(pause.app)
    a, b = init_data(1, "Антон"), init_data(2, "Боря")
    g3 = c.post("/nunu/api/game", json={"name": "А", "seed": 5, "mode": "duo", "s": [0, 1, 0], "g": [1, 1, 0], "lv": 0}, headers=a).json()
    v = c.get(f"/nunu/api/game/{g3['id']}", headers=b).json()
    assert v["lv"] == 0 and v["n"] == 3
    bad = {"name": "Б", "s": [0, 1], "g": [0, 1]}
    assert c.post(f"/nunu/api/game/{g3['id']}/play", json=bad, headers=b).status_code == 422
    assert c.post(f"/nunu/api/game/{g3['id']}/play", json={"name": "Б", "s": [0, 1, 1], "g": [0, 1, 0]}, headers=b).status_code == 200
    assert c.post("/nunu/api/game", json={"name": "А", "seed": 6, "mode": "hero", "s": [0] * 9, "bottle": True, "lv": 9}, headers=a).status_code == 200
    assert c.post("/nunu/api/game", json={"name": "А", "seed": 7, "mode": "duo", "s": [0, 1], "g": [0, 1], "lv": 0}, headers=a).status_code == 422
    assert c.post("/nunu/api/game", json={"name": "А", "seed": 8, "mode": "duo", "s": [0] * 3, "g": [0] * 3, "lv": 5}, headers=a).status_code == 422
    old = c.post("/nunu/api/game", json={"name": "А", "seed": 9, "mode": "duo", "s": [0] * 10, "g": [0] * 10}, headers=a).json()
    assert c.get(f"/nunu/api/game/{old['id']}", headers=b).json()["lv"] is None


def test_invite_net_in_fog(tmp_path, monkeypatch):
    """Сеть приглашений: кого позвал друг и кого позвали они — только числа вокруг его острова, без имён и id."""
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")

    async def quiet(*a, **kw):
        pass
    monkeypatch.setattr(nunu, "_notify", quiet)
    c = TestClient(pause.app)
    h = {i: init_data(i, f"И{i}") for i in range(1, 8)}

    def bring(by, guest):
        i = c.post("/nunu/api/invite", headers=h[by]).json()["id"]
        c.post(f"/nunu/api/invite/{i}/accept", headers=h[guest])
    bring(1, 2)  # я (1) позвал 2
    bring(2, 3)  # 2 позвал 3 и 4, 3 позвал 5
    bring(2, 4)
    bring(3, 5)
    bring(1, 6)  # 6 — мой друг; потом 2 зовёт его тоже: 6 уже пришёл через меня
    bring(2, 6)
    c.get("/nunu/api/state", headers=h[7])  # 7 — просто в море
    w = c.get("/nunu/api/world", headers=h[1]).json()
    f = {x["id"]: x for x in w["friends"]}
    assert sorted(f) == [2, 6]
    assert sorted(f[2]["net"]) == [0, 1] and f[6]["net"] == []
    assert w["fog"] == 1  # 3, 4, 5 — в сети у 2, в общем тумане только 7
    assert "И3" not in str(w) and "И5" not in str(w)


def test_story_pic(tmp_path, monkeypatch):
    """Картинка итога для сторис: только 1080×1920 и только с входом; отдаётся по ссылке."""
    import io
    from PIL import Image
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    c = TestClient(pause.app)
    b = io.BytesIO()
    Image.new("RGB", (1080, 1920), "#17120E").save(b, "JPEG")
    assert c.post("/nunu/api/story", content=b.getvalue()).status_code == 401
    assert c.post("/nunu/api/story", content=b"x", headers=init_data(1, "Антон")).status_code == 415
    r = c.post("/nunu/api/story", content=b.getvalue(), headers=init_data(1, "Антон"))
    assert r.status_code == 200
    g = c.get("/nunu/api/story/" + r.json()["url"].rsplit("/", 1)[1])
    assert g.status_code == 200 and g.headers["content-type"] == "image/jpeg"
    assert c.get("/nunu/api/story/..%2Fx.jpg").status_code == 404
    sid0 = r.json()["url"].rsplit("/", 1)[1][:-4]
    pg = c.get(f"/nunu/api/story/{sid0}.html?l=uk")  # страница картинки: превью в чате и кнопка в приложение (16.12)
    assert pg.status_code == 200 and f'src="{sid0}.jpg"' in pg.text and "Відкрити JoyDAO" in pg.text and "startapp=d-ugadai-storis" in pg.text and "og:image" in pg.text
    assert c.get("/nunu/api/story/0123456789abcdef.html").status_code == 404
    # «Поделиться» в Telegram (16.12): бот готовит сообщение с этой картинкой; чужой/старый номер — отказ
    from aiogram import Bot

    class M:
        id = "pm2"
    got = {}

    async def fake(self, **kw):
        got["r"] = kw["result"]
        return M()
    monkeypatch.setattr(Bot, "save_prepared_inline_message", fake)
    sid = r.json()["url"].rsplit("/", 1)[1][:-4]
    h = init_data(1, "Антон")
    assert c.post("/nunu/api/share", json={"text": "Построим мост?", "url": nunu.link("g1"), "pic": "0" * 16}, headers=h).status_code == 422
    assert c.post("/nunu/api/share", json={"text": "Построим мост?", "url": nunu.link("g1"), "pic": sid}, headers=h).json() == {"id": "pm2"}
    assert got["r"].photo_url.endswith(f"/nunu/api/story/{sid}.jpg") and got["r"].photo_height == 1920


def test_spam_limits(tmp_path, monkeypatch):
    """Повторный ответ и повторное «хочу мост» не шлют владельцу новых сообщений; партий — не больше GAMES_DAY в сутки."""
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    monkeypatch.setattr(nunu, "_DAY", {})
    sent = []
    monkeypatch.setattr(nunu, "_bg", lambda co: (co.close(), sent.append(1)))  # каждое фоновое сообщение
    c, anton, olya = TestClient(pause.app), init_data(1, "Антон"), init_data(5, "Оля")
    g = c.post("/nunu/api/game", json={"name": "Антон", "seed": 5, "mode": "hero", "s": [0] * 10, "bottle": True},
               headers=anton).json()
    for _ in range(3):
        c.post(f"/nunu/api/game/{g['id']}/play", json={"name": "Оля", "g": [1] * 10}, headers=olya)
    assert len(sent) == 1
    for _ in range(3):
        c.post(f"/nunu/api/bottle/{g['id']}/wish", json={"other": 1}, headers=olya)
    assert len(sent) == 2
    monkeypatch.setattr(nunu, "GAMES_DAY", 2)
    new = lambda: c.post("/nunu/api/game", json={"name": "О", "seed": 5, "mode": "duo", "s": [0] * 10, "g": [1] * 10},  # noqa: E731
                         headers=olya).status_code
    assert (new(), new(), new()) == (200, 200, 429)


def test_per_day(monkeypatch):
    import pytest
    from fastapi import HTTPException
    monkeypatch.setattr(nunu, "_DAY", {})
    for _ in range(3):
        nunu._per_day("story", 1, 3)
    with pytest.raises(HTTPException):
        nunu._per_day("story", 1, 3)
    nunu._per_day("story", 2, 3)  # счёт у каждого свой


def test_tiles_cap(tmp_path, monkeypatch):
    """Плитки сверх TILES_MAX отдаются, но на диск не ложатся."""
    import asyncio
    monkeypatch.setattr(nunu, "TILES", tmp_path / "tiles")
    monkeypatch.setattr(nunu, "_TN", [])
    monkeypatch.setattr(nunu, "TILES_MAX", 1)
    monkeypatch.setattr(nunu, "_get", lambda url, t: (200, b"\xff\xd8tile"))
    assert asyncio.run(nunu._fetch_tile(17, 1, 1)) == b"\xff\xd8tile"
    assert asyncio.run(nunu._fetch_tile(17, 1, 2)) == b"\xff\xd8tile"
    assert sum(1 for p in (tmp_path / "tiles").rglob("*") if p.is_file()) == 1


def test_own_card(tmp_path, monkeypatch):
    """23.12 «Не про меня — своя ситуация»: карточка заменена своей, друг видит её до ответа; лишнего ответа в ней нет; жалоба убирает слова."""
    from app import nunu_reports
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")

    async def quiet(*a, **kw):
        pass
    monkeypatch.setattr(nunu, "_notify", quiet)
    c, anton, evgen = TestClient(pause.app), init_data(1, "Антон"), init_data(2, "Евген")
    w = {"q": "Друг зовёт на рыбалку в пять утра. Я…", "o": ["Еду", "Сплю"], "e": ["🎣", "😴"]}
    game = {"name": "Антон", "seed": 3, "mode": "duo", "s": [0, 1, 0], "g": [0, 0, 0], "lv": 1, "swaps": {"1": w}}
    new = lambda **k: c.post("/nunu/api/game", json=game | k, headers=anton)  # noqa: E731
    gid = new().json()["id"]
    v = c.get(f"/nunu/api/game/{gid}", headers=evgen).json()
    assert v["swaps"] == {"1": w} and "s" not in v
    play = lambda s, g: c.post(f"/nunu/api/game/{gid}/play", json={"name": "Евген", "s": s, "g": g}, headers=evgen)  # noqa: E731
    assert play([0, 2, 0], [0, 1, 0]).status_code == 422  # третьего ответа нет
    assert play([0, [0, 1], 0], [0, 1, 0]).status_code == 422
    assert play([0, 6, 0], [0, 1, 0]).status_code == 200  # «Проехали» — можно
    assert "swaps" not in c.get(f"/nunu/api/game/{new(swaps=None).json()['id']}", headers=evgen).json()
    for bad in ({"3": w}, {"1": w | {"o": ["Еду"], "e": ["🎣"]}}, {"1": w | {"o": ["Еду", "Еду"]}}, {"1": w | {"e": ["🎣", "<b>"]}},
                {"1": w | {"q": " "}}, {"1": w | {"e": ["🎣"]}}):
        assert new(swaps=bad).status_code == 422, bad
    assert new(s=[0, 2, 0]).status_code == 422
    assert new(mode="hero", g=[], bottle=True).status_code == 422
    assert c.post("/nunu/api/report", json={"kind": "swap", "ref": gid + ":0"}, headers=evgen).status_code == 404
    assert c.post("/nunu/api/report", json={"kind": "swap", "ref": gid + ":1"}, headers=evgen).status_code == 200
    asyncio.run(nunu_reports._clean(1))
    x = c.get(f"/nunu/api/game/{gid}", headers=evgen).json()["swaps"]["1"]
    assert x["q"] == "Ситуация убрана" and len(x["o"]) == 2 and x["e"] == w["e"]


def test_own_answer(tmp_path, monkeypatch):
    """23.12 «Свой ответ»: 7 — автора, друг его видит и может выбрать; 8 — друга, только за себя; жалоба убирает слова."""
    from app import nunu_reports
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")

    async def quiet(*a, **kw):
        pass
    monkeypatch.setattr(nunu, "_notify", quiet)
    c, anton, evgen = TestClient(pause.app), init_data(1, "Антон"), init_data(2, "Евген")
    a, b = {"t": "Подпою тихонько", "e": "🎤"}, {"t": "Сниму видео", "e": "📸"}
    game = {"name": "Антон", "seed": 3, "mode": "duo", "s": [7, [0, 7], 0], "g": [0, 0, 0], "lv": 1, "adds": {"0": a, "1": a}}
    new = lambda **k: c.post("/nunu/api/game", json=game | k, headers=anton)  # noqa: E731
    gid = new().json()["id"]
    assert c.get(f"/nunu/api/game/{gid}", headers=evgen).json()["adds"] == {"0": a, "1": a}
    for bad in ({"adds": None}, {"s": [0, 0, 7]}, {"s": [8, 0, 0]}, {"adds": {"0": a | {"e": "x"}, "1": a}}, {"adds": {"0": a | {"t": " "}, "1": a}},
                {"mode": "hero", "g": [], "bottle": True}, {"swaps": {"0": {"q": "Я", "o": ["Да", "Нет"], "e": ["🎣", "😴"]}}}):
        assert new(**bad).status_code == 422, bad
    play = lambda **k: c.post(f"/nunu/api/game/{gid}/play", json={"name": "Евген", "s": [7, 0, 8], "g": [7, 7, 0], "adds": {"2": b}} | k, headers=evgen)  # noqa: E731
    assert play(adds=None).status_code == 422 and play(g=[7, 7, 8]).status_code == 422
    assert play().json()["my"]["adds"] == {"2": b}
    assert c.get(f"/nunu/api/game/{gid}", headers=anton).json()["plays"][0]["adds"] == {"2": b}
    rep = lambda ref, h: c.post("/nunu/api/report", json={"kind": "swap", "ref": ref}, headers=h).status_code  # noqa: E731
    assert rep(gid + ":0", evgen) == 200 and rep(gid + ":2:2", anton) == 200 and rep(gid + ":2:2", init_data(5, "Оля")) == 404
    asyncio.run(nunu_reports._clean(1))
    asyncio.run(nunu_reports._clean(2))
    v = c.get(f"/nunu/api/game/{gid}", headers=anton).json()
    assert v["adds"]["0"] == {"t": "Ответ убран", "e": "🎤"} and v["adds"]["1"] == a and v["plays"][0]["adds"]["2"]["t"] == "Ответ убран"


def test_pair(tmp_path, monkeypatch):
    """23.12 «Отвечаем друг за друга»: за себя никто не отвечает, каждый открывает ответы о себе, доски считает сервер."""
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    sent = []

    async def quiet(*a, **kw):
        sent.append(a)
    monkeypatch.setattr(nunu, "_notify", quiet)
    c, a, b, x = TestClient(pause.app), init_data(1, "Антон"), init_data(2, "Аня"), init_data(3, "Петя")
    own = {"t": "Подпою тихонько", "e": "🎤"}
    g = c.post("/nunu/api/game", json={"name": "Антон", "seed": 3, "mode": "pair", "s": [], "g": [0, 7, 6], "lv": 0, "adds": {"1": own}}, headers=a).json()
    url = f"/nunu/api/game/{g['id']}"
    v = c.get(url, headers=b).json()
    assert v["n"] == 3 and not {"s", "g", "adds", "taken"} & v.keys()  # до своего хода не видно, что обо мне думают
    assert c.post(url + "/open", json={"player": 1, "marks": {"0": {"m": 2}}}, headers=b).status_code == 404  # рано
    assert c.post(url + "/play", json={"name": "Аня", "g": [7, 0, 0]}, headers=b).status_code == 422  # свой ответ автора — не её
    v = c.post(url + "/play", json={"name": "Аня", "g": [1, 8, 2], "adds": {"1": own}}, headers=b).json()
    assert v["g"] == [0, 7, 6] and v["adds"] == {"1": own} and v["my"]["pm"] == {} and sent[-1][0] == 1
    assert c.post(url + "/play", json={"name": "Аня", "g": [0, 0, 0]}, headers=b).json()["my"]["g"] == [1, 8, 2]  # не переписать
    # второй по той же ссылке не играет: автор отвечал за одного человека
    assert c.get(url, headers=x).json()["taken"] and c.post(url + "/play", json={"name": "П", "g": [0, 0, 0]}, headers=x).status_code == 409
    assert c.post(url + "/open", json={"player": 1, "marks": {"0": {"m": 2}}}, headers=x).status_code == 404
    w = c.get("/nunu/api/world", headers=a).json()["friends"][0]
    assert w["turn"] == "me" and w["open"] == g["id"] and w["boards"] == 0

    n = len(sent)
    assert c.post(url + "/open", json={"player": 1, "marks": {"0": {"m": 2}}}, headers=b).json()["total"] == 0  # открыто не всё
    for bad in ({"2": {"m": 2}}, {"5": {"m": 2}}, {"1": {"m": 1}}, {"1": {"m": 0, "r": 6}}):  # пропущенная, чужая, не та отметка
        assert c.post(url + "/open", json={"player": 1, "marks": bad}, headers=b).status_code == 422
    r = c.post(url + "/open", json={"player": 1, "marks": {"0": {"m": 0}, "1": {"m": 0, "t": " Громко подпою "}}}, headers=b).json()
    assert r["total"] == 0.5 and len(sent) == n  # «0» уже отмечена, осталась «понял»; автор своё ещё не открыл — не дёргаем
    r = c.post(url + "/open", json={"player": 2, "marks": {"0": {"m": 2}, "1": {"m": 2}, "2": {"m": 0, "r": 3}}}, headers=a).json()
    assert r["total"] == 1.5 and sent[-1][0] == 2  # карточка 0 — поняли оба (доска), карточка 1 — один (верёвочка)
    assert c.post(url + "/boards", json={"friend": 2, "n": 9}, headers=a).json()["total"] == 1.5  # клиент доски не назначает
    p = c.get(url, headers=a).json()["plays"][0]
    assert p["pm"] == {"0": {"m": 2}, "1": {"m": 0, "t": "Громко подпою"}} and p["om"]["2"] == {"m": 0, "r": 3}
    assert c.get("/nunu/api/world", headers=a).json()["friends"][0]["turn"] is None
    # пожаловаться на «как на самом деле» может только тот, кому это показали
    from app import nunu_reports
    with nunu._db() as d:
        assert nunu_reports._target(d, 1, "real", f"{g['id']}:1:2:p") == (2, "Громко подпою")
        with pytest.raises(HTTPException):
            nunu_reports._target(d, 3, "real", f"{g['id']}:1:2:p")

    # компания: автор ни за кого не отвечает, ссылка подходит всем
    g = c.post("/nunu/api/game", json={"name": "Антон", "seed": 3, "mode": "pair", "s": [], "g": [6, 6, 6], "lv": 0}, headers=a).json()
    for h in (b, x):
        assert c.post(f"/nunu/api/game/{g['id']}/play", json={"name": "Д", "g": [0, 1, 2]}, headers=h).status_code == 200
    assert "open" not in c.get("/nunu/api/world", headers=x).json()["friends"][0]
    # партия другу с карты: по пересланной ссылке чужой не сыграет
    g = c.post("/nunu/api/game", json={"name": "Антон", "seed": 3, "mode": "pair", "s": [], "g": [0, 0, 0], "lv": 0, "to": 2}, headers=a).json()
    assert c.get(f"/nunu/api/game/{g['id']}", headers=x).json()["taken"] and "taken" not in c.get(f"/nunu/api/game/{g['id']}", headers=b).json()


def test_island_merits(tmp_path, monkeypatch):
    """24.12: у каждого действия своё место на острове; одно дело — один раз, свои дела и дела с друзьями — отдельно."""
    from contextlib import closing
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    ok = {"life": {"same": True}}
    own = {"c": "Своя ситуация", "z": -1, "d": "2026-12-01", "r": "Дал"}
    d = {"nunu-seeds": [{"c": "Удиви себя", "z": -1, **ok}, {"z": -1, "pid": "s1", **ok}, {"z": -1, "life": {"same": False}}, {"z": 1},
                        {"c": "Соседи", "z": 0, "mine": True, "r": "Готовый ответ", **ok},  # готовый вопрос партии — не заслуга
                        {**own, "q": "Дрель", "mine": True}, {**own, "q": "дрель ", "mine": True, **ok},  # свой случай — сразу и один раз
                        {**own, "q": "Так поступил бы", "mine": False}, {**own, "q": "Иначе", "mine": True, "life": {"same": False}},
                        {**own, "q": "Случай друга", "mine": True, "fromFriend": 1, **ok},
                        {"z": -1, "pid": "o1", "fid": 2, **ok}, {"z": -1, "pid": "w1", "fid": 2, "with": "Евген", **ok}],  # обмен — один раз; общее дело
         "nunu-goals": [{"id": "g1", "done": 1}, {"id": "g2"}, {"id": "g3", "done": 1, "gone": 1}],
         "nunu-prefs": {"big": {"f": ["peony", "<b>"], "t": "oak"}},
         "nunu-plot": {"sides": {"1": {"l": "20"}}, "map": {"objs": [{"k": "house"}, {"k": "fence"}]}}}
    with closing(nunu._db()) as c, c:
        c.executemany("INSERT INTO deed_calls(pid, by, to_id, text, ans) VALUES(?,?,?,?,?)", [
            ("o1", 1, 2, "Обмен: «Яблоки»", "y"), ("o2", 1, 2, "Обмен: «Груши»", None), ("m1", 2, 1, "Возьмусь: «Забор»", "y"),
            ("m2", 1, 2, "Полить", "n"), ("m3", 2, 1, "Покрасить", "y"), ("h12345678-0", 2, 1, "Подвези", "y")])
        c.executemany("INSERT INTO deed_ids(pid) VALUES(?)", [("o1",), ("m1",), ("m2",), ("m3",), ("h12345678-0",)])
        c.execute("INSERT INTO outcomes(pid, uid, partner, res, why) VALUES('m3', 1, 2, 'fail', 'life')")
        c.executemany("INSERT INTO plot_visits(owner, guest, at) VALUES(?,?,'x')", [(2, 1), (3, 1), (1, 2)])
        c.execute("INSERT INTO invited(guest, inviter) VALUES(2, 1)")
        c.executemany("INSERT INTO meets(id, by, a, b, ok_a, ok_b) VALUES(?,1,?,?,1,?)", [("a", 2, 3, 1), ("b", 2, 4, 0)])
        m = nunu._merits(c, 1, d)
        assert m == {"own": 3, "fr": 2, "ex": 1, "hp": 1, "go": 2, "gu": 1, "pl": [1, 1, 0, 0], "gl": 1, "inv": 1, "mt": 1, "op": 0,
                     "big": {"f": ["peony", "rose"], "t": []}}
        n = nunu._merits(c, 2, {})  # помощь засчитана тому, кто помог, а m2 друг не принимал
        assert (n["own"], n["fr"], n["ex"], n["hp"]) == (0, 2, 1, 0)
        assert nunu._merits(c, 1, {"nunu-plot": [], "nunu-prefs": {"big": 5}})["pl"] == [0, 0, 0, 0]
    # паспорт острова: за какие дела вырос рисунок — столько же строк, сколько в счёте
    api, me = TestClient(pause.app), init_data(1, "Антон")
    d["nunu-seeds"][1] |= {"r": "Прибить полку", "life": {"same": True, "d": "2026-12-02"}}
    api.put("/nunu/api/state", json={"data": d}, headers=me)
    got = {k: api.get(f"/nunu/api/isl/{k}", headers=me).json()["items"] for k in ("own", "fr", "ex", "hp", "go", "gu", "gl", "inv", "mt")}
    assert {k: len(v) for k, v in got.items()} == {k: m[k] for k in got}
    assert got["own"][-1] == {"t": "Прибить полку", "w": "", "d": "2026-12-02"} and got["ex"][0]["t"] == "«Яблоки»"
    assert {"t": "Дрель", "w": "", "d": "2026-12-01"} in got["own"] and "Готовый ответ" not in str(got)
    assert api.get("/nunu/api/isl/zz", headers=me).status_code == 404 and api.get("/nunu/api/isl/own").status_code == 401
    seen = nunu._merits_seen({**m, "own": 12, "fr": 2, "gu": 4, "go": 9})
    assert (seen["own"], seen["fr"], seen["gu"], seen["go"], seen["pl"]) == (10, 1, 0, 5, [1, 1, 0, 0])  # другу — ступени, не счёт


def test_bridge_pic(monkeypatch):
    """Картинка моста — той же ступени, что на карте: 0 / 10 / 30 / 60 досок."""
    for n, pic in ((0, "most1"), (9.5, "most1"), (10, "most2"), (30, "most3"), (60, "most4"), (200, "most4")):
        monkeypatch.setattr(nunu, "_pair_boards", lambda c, a, b, n=n: n)
        assert nunu.bridge_pic(None, 1, 2) == pic
