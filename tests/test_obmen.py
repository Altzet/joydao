"""Обмен: кто видит предложение (мосты / друзья друзей / все), отклик один раз, закрыть может только автор."""
import os

os.environ.setdefault("BOT_TOKEN", "1:test")

from fastapi.testclient import TestClient  # noqa: E402

from app import nunu, pause  # noqa: E402
from tests.test_nunu_server import init_data  # noqa: E402


def test_obmen(tmp_path, monkeypatch):
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    sent = []

    async def note(uid, text, url, **kw):
        sent.append((uid, text))
    monkeypatch.setattr(nunu, "_notify", note)
    monkeypatch.setattr(nunu, "_bg", lambda coro: coro.close() or sent.append("bg"))
    c = TestClient(pause.app)
    anton, boria, olia, chuzhoy = (init_data(i, n) for i, n in ((1, "Антон"), (2, "Боря"), (3, "Оля"), (4, "Чужой")))
    with nunu._db() as db:  # мосты: Антон — Боря — Оля
        db.executemany("INSERT INTO friends(a, b) VALUES(?, ?)", [(1, 2), (2, 3)])

    offer = {"kind": "give", "type": "food", "title": "Кабачки", "how": "gift", "circle": "bridge"}
    ids = {cir: c.post("/obmen/api/offer", json=offer | {"circle": cir}, headers=anton).json()["id"]
           for cir in ("bridge", "fof", "all")}
    assert sent == ["bg"]  # мост у Антона один (Боря) — и весть ему одна за день, хоть предложений три
    with nunu._db() as db:
        assert [r[0] for r in db.execute("SELECT tg_id FROM reminders WHERE kind='ob:1'")] == [2]
    sent.clear()
    seen = lambda h: {o["circle"] for o in c.get("/obmen/api/list", headers=h).json()["offers"]}  # noqa: E731
    assert seen(boria) == {"bridge", "fof", "all"}
    assert seen(olia) == {"fof", "all"}
    assert seen(chuzhoy) == {"all"}
    guest = c.get("/obmen/api/list").json()  # гость без входа: только «всем», без имени, ника и места
    assert guest["me"] is None and [o["circle"] for o in guest["offers"]] == ["all"]
    assert guest["offers"][0]["name"] == "Участник" and not guest["offers"][0]["username"] and not guest["offers"][0]["place"]
    assert c.post(f"/obmen/api/offer/{ids['all']}/reply", json={}).status_code == 401
    assert c.post("/obmen/api/offer", json=offer | {"circle": "x"}, headers=anton).status_code == 422

    assert c.post(f"/obmen/api/offer/{ids['bridge']}/reply", json={}, headers=olia).status_code == 404  # не её круг
    assert c.post(f"/obmen/api/offer/{ids['fof']}/reply", json={"text": "заберу"}, headers=olia).json() == {"ok": True}
    assert c.post(f"/obmen/api/offer/{ids['fof']}/reply", json={}, headers=olia).json()["again"]  # второй раз — без письма
    assert sent == ["bg"]
    # обмен — общее дело: у Оли оно уже в саду, Антону — приглашение с кнопками; принял — и у него в саду
    seed = c.get("/nunu/api/state", headers=olia).json()["inbox"][0]
    assert seed["fid"] == 1 and seed["by"] == 3 and "Кабачки" in seed["r"]
    reply, note = nunu.deed_answer("jd:y:" + seed["pid"], 1)
    assert note[0] == 3 and "Антон принял общее дело" in note[1]
    mine_seed = c.get("/nunu/api/state", headers=anton).json()["inbox"][0]
    assert mine_seed["pid"] == seed["pid"] and mine_seed["fid"] == 3
    mine = {o["id"]: o for o in c.get("/obmen/api/list", headers=anton).json()["offers"]}
    assert mine[ids["fof"]]["replies"] == 1 and mine[ids["fof"]]["rel"] == "me"

    assert c.post(f"/obmen/api/offer/{ids['all']}/close", headers=chuzhoy).status_code == 404
    assert c.post(f"/obmen/api/offer/{ids['all']}/close", headers=anton).status_code == 200
    assert seen(chuzhoy) == set()
    assert "{{PLAY}}" not in c.get("/obmen").text
    c.put("/nunu/api/state", json={"data": {"nunu-prefs": {"theme": "light", "acc": "coral", "fs": 1}}}, headers=boria)
    assert c.get("/obmen/api/list", headers=boria).json()["prefs"] == {"theme": "light", "acc": "coral", "fs": 1}


