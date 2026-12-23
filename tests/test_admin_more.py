"""Вторая часть админки: ключ обязателен; настройки обмена, страниц и напоминаний действуют без перезапуска."""
import os
from datetime import date

os.environ.setdefault("BOT_TOKEN", "1:test")

from fastapi.testclient import TestClient  # noqa: E402

from app import admin_more, config, nunu, pause  # noqa: E402
from tests.test_nunu_server import init_data  # noqa: E402

K = {"X-Admin-Key": "k" * 20}


def test_admin_more(tmp_path, monkeypatch):
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    monkeypatch.setattr(config, "NUNU_ADMIN_KEY", "k" * 20)
    sent = []

    async def note(uid, text, url, **kw):
        sent.append(uid)
    monkeypatch.setattr(nunu, "_notify", note)
    c = TestClient(pause.app)
    a, b = init_data(1, "Антон"), init_data(2, "Боря")
    with nunu._db() as db:
        db.execute("INSERT INTO friends(a, b) VALUES(1, 2)")
    offer = {"kind": "give", "type": "thing", "title": "Кабачки", "how": "hours", "circle": "all"}
    assert c.post("/obmen/api/offer", json=offer, headers=a).status_code == 200
    assert sent == [2]  # Боря на мосту — узнал о предложении
    sent.clear()

    # правка своего: та же запись, отклики при ней; чужое не правится
    oid0 = c.get("/obmen/api/list", headers=a).json()["offers"][0]["id"]
    c.post(f"/obmen/api/offer/{oid0}/reply", json={}, headers=b)
    sent.clear()
    assert c.post(f"/obmen/api/offer/{oid0}/edit", json=offer | {"title": "Тыквы", "how": "swap"}, headers=b).status_code == 404
    assert c.post(f"/obmen/api/offer/{oid0}/edit", json=offer | {"title": "Тыквы", "how": "swap"}, headers=a).status_code == 200
    o = c.get("/obmen/api/list", headers=a).json()["offers"][0]
    assert (o["id"], o["title"], o["how"], o["replies"]) == (oid0, "Тыквы", "swap", 1) and sent == []

    assert c.get("/nunu/admin/api/x/funnel").status_code == 401
    gid = c.post("/nunu/api/game", json={"name": "Антон", "seed": 5, "mode": "duo", "s": [0] * 10, "g": [1] * 10},
                 headers=a).json()["id"]  # партии пишутся с bottle NULL — в воронке они должны считаться
    c.post(f"/nunu/api/game/{gid}/play", json={"name": "Боря", "s": [2] * 10, "g": [0] * 10}, headers=b)
    sent.clear()
    f = c.get("/nunu/admin/api/x/funnel", headers=K).json()
    assert dict(f["steps"])["Есть мост с другом"] == 2 and f["goal"]["want"] == 20 and len(f["weeks"]) == 8
    assert f["goal"]["have"] == 2 and f["weeks"][-1]["games"] == 1

    # обмен: выключили «Часами» и лимит 1 — форма и сервер слушаются сразу
    cfg = c.get("/nunu/admin/api/x/obmen", headers=K).json()["cfg"]
    r = c.put("/nunu/admin/api/x/obmen/cfg", json=cfg | {"hows": ["gift"], "max_open": 1, "h1": "Излишки"}, headers=K)
    assert r.json()["hows"] == ["gift"]
    assert c.post("/obmen/api/offer", json=offer | {"how": "gift"}, headers=a).status_code == 429  # лимит 1
    assert c.post("/obmen/api/offer", json=offer, headers=b).status_code == 422  # «Часами» выключено
    assert '"h1": "Излишки"' in c.get("/obmen").text
    oid = c.get("/nunu/admin/api/x/obmen", headers=K).json()["offers"][0]["id"]
    c.post(f"/nunu/admin/api/x/obmen/{oid}/hide", headers=K)
    assert c.get("/obmen/api/list", headers=b).json()["offers"] == []

    # люди и сообщение
    p = c.get("/nunu/admin/api/x/people", headers=K).json()["people"]
    assert {x["uid"]: x["bridges"] for x in p} == {1: 1, 2: 1}
    assert {x["uid"]: x["games"] for x in p} == {1: 1, 2: 0}
    assert c.post("/nunu/admin/api/x/people/2/msg", json={"text": "Привет"}, headers=K).json()["ok"] and sent == [2]

    # рассылка: пробное без ID — нельзя; с ID — одно сообщение
    assert c.post("/nunu/admin/api/x/bc", json={"text": "x", "test": True}, headers=K).status_code == 422
    assert c.post("/nunu/admin/api/x/bc", json={"text": "x", "test": True, "uid": 1}, headers=K).json()["count"] == 1
    assert c.get("/nunu/admin/api/x/bc", headers=K).json()["counts"]["bridged"] == 2

    # страницы: правка поверх кода, пустое — назад к коду
    c.put("/nunu/admin/api/x/pages/uchastok", json={"h1": "Мой участок онлайн"}, headers=K)
    assert "Мой участок онлайн" in c.get("/uchastok").text
    c.put("/nunu/admin/api/x/pages/uchastok", json={}, headers=K)
    assert "Мой участок онлайн" not in c.get("/uchastok").text
    # превью черновика: видно в админке, на сайте — нет
    assert "Черновик заголовка" in c.post("/nunu/admin/api/x/pages/manifest/preview", json={"h1": "Черновик заголовка"}, headers=K).text
    assert "Черновик заголовка" not in c.get("/manifest").text
    assert c.post("/nunu/admin/api/x/pages/manifest/preview", json={}).status_code == 401
    assert "Обмен черновик" in c.post("/nunu/admin/api/x/obmen/preview", json={"hows": ["gift"], "types": ["food"], "h1": "Обмен черновик"}, headers=K).text

    # напоминания: частота сада идёт в reminders_due
    assert c.put("/nunu/admin/api/x/remind", json={"hour": 9, "garden_every": 3, "on": True}, headers=K).json()["garden_every"] == 3
    assert admin_more.get("remind")["hour"] == 9
    nunu.reminders_due(date.today(), garden_every=3)

    # копия базы — настоящий SQLite
    r = c.get("/nunu/admin/api/x/backup", headers=K)
    assert r.status_code == 200 and r.content[:15] == b"SQLite format 3"
    assert "db_mb" in c.get("/nunu/admin/api/x/sys", headers=K).json()


