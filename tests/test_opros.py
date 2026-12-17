"""Мост доверия (app/opros.py): голос только с Telegram, один на аккаунт, страна один раз, уровень и карта."""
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


def test_find_country():
    assert opros.find("германия") == ["DE"] and opros.find("USA") == ["US"] and opros.find("Англия") == ["GB"]
    assert opros.find("Україна") == ["UA"] and "AT" in opros.find("Авс") and opros.find("ыыы") == []


def test_opros_languages_and_seo(tmp_path, monkeypatch):
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    cl = TestClient(pause.app)
    en = cl.get("/en/opros/policiya").text
    assert "<h1>Do you trust the police?</h1>" in en and "Why it matters" in en and "zakon.rada.gov.ua/laws/show/580-19" in en
    assert 'hreflang="uk" href="https://joydao.org/uk/opros/policiya"' in en and '<html lang="en">' in en
    assert "Чи довіряєте ви судам?" in cl.get("/uk/opros").text
    sm = cl.get("/sitemap.xml").text
    assert all(f"/{l}opros/hochu<" in sm for l in ("", "uk/", "en/"))
    assert len(opros.POLLS) >= 20 and all(len(p["q"]) == len(p["why"]) == 3 and p["src"] for p in opros.POLLS.values())
    assert all(opros.BT[l].keys() == opros.BT["ru"].keys() for l in opros.LANGS)
    assert opros.name("UA", "en") == "Ukraine" and opros.name("UA", "uk") == "Україна"