def test_site_login(tmp_path, monkeypatch):
    """На сайте: вход виджетом Telegram — подпись ключом sha256(токена), протухает через LOGIN_DAYS."""
    import hashlib, hmac, json, time
    from urllib.parse import quote
    from app import config
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    c = TestClient(pause.app)

    def login(uid, name, ago=0):
        d = {"id": uid, "first_name": name, "auth_date": int(time.time()) - ago}
        check = "\n".join(f"{k}={d[k]}" for k in sorted(d))
        d["hash"] = hmac.new(hashlib.sha256(config.BOT_TOKEN.encode()).digest(), check.encode(), hashlib.sha256).hexdigest()
        return {"X-Tg-Login": quote(json.dumps(d))}
    r = c.get("/obmen/api/list", headers=login(7, "Мирослава"))
    assert r.status_code == 200 and r.json()["me"]["name"] == "Мирослава"
    bad = login(7, "Мирослава")
    bad["X-Tg-Login"] = bad["X-Tg-Login"].replace("7", "8", 1)
    assert c.get("/obmen/api/list", headers=bad).status_code == 401
    assert c.get("/obmen/api/list", headers=login(7, "М", ago=31 * 86400)).status_code == 401
    assert c.get("/obmen/api/list").json()["me"] is None  # без входа — гостевой каталог
    assert "{{BOT}}" not in c.get("/obmen").text
    # тот же вход открывает и игру на сайте: nunu.html шлёт его в X-Init-Data с меткой «tglogin:»
    game = {"X-Init-Data": nunu.SITE + login(7, "Мирослава")["X-Tg-Login"]}
    assert c.get("/nunu/api/state", headers=game).status_code == 200
    assert c.get("/nunu/api/state", headers={"X-Init-Data": nunu.SITE + bad["X-Tg-Login"]}).status_code == 401


def test_catalog_and_photos(tmp_path, monkeypatch):
    """Библиотека: раздел каталога сверяется с видом; фото пересохраняется без метаданных и видно в списке."""
    import io
    from PIL import Image
    from app import obmen
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    monkeypatch.setattr(obmen, "MEDIA", tmp_path / "media")
    monkeypatch.setattr(nunu, "_bg", lambda coro: coro.close())
    c, me, other = TestClient(pause.app), init_data(1, "Антон"), init_data(2, "Боря")
    buf = io.BytesIO()
    Image.new("RGB", (3000, 2000), "orange").save(buf, "PNG")
    pid = c.post("/obmen/api/photo", content=buf.getvalue(), headers=me).json()["id"]
    assert Image.open(tmp_path / "media" / f"{pid}.jpg").size == (1280, 853)
    assert c.post("/obmen/api/photo", content=b"not an image", headers=me).status_code == 415
    assert c.get(f"/obmen/img/{pid}.jpg").status_code == 200 and c.get("/obmen/img/..%2Fx.jpg").status_code == 404

    offer = {"kind": "give", "type": "food", "cat": "veg", "title": "Тыквы", "how": "gift", "circle": "all"}
    assert c.post("/obmen/api/offer", json=offer | {"cat": "tools"}, headers=me).status_code == 422  # инструменты — не продукты
    assert c.post("/obmen/api/offer", json=offer | {"photos": [pid]}, headers=other).status_code == 422  # чужое фото
    c.post("/obmen/api/offer", json=offer | {"photos": [pid]}, headers=me)
    o = c.get("/obmen/api/list", headers=other).json()["offers"][0]
    assert o["cat"] == "veg" and o["photos"] == [pid]

    import asyncio
    asyncio.run(nunu.forget(1))
    assert not (tmp_path / "media" / f"{pid}.jpg").exists()  # удалил данные — фото тоже стёрто


def test_obmen_share(tmp_path, monkeypatch):
    """«Поделиться»: ссылка автора открывает предложение «друзьям друзей» чужому; без подписи — обычная страница."""
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    monkeypatch.setattr(nunu, "_bg", lambda coro: coro.close())
    c = TestClient(pause.app)
    anton, chuzhoy = init_data(1, "Антон"), init_data(4, "Чужой")
    oid = c.post("/obmen/api/offer", json={"kind": "give", "type": "food", "title": "Яблоки", "how": "swap",
                                           "how_note": "мёд", "circle": "fof"}, headers=anton).json()["id"]
    ref = c.get("/obmen/api/list", headers=anton).json()["offers"][0]["share"]
    assert ref.startswith(f"{oid}-") and c.get("/obmen/api/list", headers=chuzhoy).json()["offers"] == []
    p = c.get(f"/obmen/o/{ref}").text
    assert '<meta property="og:title" content="Яблоки">' in p and "Меняю на мёд" in p and '"id": %d' % oid in p
    assert "const OPEN=null;" in c.get(f"/obmen/o/{oid}-0000000000").text  # подпись чужая — ничего не открываем
    assert c.post(f"/obmen/api/offer/{oid}/reply", json={}, headers=chuzhoy).status_code == 404
    assert c.post(f"/obmen/api/offer/{oid}/reply", json={"link": ref}, headers=chuzhoy).json() == {"ok": True}


