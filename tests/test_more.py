"""Море на главной: настоящие бутылки гостю без входа, записка гостя ждёт Telegram и отдаётся один раз."""
import os
import re

os.environ.setdefault("BOT_TOKEN", "1:test")

from fastapi.testclient import TestClient  # noqa: E402

from app import config, more, nunu, pause  # noqa: E402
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


def _bottle(c, who, seed=5_000_000, s=(0, 1, 6)):
    return c.post("/nunu/api/game", headers=who, json={"name": "Марина", "seed": seed, "mode": "hero", "s": list(s), "bottle": True, "lv": 9}).json()["id"]


def test_shuffle_same_as_js():
    """Числа посчитаны функцией pick из static/nunu.html (node): разойдутся — гость увидит не те вопросы."""
    assert more._shuffle(5_000_000, 24) == [14, 19, 9, 23, 7, 8, 22, 17, 20, 11, 13, 12, 2, 15, 10, 0, 5, 16, 1, 4, 3, 18, 21, 6]


def test_guest_way(tmp_path, monkeypatch):
    c, sent = _cl(tmp_path, monkeypatch)
    a, b = init_data(1, "Марина"), init_data(2, "Гость")
    gid = _bottle(c, a)
    r = c.get("/more/bottles").json()
    assert len(r["bottles"]) == 1 and len(r["blank"]["q"]) == 3
    x = r["bottles"][0]
    assert (x["id"], x["name"]) == (gid, "Марина") and [q[2] for q in x["q"]] == [0, 1, None] and "owner" not in x
    n = {"gid": gid, "g": [0, 0, 6], "seed": x["seed"], "s": [1, 1, 0], "src": "tiktok1"}
    for bad in ({"s": [1, 1]}, {"s": [1, 1, 5]}, {"gid": "../../x"}, {"g": [0] * 40}, {"seed": -1}):
        assert c.post("/more/note", json=n | bad).status_code == 422
    t = c.post("/more/note", json=n).json()
    assert re.fullmatch(r"sea[0-9a-f]{16}", t["token"]) and t["link"].endswith("?startapp=" + t["token"])
    assert not sent  # до входа автору никто не пишет
    assert c.post("/nunu/api/sea/" + t["token"]).status_code == 401
    c.get("/nunu/api/state", headers=b | {"X-Src": "direct:nunu"})
    v = c.post("/nunu/api/sea/" + t["token"], headers=b).json()
    assert v == {"new": True, "gid": gid, "name": "Марина", "own": True} and [u for u, _ in sent] == [1]
    assert c.post("/nunu/api/sea/" + t["token"], headers=b).json() == {"new": False}  # ссылка живёт всё окно Telegram
    me = c.get("/nunu/api/game/" + gid, headers=b).json()
    assert me["my"]["g"] == [0, 0, 6] and me["s"] == [0, 1, 6]
    with nunu._db() as db:
        assert tuple(db.execute("SELECT src, door FROM sources WHERE tg_id=2").fetchone()) == ("tiktok1", "more")
        assert db.execute("SELECT s FROM games WHERE owner=2 AND bottle=1 AND lv=9").fetchone()[0] == "[1, 1, 0]"
        assert db.execute("SELECT data FROM guest_notes").fetchone()[0] == ""  # ответы гостя после переноса не храним
    assert len(c.get("/more/bottles").json()["bottles"]) == 2


def test_own_or_gone_bottle(tmp_path, monkeypatch):
    """Свою бутылку «понять» нельзя, снятую по жалобе — тоже; своя записка плывёт в любом случае."""
    c, sent = _cl(tmp_path, monkeypatch)
    a = init_data(1, "Марина")
    gid = _bottle(c, a)
    n = {"gid": gid, "g": [0, 0, 0], "seed": 7, "s": [0, 0, 0]}
    t = c.post("/more/note", json=n).json()["token"]
    assert c.post("/nunu/api/sea/" + t, headers=a).json() == {"new": True, "gid": None, "name": None, "own": True}
    with nunu._db() as db:
        db.execute("UPDATE games SET reported=1 WHERE id=?", (gid,))
    assert gid not in [b["id"] for b in c.get("/more/bottles").json()["bottles"]]
    t = c.post("/more/note", json=n).json()["token"]
    assert c.post("/nunu/api/sea/" + t, headers=init_data(2, "Гость")).json()["gid"] is None and not sent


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
