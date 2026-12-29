"""Вход в сообщество: тест в бутылке или ссылка друга; остальным приложение закрыто."""
import hashlib
import hmac
import json
import os
import re
import sqlite3
import time
from pathlib import Path
from urllib.parse import quote

os.environ.setdefault("BOT_TOKEN", "1:test")

from app import config, nunu, vhod  # noqa: E402
from tests.test_i18n_web import _dict  # noqa: E402
from tests.test_more import _cl, passed  # noqa: E402
from tests.test_nunu_server import init_data  # noqa: E402

FIT = {o[0] for _, _, two in vhod.RULES for _, o in two}


def site_login(uid, name):
    d = {"id": uid, "first_name": name, "auth_date": int(time.time())}
    check = "\n".join(f"{k}={d[k]}" for k in sorted(d))
    d["hash"] = hmac.new(hashlib.sha256(config.BOT_TOKEN.encode()).digest(), check.encode(), hashlib.sha256).hexdigest()
    return quote(json.dumps(d))


def _answers(q, wrong=0):
    fit = [next(i for i, x in enumerate(o) if x in FIT) for _, o in q]
    return [(x + 1) % 3 if i < wrong else x for i, x in enumerate(fit)]


def test_pass_and_fail(tmp_path, monkeypatch):
    c, _ = _cl(tmp_path, monkeypatch)
    v = c.get("/more/vhod").json()
    assert v["in"] is False and len(v["q"]) == 5 and "честн" not in json.dumps(v["q"][0][0], ensure_ascii=False).lower()
    assert c.post("/more/vhod", json={"t": v["t"], "a": _answers(v["q"], 1)}).json()["ok"] is True
    bad = c.post("/more/vhod", json={"t": v["t"], "a": _answers(v["q"], 2)}).json()
    assert bad["ok"] is False and [d[0] for d in bad["diff"]] == ["Честность", "Уважение"] and "pass" not in bad
    again = c.get("/more/vhod?was=" + bad["was"]).json()["q"]
    assert not {x[0] for x in again} & {x[0] for x in v["q"]}  # в следующий раз — другие ситуации
    for t in ("x", v["t"][:-1] + ("0" if v["t"][-1] != "0" else "1"), v["t"].replace("t.", "p.", 1)):
        assert c.post("/more/vhod", json={"t": t, "a": [0] * 5}).status_code == 422
    assert c.post("/more/vhod", json={"t": v["t"], "a": [0] * 4}).status_code == 422
    assert c.post("/more/note", json={"t": v["t"], "s": [0, 0, 0]}).status_code == 422  # без пропуска записку не бросить
    monkeypatch.setattr(vhod.time, "time", lambda: 9e9)
    assert c.post("/more/vhod", json={"t": v["t"], "a": _answers(v["q"])}).status_code == 422  # билет старый


def test_wait_a_day(tmp_path, monkeypatch):
    """Вошёл через Telegram и не прошёл: сутки помнит сервер, другой браузер не поможет."""
    c, _ = _cl(tmp_path, monkeypatch)
    me = init_data(5, "Новый")
    v = c.get("/more/vhod", headers=me).json()
    assert c.post("/more/vhod", json={"t": v["t"], "a": _answers(v["q"], 3)}, headers=me).json()["ok"] is False
    n = c.get("/more/vhod", headers=me).json()
    assert n["wait"] and c.post("/more/vhod", json={"t": n["t"], "a": _answers(n["q"])}, headers=me).status_code == 429
    with nunu._db() as db:
        db.execute("UPDATE vhod_wait SET until=1")
    n = c.get("/more/vhod", headers=me).json()
    assert n["wait"] == 0 and c.post("/more/vhod", json={"t": n["t"], "a": _answers(n["q"])}, headers=me).json()["ok"]


