"""Опрос доверия (app/opros.py): голос только с Telegram, один на аккаунт, страна один раз, уровень и карта."""
import os

os.environ.setdefault("BOT_TOKEN", "1:test")

from fastapi.testclient import TestClient  # noqa: E402

from app import nunu, opros, pause  # noqa: E402
from tests.test_nunu_server import init_data  # noqa: E402


def test_opros_flow(tmp_path, monkeypatch):
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    cl = TestClient(pause.app)
    A, B = init_data(1, "Аня"), init_data(2, "Олег")
    assert cl.get("/opros").status_code == 200 and "policiya" in cl.get("/opros").text
    assert cl.get("/opros/policiya").status_code == 200 and cl.get("/opros/net-takogo").status_code == 404
    assert cl.post("/opros/api/policiya/golos", json={"v": 1}).status_code == 401  # без Telegram не голосуют
    d = cl.post("/opros/api/policiya/golos", json={"v": 1}, headers=A).json()
    assert d["n"] == 1 and d["me"] == {"v": 1, "cc": None}  # страну ещё не спрашивали
    d = cl.post("/opros/api/policiya/golos", json={"v": 4, "cc": "UA"}, headers=A).json()  # передумала: голос меняется
    assert d["n"] == 1 and d["v"] == [0, 0, 0, 1] and d["cc"] == {"UA": [0, 0, 0, 1]}
    d = cl.post("/opros/api/policiya/golos", json={"v": 2, "cc": "-"}, headers=B).json()  # без страны — только в общий итог
    assert d["n"] == 2 and d["cc"][""] == [0, 1, 0, 0] and d["me"]["cc"] == ""
    assert opros.lvl(d["v"]) == -25 and opros.pct(d["v"]) == 50 and opros.zone(-25)[1] == "среднее"
    assert cl.post("/opros/api/policiya/golos", json={"v": 1, "cc": "ZZ"}, headers=B).status_code == 422
    assert cl.get("/opros/karta.json").json()["UA"].startswith("M")
    assert cl.get("/opros/api/_mine", headers=A).json() == {"policiya": 4} and cl.get("/opros/api/_mine").json() == {}  # отвеченные — вниз


def test_find_country():
    assert opros.find("германия") == ["DE"] and opros.find("USA") == ["US"] and opros.find("Англия") == ["GB"]
    assert opros.find("Україна") == ["UA"] and "AT" in opros.find("Авс") and opros.find("ыыы") == []


def test_opros_languages_and_seo(tmp_path, monkeypatch):
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    cl = TestClient(pause.app)
    en = cl.get("/en/opros/policiya").text
    assert "<h1>Do you trust police officers?</h1>" in en and "Why it matters" in en and "zakon.rada.gov.ua/laws/show/580-19" in en
    assert 'hreflang="uk" href="https://joydao.org/uk/opros/policiya"' in en and '<html lang="en">' in en
    assert "Чи довіряєте ви суддям?" in cl.get("/uk/opros").text
    assert 'content="noindex,follow"' in en and 'content="noindex' not in cl.get("/opros").text  # мало ответов — не в индекс, хаб — в индексе
    assert '<meta name="description" content="Do you trust police officers? Answer in Telegram' in en
    sm = cl.get("/sitemap.xml").text
    assert all(f"/{l}opros<" in sm for l in ("", "uk/", "en/")) and "/opros/hochu<" not in sm
    for i in range(1, 4):
        cl.post("/opros/api/hochu/golos", json={"v": 1}, headers=init_data(i, "Аня"))
    assert all(f"/{l}opros/hochu<" in cl.get("/sitemap.xml").text for l in ("", "uk/", "en/"))
    t = cl.get("/opros/hochu").text
    assert "noindex" not in t and "ответов: 3." not in t  # 19.12: уровень в описании — только когда ответов больше 100
    with nunu._db() as c:  # голос — это и визит
        assert c.execute("SELECT COUNT(*) FROM visit_days").fetchone()[0] == 3
    assert len(opros.POLLS) >= 20 and all(len(p["q"]) == len(p["why"]) == 3 and p["src"] for p in opros.POLLS.values())
    assert all(opros.BT[l].keys() == opros.BT["ru"].keys() for l in opros.LANGS)
    assert opros.name("UA", "en") == "Ukraine" and opros.name("UA", "uk") == "Україна"


def test_professions_rename_keeps_votes_and_ranking(tmp_path, monkeypatch):
    """18.12: опросы о профессиях — старый вопрос в базе переименовывается (голоса те же), рейтинг от уважения до позора."""
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    assert opros.MALO == 101  # 19.12: балл и место — только когда ответов больше 100
    monkeypatch.setattr(opros, "MALO", 3)  # в тесте порог маленький, чтобы не голосовать 101 раз
    with opros.closing(opros._db()) as c, c:
        c.execute("UPDATE opros SET q='Доверяете ли вы полиции?', q_uk='Свій переклад', q_en='Do you trust the police?' WHERE slug='policiya'")
        c.execute("UPDATE opros SET q='Свой вопрос из админки' WHERE slug='sud'")
    opros._seeded.clear()
    cl = TestClient(pause.app)
    A, B = init_data(1, "Аня"), init_data(2, "Олег")
    cl.post("/opros/api/policiya/golos", json={"v": 4, "cc": "UA"}, headers=A)
    cl.post("/opros/api/mediki/golos", json={"v": 1}, headers=A)
    cl.post("/opros/api/mediki/golos", json={"v": 2}, headers=B)
    with opros.closing(opros._db()) as c:
        q = {p["slug"]: p for p in opros.polls(c)}
        assert q["policiya"]["q"] == "Доверяете ли вы полицейским?" and q["policiya"]["q_en"] == "Do you trust police officers?" and q["policiya"]["q_uk"] == "Свій переклад"
        assert q["sud"]["q"] == "Свой вопрос из админки"  # правку из админки не трогаем
        assert [opros.group(p) for p in opros.polls(c)][0] == "gos" and opros.group(opros.polls(c)[-1]) == ""
    t = cl.get("/opros").text
    assert "Рейтинг профессий: от уважения до позора" in t and '<summary class="gh">Государство <span class="mut">' in t
    r = t.split('id="rate"')[1].split("</section>")[0]
    assert r.index("Врачи и медсёстры") < r.index("Полицейские") and "Друзья" not in r and "Пока без ответов: Чиновники" in r
    assert "−100" not in r and "мало ответов" in r  # пока ответов меньше MALO — без балла
    for i in (3, 4):
        cl.post("/opros/api/policiya/golos", json={"v": 4}, headers=init_data(i, "Ещё"))
    r = cl.get("/opros").text.split('id="rate"')[1].split("</section>")[0]
    assert "−100" in r and "позор" in r.split("</h2>")[1]
    assert "Professions ranked: from respect to shame" in cl.get("/en/opros").text
    assert 'id="wmap"' in t and '"slug": "mediki"' in t and "Trust in professions by country" in cl.get("/en/opros").text


def test_geo_country(tmp_path, monkeypatch):
    """18.12: страна по IP — подсказка для карты и выбора страны."""
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    from app import geo
    assert geo.country("8.8.8.8") == "US" and geo.country("193.166.3.1") == "FI" and geo.country("::ffff:8.8.8.8") == "US"
    assert geo.country("127.0.0.1") == geo.country("10.0.0.1") == geo.country("") == geo.country("bad") == ""
    cl = TestClient(pause.app)
    assert '"geo": "FI"' in cl.get("/opros", headers={"X-Real-IP": "193.166.3.1"}).text
    assert '"geo": ""' in cl.get("/opros/policiya").text
