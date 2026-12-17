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