def test_gate(tmp_path, monkeypatch):
    c, _ = _cl(tmp_path, monkeypatch)
    a, b, x = init_data(1, "Марина"), init_data(2, "Друг"), init_data(3, "Новый")
    with nunu._db() as db:
        vhod.admit(db, 1, "old")
    assert "vhod" not in c.get("/nunu/api/state", headers=a).json()
    assert c.get("/nunu/api/state", headers=x).json()["vhod"] is True
    for m, u in (("GET", "/nunu/api/world"), ("GET", "/nunu/api/bottle"), ("POST", "/nunu/api/invite"), ("POST", "/nunu/api/game"),
                 ("POST", "/obmen/api/offer"), ("POST", "/mir/api/new")):
        r = c.request(m, u, headers=x, json={} if m == "POST" else None)
        assert r.status_code == 403 and r.headers["x-vhod"] == "1", u
        assert c.request(m, u, headers=a, json={} if m == "POST" else None).status_code != 403, u
    # на сайте /obmen шлёт вход заголовком X-Tg-Login — те же правила
    assert c.post("/obmen/api/offer", json={}, headers={"X-Tg-Login": site_login(3, "Новый")}).status_code == 403
    assert c.post("/obmen/api/offer", json={}, headers={"X-Tg-Login": site_login(1, "Марина")}).status_code == 422
    assert c.get("/nunu/api/world").status_code == 401 and c.get("/obmen/api/list", headers=x).status_code == 200
    # приглашение друга впускает
    iid = c.post("/nunu/api/invite", headers=a).json()["id"]
    assert c.get("/nunu/api/invite/" + iid, headers=b).json()["name"] == "Марина" and c.get("/nunu/api/world", headers=b).status_code == 403
    assert c.post(f"/nunu/api/invite/{iid}/accept", headers=b).json()["friend"]["id"] == 1
    assert c.get("/nunu/api/world", headers=b).status_code == 200 and c.get("/more/vhod", headers=b).json() == {"in": True}
    # удалил данные — участие тоже стёрто
    c.post("/nunu/api/forget", json={"sure": "удалить"}, headers=b)
    assert c.get("/nunu/api/world", headers=b).status_code == 403
    monkeypatch.setattr(vhod, "on", lambda: False)  # море выключено в админке — теста нет, вход открыт
    assert c.get("/nunu/api/world", headers=x).status_code == 200


def test_personal_first(tmp_path, monkeypatch):
    """29.12 новичок без теста: сад, план и участок работают, люди закрыты."""
    c, _ = _cl(tmp_path, monkeypatch)
    x = init_data(3, "Новый")
    assert c.put("/nunu/api/state", headers=x, json={"data": {"plot": {"objs": [1]}}, "base": 0}).json()["ok"]
    r = c.get("/nunu/api/state", headers=x).json()
    assert r["data"]["plot"]["objs"] == [1] and r["vhod"] is True  # сохранил участок, но в сообщество этим не вошёл
    for m, u in (("GET", "/nunu/api/plot/comments"), ("GET", "/nunu/api/trust/0"), ("GET", "/nunu/api/sat"), ("GET", "/nunu/api/seedpic/ab-c_1"),
                 ("DELETE", "/nunu/api/seedpic/ab-c_1")):
        assert "x-vhod" not in c.request(m, u, headers=x).headers, u
    assert not vhod.shut("POST", "/nunu/api/slope") and not vhod.shut("GET", "/nunu/api/tile/18/1/2")
    for m, u in (("GET", "/nunu/api/trust/1"), ("GET", "/nunu/api/visit/1"), ("GET", "/nunu/api/portrait/1"), ("POST", "/nunu/api/friend/1/deed"),
                 ("GET", "/nunu/api/help"), ("POST", "/nunu/api/invite?plot=1"), ("POST", "/nunu/api/visit/1/comment")):
        assert c.request(m, u, headers=x, json={} if m == "POST" else None).headers.get("x-vhod") == "1", u


def test_party_from_friend(tmp_path, monkeypatch):
    c, _ = _cl(tmp_path, monkeypatch)
    a, b, x = init_data(1, "Марина"), init_data(2, "Друг"), init_data(3, "Новый")
    with nunu._db() as db:
        vhod.admit(db, 1, "old")
    g = {"name": "М", "seed": 7, "mode": "hero", "s": [0, 0, 0], "lv": 0}
    party = c.post("/nunu/api/game", headers=a, json=g).json()["id"]
    bottle = c.post("/nunu/api/game", headers=a, json=g | {"bottle": True, "lv": 9}).json()["id"]
    c.post(f"/nunu/api/game/{party}/play", headers=b, json={"name": "Д", "s": [], "g": [0, 0, 0]})
    c.post(f"/nunu/api/game/{bottle}/play", headers=x, json={"name": "Н", "s": [], "g": [0, 0, 0]})
    assert c.get("/nunu/api/world", headers=b).status_code == 200
    assert c.get("/nunu/api/world", headers=x).status_code == 403  # чужая бутылка — не приглашение