def test_pasport_druga(tmp_path, monkeypatch):
    """Паспорт друга: предложение одному другу видит только он; новое — один раз; штампы считают партии, дела и обмены."""
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    sent = []

    async def note(uid, text, url, **kw):
        sent.append((uid, text, url))

    def bg(coro):  # корутины здесь без настоящего ожидания, кроме паузы между письмами: первого шага хватает
        try:
            coro.send(None)
        except StopIteration:
            pass
        coro.close()
    monkeypatch.setattr(nunu, "_notify", note)
    monkeypatch.setattr(nunu, "_bg", bg)
    c = TestClient(pause.app)
    anton, boria, olia = (init_data(i, n) for i, n in ((1, "Антон"), (2, "Боря"), (3, "Оля")))
    with nunu._db() as db:
        db.executemany("INSERT INTO friends(a, b) VALUES(?, ?)", [(1, 2), (1, 3)])

    offer = {"kind": "give", "type": "food", "title": "Яблоки", "how": "swap", "how_note": "мёд", "circle": "bridge"}
    pair = lambda h, f: c.get(f"/obmen/api/with/{f}", headers=h).json()  # noqa: E731
    fr = lambda h, f: next(x for x in c.get("/nunu/api/world", headers=h).json()["friends"] if x["id"] == f)  # noqa: E731
    solo = c.post("/obmen/api/offer", json=offer | {"to": 3}, headers=anton).json()["id"]
    assert [(u, url.rsplit("=", 1)[1]) for u, _, url in sent] == [(3, "ob1")]  # весть одной Оле и сразу в паспорт Антона
    assert c.post("/obmen/api/offer", json=offer | {"to": 9}, headers=anton).status_code == 404  # не друг
    assert c.get("/obmen/api/with/3", headers=boria).status_code == 404

    assert fr(olia, 1)["ob"] == {"n": 1, "new": 1} and fr(boria, 1)["ob"] == {"n": 0, "new": 0}
    assert [o["id"] for o in pair(olia, 1)["theirs"]] == [solo] and pair(boria, 1)["theirs"] == []
    assert fr(olia, 1)["ob"] == {"n": 1, "new": 0}  # открыла — уже не новое
    assert [o["to"] for o in pair(anton, 3)["mine"]] == [3] and pair(anton, 2)["mine"] == []
    assert c.get("/obmen/api/list", headers=olia).json()["offers"] == []  # общей странице не показываем
    assert c.post(f"/obmen/api/offer/{solo}/reply", json={}, headers=boria).status_code == 404
    from app import obmen
    assert c.get(f"/obmen/o/{solo}-{obmen._sig(solo)}").text.count("Яблоки") == 0  # и по ссылке не открыть

    assert c.post(f"/obmen/api/offer/{solo}/edit", json=offer, headers=anton).json()["ok"]  # теперь — всем друзьям
    assert [o["id"] for o in pair(boria, 1)["theirs"]] == [solo]

    assert fr(olia, 1)["st"] == [0, 0, 0]
    assert c.post(f"/obmen/api/offer/{solo}/reply", json={}, headers=olia).json() == {"ok": True}
    assert sent[-1][0] == 1 and sent[-1][2].endswith("=ob3")
    assert fr(olia, 1)["ob"]["n"] == 0 and pair(olia, 1)["theirs"][0]["replied"]
    pid = c.get("/nunu/api/state", headers=olia).json()["inbox"][0]["pid"]
    c.post("/nunu/api/friend/1/deed", json={"pid": pid}, headers=olia)
    c.post("/nunu/api/friend/1/deed", json={"pid": "w1"}, headers=olia)
    assert fr(olia, 1)["st"] == [0, 1, 1] and fr(olia, 1)["boards"] == 6