def test_pages_menu_and_doors(tmp_path, monkeypatch):
    """18.12: меню, странички /pro-… и мосты главной правятся в админке; старая главная переносится как была."""
    from app import landing, nunu_admin
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    monkeypatch.setattr(config, "NUNU_ADMIN_KEY", "k" * 20)
    nunu_admin._cache.pop("lp", None)
    c = TestClient(pause.app)
    assert c.put("/nunu/admin/api/x/menu", json={"text": "/ Главная\n/opros Доверие"}, headers=K).status_code == 200
    m = c.get("/manifest").text
    assert "<a href=\"/opros\">Доверие</a>" in m and ">От автора</a>" not in m.split("</header>")[0]
    assert c.put("/nunu/admin/api/x/menu", json={"text": "плохо"}, headers=K).status_code == 422
    assert c.put("/nunu/admin/api/x/pages/pro-sad", json={"t": "Сад", "pts": "Раз\nДва"}, headers=K).status_code == 200
    t = c.get("/pro-sad").text
    assert "<h1>Сад</h1>" in t and "<li>Раз</li><li>Два</li>" in t
    assert "pro-sad" in c.get("/nunu/admin/api/x/pages", headers=K).json()["pages"]
    # старая опубликованная главная: «Мир» и «Свет» → «Опрос доверия» первым, «Свет» скрыт галочкой
    old = landing.default()
    old.pop("v")
    old["doors"]["items"] = [{"t": "Обмен", "d": "", "img": "", "u": "/obmen"}, {"t": "Мир", "d": "", "img": "", "u": "/mir"},
                             {"t": "Свет", "d": "", "img": "", "u": "/svet"}]
    it = landing.norm(old)["doors"]["items"]
    assert [(x["u"], bool(x.get("off"))) for x in it] == [("/opros", False), ("/nunu?to=trust", False), ("/obmen", False), ("/svet", True)]
    it[0]["t"] = "Мой мост"  # правка из админки больше не перебивается кодом
    h = landing.render(landing.norm({**old, "doors": {**old["doors"], "items": it}, "v": 2}))
    assert "Мой мост" in h and ">Свет<" not in h


def test_i18n_check(tmp_path, monkeypatch):
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    monkeypatch.setattr(config, "NUNU_ADMIN_KEY", "k" * 20)
    c = TestClient(pause.app)
    assert c.post("/nunu/admin/api/x/i18n-check", json={"texts": ["Обмен"]}).status_code == 401
    r = c.post("/nunu/admin/api/x/i18n-check", headers=K,
               json={"texts": ["Обмен", "Зюзюка бемоль квакает", "Обмен\n\nЗюзюка бемоль", "JoyDAO"]}).json()
    assert r["en"] == [True, False, False, True] and r["uk"] == [True, False, False, True]
    # статья в HTML: проверяется текст между тегами, как его переводит сайт
    r = c.post("/nunu/admin/api/x/i18n-check", headers=K,
               json={"texts": ['<p>Спасибо, что заглянули сюда.</p>\n<p class="src">С теплом,<br>Автор JoyDAO</p>', "<p><b>Зюзюка бемоль</b></p>"]}).json()
    assert r["en"] == [True, False] and r["uk"] == [True, False]
