"""Уровень доверия (app/doverie.py): подтверждают оба, рост по разным людям, срыв по вине снижает."""
import os
from contextlib import closing

os.environ.setdefault("BOT_TOKEN", "1:test")

from fastapi.testclient import TestClient  # noqa: E402

from app import doverie, nunu, pause  # noqa: E402
from tests.test_nunu_server import init_data  # noqa: E402


def _deed(c, pid, a, b):
    c.execute("INSERT INTO deed_calls(pid, by, to_id, text, ans) VALUES(?,?,?,?, 'y')", (pid, a, b, "Дело " + pid))


def _tr(uid):
    with closing(nunu._db()) as c:
        return doverie.trust(c, uid)


def test_trust_rules(tmp_path, monkeypatch):
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    with closing(nunu._db()) as c, c:
        for i, (a, b) in enumerate([(1, 2), (1, 2), (1, 3), (1, 4), (4, 5), (1, 6), (1, 7)]):
            _deed(c, f"p{i}", a, b)
        c.executemany("INSERT INTO users(tg_id, name) VALUES(?, ?)", [(1, "Аня"), (2, "Олег"), (6, "Петя"), (7, "Боря")])

    assert _tr(1) == {"lv": 0, "name": "🌱 Новый", "done": 0, "total": 0, "people": 0, "pts": 0, "joy": 0, "last": "", "next": 1}
    doverie.mark(1, 2, "p0", "ok")
    assert _tr(1)["done"] == 0  # отметил один — ждём второго
    with closing(nunu._db()) as c, c:  # второй молчит 14 дней, а дело он принимал — значит, получилось
        c.execute("UPDATE outcomes SET at=datetime('now', '-15 days') WHERE pid='p0'")
    assert _tr(1)["done"] == 1
    text, out = doverie.mark(9, 2, "p0", "ok")  # чужой человек отметить чужое дело не может
    assert "уже не найти" in text and not out
    _, out = doverie.mark(2, 1, "p0", "ok")
    assert _tr(1)["done"] == 1 and _tr(1)["pts"] == 0.5  # Олег связан только с Аней — замкнутая пара ×0,5
    for pid, a, b in [("p1", 1, 2), ("p1", 2, 1), ("p2", 1, 3), ("p2", 3, 1), ("p3", 1, 4), ("p3", 4, 1),
                      ("p4", 4, 5), ("p4", 5, 4)]:
        doverie.mark(a, b, pid, "ok")
    t = _tr(1)  # Олег: (1 + 0,25) × 0,5; Боб(3) — замкнутый ×0,5; Дина(4) делала дела и с 5 — полный балл
    assert (t["done"], t["total"], t["people"], t["pts"], t["lv"]) == (4, 4, 3, 2.125, 1)
    assert doverie.line(t) == "👣 Тропинка · 2,12 JOY · 4 из 4 дел · с 3 людьми"

    # «Сорвалось из-за Пети»: Пете вопрос, согласился — ему −3; «Было иначе» у Бори — спор, баллы никому
    _, out = doverie.mark(1, 6, "p5", "fail", "you")
    assert out[0][0] == 6 and "Так и было?" in out[0][1] and out[0][2][0][1] == "tr:ag:p5"
    text, _, _ = doverie.bot_button("tr:ag:p5", 6)
    assert "честность" in text and _tr(6)["pts"] == -3 and _tr(6)["total"] == 1 and _tr(1)["total"] == 4
    doverie.mark(1, 7, "p6", "fail", "you")
    doverie.bot_button("tr:di:p6", 7)
    assert _tr(7)["pts"] == 0 and _tr(7)["total"] == 0
    # бот: «Сорвалось» → вопрос о причине с кнопками; «из-за меня» — −1
    text, more, _ = doverie.bot_button("tr:fl:p6", 7)
    assert text == "Что помешало?" and more[2] == ("Из-за Аня", "tr:yo:p6")


def test_old_deeds_and_api(tmp_path, monkeypatch):
    """Прошлые отмеченные дела засчитаны; «Получилось» через /deed пишет второму «А у тебя как?»."""
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    sent = []

    async def quiet(*a, **kw):
        sent.append((a, kw))
    monkeypatch.setattr(nunu, "_notify", quiet)
    import sqlite3
    raw = sqlite3.connect(tmp_path / "n.db")
    raw.executescript(nunu.SCHEMA)
    raw.execute("INSERT INTO deeds(a, b, n) VALUES(1, 2, 2)")
    raw.commit()
    raw.close()
    assert _tr(1)["done"] == 2 and _tr(2)["done"] == 2

    c, anton, evgen = TestClient(pause.app), init_data(1, "Антон"), init_data(2, "Евген")
    with closing(nunu._db()) as db, db:
        _deed(db, "q1", 1, 2)
    c.post("/nunu/api/friend/2/deed", json={"pid": "q1"}, headers=anton)
    assert sent[-1][0][0] == 2 and "А у тебя как?" in sent[-1][0][1] and sent[-1][1]["btns"][0][1] == "tr:ok:q1"
    r = c.post("/nunu/api/friend/1/outcome", json={"pid": "q1", "res": "fail", "why": "me"}, headers=evgen).json()
    assert "честность" in r["text"] and _tr(2)["total"] == 3
    assert c.get("/nunu/api/trust/2", headers=anton).json()["done"] == 2
    # 18.12: число JOY видно только себе (и партнёрам — через /world и бота), чужим — только ступень
    assert "joy" not in c.get("/nunu/api/trust/2", headers=anton).json()
    me = c.get("/nunu/api/trust/0", headers=evgen).json()
    assert me["joy"] == round(me["pts"], 2) and me["last"] and "JOY" in doverie.line(me)
    assert c.post("/nunu/api/friend/1/outcome", json={"pid": "q1", "res": "ok", "why": "me"}, headers=evgen).status_code == 422
