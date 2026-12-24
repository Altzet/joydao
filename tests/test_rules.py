"""Свод правил: страница на сайте, короткая версия в игре, рассылка тем, кто ещё не принял (один раз)."""
import os

os.environ.setdefault("BOT_TOKEN", "1:test")

from fastapi.testclient import TestClient  # noqa: E402

from app import config, nunu, pause, rules  # noqa: E402
from tests.test_nunu_server import init_data  # noqa: E402


def test_rules(tmp_path, monkeypatch):
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    monkeypatch.setattr(config, "NUNU_ADMIN_KEY", "k" * 24)
    sent = []

    async def note(uid, text, url, **kw):
        sent.append(uid)
    monkeypatch.setattr(nunu, "_notify", note)
    monkeypatch.setattr(rules.asyncio, "sleep", lambda s: __import__("asyncio").sleep(0))
    c = TestClient(pause.app)
    r = c.get("/rules", follow_redirects=False)  # с 30.11 правила — своя страница, манифест ссылается на неё
    assert r.status_code == 200 and "<h1>Свод правил JoyDAO</h1>" in r.text and "Жалобы и нарушения" in r.text and 'id="doverie"' in r.text and 'href="#zhaloby"' in r.text
    assert 'href="/manifest"' in r.text and 'rel="canonical" href="https://' in r.text and r.text.count("<h1>") == 1
    p = c.get("/manifest")
    assert "путь от дефицита к изобилию" in p.text and 'class="r mf"' in p.text and 'href="/rules"' in p.text and "Жалобы и нарушения" not in p.text
    assert 'location.replace("/rules?m=1"' in p.text  # старые ссылки уводят на /rules, мимо запомненного браузером 301
    assert c.get("/rules?m=1").status_code == 200
    assert "window.NUNU_RULES=" in c.get("/nunu").text
    assert 'href="/manifest"' in c.get("/o-joydao").text and 'href="/rules"' not in c.get("/o-joydao").text

    c.put("/nunu/api/state", json={"data": {"nunu-prefs": {"rules": {"v": rules.RULES_V}}}}, headers=init_data(1, "Принял"))
    c.put("/nunu/api/state", json={"data": {"nunu-prefs": {}}}, headers=init_data(2, "Старый"))
    h = {"X-Admin-Key": "k" * 24}
    s = c.get("/nunu/admin/api/rules", headers=h).json()
    assert (s["total"], s["ok"], s["todo"]) == (2, 1, 1)
    assert c.post("/nunu/admin/api/rules/broadcast", headers=h).json() == {"ok": True, "count": 1}
    assert sent == [2]
    assert c.get("/nunu/admin/api/rules", headers=h).json()["todo"] == 0  # второй раз тому же не шлём


def test_seo(tmp_path, monkeypatch):
    """robots, sitemap, canonical, микроразметка, честная 404 вместо копии главной."""
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    from app import nunu_admin
    nunu_admin._cache.pop("lp", None)  # лендинг мог закэшироваться в других тестах
    c = TestClient(pause.app)
    r = c.get("/robots.txt").text
    assert "Disallow: /nunu" in r and "sitemap.xml" in r
    assert "/manifest</loc>" in c.get("/sitemap.xml").text and "/rules</loc>" in c.get("/sitemap.xml").text
    h = c.get("/o-joydao").text
    assert 'rel="canonical"' in h and '"@type": "Organization"' in h and '"FAQPage"' in h
    assert c.get("/chto-ugodno").status_code == 404 and c.get("/").status_code == 200
    assert 'name="robots" content="noindex"' in c.get("/nunu").text


def test_og(tmp_path, monkeypatch):
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    c = TestClient(pause.app)
    r = c.get("/og.png")
    assert r.status_code == 200 and r.content[:3] == b"\xff\xd8\xff"  # старый адрес — новая картинка JoyDAO (JPEG)
    assert '/img/og-joydao2.jpg"' in c.get("/").text and c.get("/img/og-joydao2.jpg").status_code == 200


def test_seo_pages(tmp_path, monkeypatch):
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    c = TestClient(pause.app)
    for slug, word in (("uchastok", "Планировщик дачного участка"), ("esli-to", "если — то")):
        r = c.get(f"/{slug}")
        assert r.status_code == 200 and word in r.text and f'/{slug}"' in r.text and '"FAQPage"' in r.text
        assert f"/{slug}</loc>" in c.get("/sitemap.xml").text
    assert c.get("/img/uchastok-3d.webp").status_code == 200 and c.get("/img/../app/config.py").status_code == 404
    assert 'href="/uchastok"' in c.get("/").text and 'href="/manifest"' in c.get("/").text
    assert "Манифест JoyDAO — мосты доверия" in c.get("/manifest").text


def test_head():
    c = TestClient(pause.app)
    for u in ("/sitemap.xml", "/robots.txt", "/", "/uchastok", "/manifest"):
        assert c.head(u).status_code == 200, u
    assert c.head("/net-takoy").status_code == 404


def test_favicon():
    c = TestClient(pause.app)
    r = c.get("/favicon.ico")
    assert r.status_code == 200 and r.headers["content-type"] == "image/x-icon"
    assert c.get("/favicon.svg").text.startswith("<svg")
    assert 'href="/favicon.ico"' in c.get("/").text


def test_ugadai_door_opens_game_for_guest():
    """Дверь «Взаимопонимание»: та же игра, гость начинает без входа."""
    r = TestClient(pause.app).get("/ugadai")
    assert r.status_code == 200 and "Попробовать сразу" in r.text and "guestSave" in r.text
    assert 'rel="canonical" href="https://joydao.org/pro-ugadai"' in r.text  # в поиске — статья про игру
    assert 'rel="canonical" href="https://joydao.org/en/pro-ugadai"' in TestClient(pause.app).get("/en/ugadai").text


def test_sad_door_opens_garden_for_guest():
    """Дверь «Сад намерений»: та же страница, гость сразу сажает семя."""
    r = TestClient(pause.app).get("/sad")
    assert r.status_code == 200 and "stepWeek(\"\")" in r.text


def test_blizhe_door_for_couples():
    """Дверь «Узнай ближе»: гость отвечает за близкого, ссылку шлёт после входа."""
    r = TestClient(pause.app).get("/blizhe")
    assert r.status_code == 200 and "pairGuest" in r.text and "function pairWho(" in r.text


def test_trailing_slash_redirects():
    """/obmen/ → 301 /obmen (и на /en/, /uk/); корень и /en/ — как были."""
    c = TestClient(pause.app)
    for a, b in (("/obmen/", "/obmen"), ("/svet/", "/svet"), ("/en/uchastok/", "/en/uchastok"), ("/obmen/?x=1", "/obmen?x=1")):
        r = c.get(a, follow_redirects=False)
        assert r.status_code == 301 and r.headers["location"] == b
    assert c.get("/", follow_redirects=False).status_code == c.get("/en/", follow_redirects=False).status_code == 200
    assert c.get("/a\\b/", follow_redirects=False).status_code == 404  # странные адреса не перенаправляем


def test_mir_has_h1():
    assert "<h1" in TestClient(pause.app).get("/mir").text