def test_taken_party_still_lets_in(tmp_path, monkeypatch):
    """Ссылку на беседу отправили двоим: место занял первый, но второй тоже пришёл от друга и на тест не попадает."""
    c, _ = _cl(tmp_path, monkeypatch)
    a, b, x = init_data(1, "Марина"), init_data(2, "Друг"), init_data(3, "Второй")
    with nunu._db() as db:
        vhod.admit(db, 1, "old")
    g = {"name": "М", "seed": 7, "mode": "pair", "s": [], "g": [0, 0, 0], "lv": 0}
    gid = c.post("/nunu/api/game", headers=a, json=g).json()["id"]
    assert c.get(f"/nunu/api/game/{gid}", headers=x).status_code == 200
    assert c.get("/nunu/api/world", headers=x).status_code == 403  # место свободно: входит, когда ответит
    assert c.post(f"/nunu/api/game/{gid}/play", headers=b, json={"name": "Д", "s": [], "g": [0, 0, 0]}).status_code == 200
    assert c.get(f"/nunu/api/game/{gid}", headers=x).json()["taken"] is True
    assert c.get("/nunu/api/world", headers=x).status_code == 200


def test_old_people_stay(tmp_path, monkeypatch):
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    with sqlite3.connect(tmp_path / "n.db") as db:
        db.execute("CREATE TABLE users (tg_id INTEGER PRIMARY KEY, name TEXT)")
        db.execute("INSERT INTO users VALUES(9, 'Давний')")
    with nunu._db() as c:
        assert vhod.member(c, 9) and not vhod.member(c, 10)


def test_note_same_questions_in_app(tmp_path, monkeypatch):
    """Вопросы записки в приложении (BB в static/nunu.html) — те же, что гость видел на море."""
    c, _ = _cl(tmp_path, monkeypatch)
    src = (Path(vhod.__file__).parent.parent / "static" / "nunu.html").read_text(encoding="utf-8")
    bb = json.loads(re.search(r"(?s)const BB=(\[.*?\]);\n", src)[1])
    assert [(q, tuple(o)) for q, o, _ in bb[:14]] == list(vhod.TASTE) and all(len(o) == len(e) == 2 for _, o, e in bb)
    assert f"TV=1e3,OWN={vhod.OWN}," in src
    for s in ([0, 0, 1], [0, 1, 0], [1, 0, 0], [1, 1, 1]):
        p = passed(c)
        x = vhod.note_seed(p["pass"], s) - vhod.OWN * vhod.V0
        ids = [x % 3, 3 + x % 9 // 3, 6 + x // 9]
        assert [list(bb[i][:2]) for i in ids] == [p["own"][0], p["own"][1], p["own"][2][2 * s[0] + s[1]]]


def test_translated():
    """Ситуации и вопросы приходят с сервера, поэтому общий поиск фраз по файлам их не видит."""
    said = {x for t, about, two in vhod.RULES for x in (t, about, *(y for q, o in two for y in (q, *o)))} | {y for q, o in vhod.TASTE for y in (q, *o)}
    for lang in ("en", "uk"):
        assert not (m := sorted(said - set(_dict(lang)))), m[:10]


def test_ask_friend_link():
    """Просьба гостя открывает у друга готовое приглашение: ссылка с моря известна приложению и серверу."""
    root = Path(vhod.__file__).parent.parent / "static"
    door = re.search(r"startapp=d-([a-z]+)-prosba", (root / "more" / "index.html").read_text(encoding="utf-8"))[1]
    app = (root / "nunu.html").read_text(encoding="utf-8")
    assert f'{door}:"/nunu?to={door}"' in app and f'get("to")==="{door}"' in app and door in nunu.DOORS