def test_dengami(tmp_path, monkeypatch):
    """27.12: «Деньгами» — любая валюта словами автора; настройки, сохранённые раньше, получают способ сами."""
    from app import admin_more
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    monkeypatch.setattr(nunu, "_bg", lambda coro: coro.close())
    c = TestClient(pause.app)
    old = {"hows": ["swap", "hours"], "types": ["food", "thing", "service"]}
    assert admin_more._put("obmen", old)["hows"] == ["swap", "hours", "money"]
    anton = init_data(1, "Антон")
    r = c.post("/obmen/api/offer", json={"kind": "give", "type": "food", "title": "Яблоки", "how": "money",
                                         "how_note": "0.0001 BTC", "circle": "all"}, headers=anton)
    assert r.status_code == 200
    o = c.get("/obmen/api/list", headers=anton).json()["offers"][0]
    assert (o["how"], o["how_note"]) == ("money", "0.0001 BTC")
    assert "Деньгами · 0.0001 BTC" in c.get(f"/obmen/o/{o['share']}").text
    off = admin_more._obmen_cfg({"hows": ["swap"], "types": ["food"]})  # выключил в админке — остаётся выключенным
    assert admin_more._put("obmen", off)["hows"] == ["swap"]


def test_bazar(tmp_path, monkeypatch):
    """«Базар» на карте: одно предложение — нескольким друзьям на выбор, поимённо."""
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    sent = []

    async def note(uid, text, url, **kw):
        sent.append(uid)
    monkeypatch.setattr(nunu, "_notify", note)

    def bg(coro):
        try:
            coro.send(None)
        except StopIteration:
            pass
        coro.close()
    monkeypatch.setattr(nunu, "_bg", bg)
    c = TestClient(pause.app)
    anton, boria, olia, chuzhoy = (init_data(i, n) for i, n in ((1, "Антон"), (2, "Боря"), (3, "Оля"), (4, "Чужой")))
    with nunu._db() as db:
        db.executemany("INSERT INTO friends(a, b) VALUES(?, ?)", [(1, 2), (1, 3)])
    offer = {"kind": "give", "type": "food", "title": "Яблоки", "how": "gift", "circle": "bridge"}
    sees = lambda h: [o["id"] for o in c.get("/obmen/api/with/1", headers=h).json()["theirs"]]  # noqa: E731
    who = lambda h, oid, fid, see: c.post(f"/obmen/api/offer/{oid}/who", json={"fid": fid, "see": see}, headers=h).status_code  # noqa: E731

    a = c.post("/obmen/api/offer", json=offer | {"hide": [2, 77]}, headers=anton).json()["id"]
    assert sent == [3]  # скрыто от Бори — бот ему и не пишет
    assert sees(olia) == [a] and sees(boria) == []
    assert c.get("/obmen/api/list", headers=boria).json()["offers"] == []
    assert c.post(f"/obmen/api/offer/{a}/reply", json={}, headers=boria).status_code == 404
    assert c.get("/obmen/api/mine", headers=anton).json()["mine"][0]["who"] == {"2": 0}

    assert who(anton, a, 2, True) == 200 and sees(boria) == [a]
    assert who(boria, a, 3, False) == 404 and who(anton, a, 4, True) == 404  # чужое предложение и не друг
    assert who(anton, a, 3, False) == 200 and sees(olia) == []
    assert c.post(f"/obmen/api/offer/{a}/edit", json=offer | {"title": "Груши"}, headers=anton).status_code == 200
    assert sees(olia) == [] and sees(boria) == [a]  # правка текста выбор друзей не трогает

    b = c.post("/obmen/api/offer", json=offer | {"to": 3}, headers=anton).json()["id"]
    assert who(anton, b, 2, True) == 200 and b in sees(boria) and b in sees(olia)
    assert c.get("/obmen/api/list", headers=boria).json()["offers"] and b not in [
        o["id"] for o in c.get("/obmen/api/list", headers=boria).json()["offers"]]  # на общей странице личного нет
    c.post(f"/obmen/api/offer/{b}/edit", json=offer, headers=anton)  # «только Оле» → «всем друзьям»: выбор по именам снят
    assert next(o for o in c.get("/obmen/api/mine", headers=anton).json()["mine"] if o["id"] == b)["who"] == {}

    al = c.post("/obmen/api/offer", json=offer | {"circle": "all"}, headers=anton).json()["id"]
    who(anton, al, 3, False)
    assert al not in [o["id"] for o in c.get("/obmen/api/list", headers=olia).json()["offers"]]
    assert al in [o["id"] for o in c.get("/obmen/api/list", headers=chuzhoy).json()["offers"]]
    assert c.get("/obmen/api/mine").status_code == 401
