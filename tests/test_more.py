"""Море на главной: записка гостя ждёт Telegram и отдаётся один раз."""
import json
import os
import re

os.environ.setdefault("BOT_TOKEN", "1:test")

from fastapi.testclient import TestClient  # noqa: E402

from app import config, more, nunu, pause, vhod  # noqa: E402
from tests.test_i18n_web import ROOT, _dict, _phrases  # noqa: E402
from tests.test_nunu_server import init_data  # noqa: E402


def _cl(tmp_path, monkeypatch):
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    monkeypatch.setattr(config, "NUNU_ADMIN_KEY", "k" * 20)
    sent = []

    async def note(uid, text, url, **kw):
        sent.append((uid, text))
    monkeypatch.setattr(nunu, "_notify", note)
    return TestClient(pause.app), sent


def passed(c, headers=None):
    """Пройти тест входа: пропуск и вопросы для своей записки."""
    fit = {o[0] for _, _, two in vhod.RULES for _, o in two}
    v = c.get("/more/vhod", headers=headers).json()
    return c.post("/more/vhod", json={"t": v["t"], "a": [next(i for i, x in enumerate(o) if x in fit) for _, o in v["q"]]}, headers=headers).json()


def test_guest_way(tmp_path, monkeypatch):
    c, sent = _cl(tmp_path, monkeypatch)
    b = init_data(2, "Гость")
    n = {"t": passed(c)["pass"], "s": [1, 1, 0], "src": "tiktok1"}
    for bad in ({"s": [1, 1]}, {"s": [1, 1, 5]}, {"t": "p.1.000.x"}):
        assert c.post("/more/note", json=n | bad).status_code == 422
    t = c.post("/more/note", json=n).json()
    assert re.fullmatch(r"sea[0-9a-f]{16}", t["token"]) and t["link"].endswith("?startapp=" + t["token"])
    assert c.post("/nunu/api/sea/" + t["token"]).status_code == 401
    c.get("/nunu/api/state", headers=b | {"X-Src": "direct:nunu"})
    assert c.get("/nunu/api/world", headers=b).status_code == 403
    assert c.post("/nunu/api/sea/" + t["token"], headers=b).json() == {"new": True, "gid": None, "name": None, "own": True}
    assert c.post("/nunu/api/sea/" + t["token"], headers=b).json() == {"new": False}  # ссылка живёт всё окно Telegram
    assert c.get("/nunu/api/world", headers=b).status_code == 200  # теперь участник
    with nunu._db() as db:
        assert tuple(db.execute("SELECT src, door FROM sources WHERE tg_id=2").fetchone()) == ("tiktok1", "more")
        assert tuple(db.execute("SELECT s, seed >= ? FROM games WHERE owner=2 AND bottle=1 AND lv=9", (vhod.OWN * vhod.V0,)).fetchone()) == ("[1, 1, 0]", 1)
        assert db.execute("SELECT data FROM guest_notes").fetchone()[0] == ""  # ответы гостя после переноса не храним
        assert db.execute("SELECT how FROM members WHERE uid=2").fetchone()[0] == "test"


def test_note_before_vhod(tmp_path, monkeypatch):
    """Записка, брошенная до 25.12: ответ уходит автору бутылки, гость — участник, хотя теста тогда не было."""
    c, sent = _cl(tmp_path, monkeypatch)
    a, b, t = init_data(1, "Марина"), init_data(2, "Гость"), "sea" + "a" * 16
    with nunu._db() as db:
        vhod.admit(db, 1, "old")
    gid = c.post("/nunu/api/game", headers=a, json={"name": "Марина", "seed": 5, "mode": "hero", "s": [0, 1, 6], "bottle": True, "lv": 9}).json()["id"]
    with more._c() as db:
        db.execute("INSERT INTO guest_notes(token, data) VALUES(?, ?)", (t, json.dumps({"gid": gid, "g": [0, 0, 6], "seed": 5, "s": [1, 1, 0], "src": ""})))
    assert c.post("/nunu/api/sea/" + t, headers=b).json() == {"new": True, "gid": gid, "name": "Марина", "own": True}
    assert [u for u, _ in sent] == [1] and c.get("/nunu/api/world", headers=b).status_code == 200


def test_page_and_switch(tmp_path, monkeypatch):
    c, _ = _cl(tmp_path, monkeypatch)
    h = c.get("/").text
    assert 'id="sea"' in h and "<title>" in h and 'rel="canonical" href="https://joydao.org/"' in h and 'href="/manifest"' in h
    assert not re.search(r"<!--(HEAD|LINKS|TG)-->|%(FILES|BOT|BOTID)%", h) and "FAQPage" not in h
    old = c.get("/o-joydao").text
    assert 'id="sea"' not in old and 'rel="canonical" href="https://joydao.org/o-joydao"' in old and "/o-joydao<" in c.get("/sitemap.xml").text
    assert "<title>About JoyDAO" in c.get("/en/o-joydao").text and 'lang="en"' in c.get("/en/").text
    for u in re.findall(r'"(/more/[^"]+)"', h):
        r = c.get(u)
        assert r.status_code == 200 and "max-age" in r.headers["cache-control"], u
    assert c.get("/more/three.js").headers["content-encoding"] == "gzip" and c.get("/more/index.html").status_code == 404
    assert "./three.js?v=" in c.get("/more/sea.js").text
    k = {"X-Admin-Key": "k" * 20}
    assert c.put("/nunu/admin/api/x/more", json={"on": False}).status_code == 401
    assert c.put("/nunu/admin/api/x/more", json={"on": False}, headers=k).json() == {"on": False}
    assert 'id="sea"' not in c.get("/").text and c.get("/o-joydao", follow_redirects=False).headers["location"] == "/"


def test_translated():
    s = re.sub(r"(?m)(?<![:'\"])//.*$", "", (ROOT / "static" / "more" / "index.html").read_text(encoding="utf-8"))
    s = re.sub(r'<details class="pick".*?</details>', "", s)  # названия языков не переводим
    for lang in ("en", "uk"):
        d = _dict(lang)
        assert not (m := sorted(p for p in _phrases(s) if p not in d)), m[:10]
