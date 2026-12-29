"""Отключения света (app/svet.py): разбор графиков Yasno и ДТЭК, предупреждения за N минут, график на завтра."""
from datetime import date, datetime, timedelta

from app import i18n_web as i18n, nunu, svet

K = svet.KYIV
YASNO = {  # кусок настоящего ответа Yasno 07.12.2026 (Киев)
    "1.1": {"today": {"slots": [{"start": 0, "end": 360, "type": "NotPlanned"}, {"start": 360, "end": 660, "type": "Definite"},
                                {"start": 660, "end": 1260, "type": "NotPlanned"}, {"start": 1260, "end": 1440, "type": "Definite"}],
                      "date": "2026-12-07T00:00:00+02:00", "status": "ScheduleApplies"},
            "tomorrow": {"slots": [{"start": 0, "end": 60, "type": "Definite"}], "date": "2026-12-08T00:00:00+02:00",
                         "status": "ScheduleApplies"}, "updatedOn": "2026-12-06T22:00:02+00:00"},
    "2.1": {"today": {"slots": [], "date": "2026-12-07T00:00:00+02:00", "status": "ScheduleApplies"},
            "tomorrow": {"slots": [{"start": 0, "end": 600, "type": "Definite"}], "date": "2026-12-08T00:00:00+02:00",
                         "status": "WaitingForSchedule"}},
}
T = lambda d, h, m=0: datetime(2026, 12, d, h, m, tzinfo=K)


def test_yasno():
    g, days = svet.from_yasno(YASNO)
    assert g["1.1"] == [(T(7, 6), T(7, 11)), (T(7, 21), T(8, 1))]  # через полночь — одно отключение
    assert days["1.1"] == {date(2026, 12, 7), date(2026, 12, 8)}
    assert g["2.1"] == [] and days["2.1"] == {date(2026, 12, 7)}  # у 2.1 завтра «ждём график» — не «свет весь день»
    assert svet.spans(g["1.1"], date(2026, 12, 7)) == "06:00–11:00, 21:00–24:00"
    assert svet.spans(g["1.1"], date(2026, 12, 8)) == "00:00–01:00"


def test_mirror():
    ts = str(int(datetime(2026, 12, 7, tzinfo=K).timestamp()))
    hours = {str(h): "yes" for h in range(1, 25)} | {"7": "no", "8": "first", "15": "second", "16": "no"}
    g, days = svet.from_mirror({"fact": {"data": {ts: {"GPV3.1": hours}}}})
    assert g["3.1"] == [(T(7, 6), T(7, 7, 30)), (T(7, 14, 30), T(7, 16))] and days == {"3.1": {date(2026, 12, 7)}}


def test_region_by():
    assert svet.region_by(50.45, 30.52) == "kyiv" and svet.region_by(50.06, 30.2) == "kyiv-region"
    assert svet.region_by(46.48, 30.72) == "odesa" and svet.region_by(49.84, 24.03) == "lviv" and svet.region_by(49.99, 36.23) is None  # Харьков — пока нет


def test_due(tmp_path, monkeypatch):
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    svet.save(1, "kyiv", "1.1", "", "ru")
    sch = lambda reg: svet.from_yasno(YASNO)
    run = lambda d, h, m: [t for _, t, _ in svet.due(T(d, h, m), sch)]
    assert run(7, 5, 0) == ["🗓 График на завтра, очередь 1.1\nЗавтра свет выключат: 00:00–01:00\nБез света 1 ч\n"
                            "00 🟥🟩🟩🟩🟩🟩🟩🟩🟩🟩🟩🟩\n12 🟩🟩🟩🟩🟩🟩🟩🟩🟩🟩🟩🟩"]  # сегодня не повторяем
    assert run(7, 5, 29) == [] and run(7, 5, 30)[0].startswith("⚡ Через 30 мин выключат свет: с 06:00 до 11:00")
    assert run(7, 5, 35) == [] and run(7, 5, 50)[0].startswith("⚡ Через 10 мин") and run(7, 5, 55) == []
    late = run(7, 20, 55)  # перезапуск: сразу за 5 минут — одно сообщение
    assert len(late) == 1 and "с 21:00 до 01:00" in late[0]
    y2 = {**YASNO, "1.1": {**YASNO["1.1"], "tomorrow": {**YASNO["1.1"]["tomorrow"], "slots": []}}}
    assert run(7, 22, 0) == []
    svet.save(2, "kyiv", "2.1", "", "ru")  # у 2.1 график на завтра ещё готовится — про завтра молчим
    assert [u for u, _, _ in svet.due(T(7, 22, 0), sch)] == []
    assert [t for _, t, _ in svet.due(T(7, 22, 1), lambda reg: svet.from_yasno(y2))] == \
        ["🔄 График изменился, очередь 1.1\nЗавтра по графику свет весь день 💡\nБыло: 00:00–01:00"]


def test_day_view():
    g, _ = svet.from_yasno(YASNO)
    d = date(2026, 12, 7)
    assert svet.off_min(g["1.1"], d) == 480 and svet.dur(330) == "5 ч 30 мин" and svet.dur(45) == "45 мин"
    assert svet.bar(g["1.1"], d) == "00 🟩🟩🟩🟩🟩🟩🟥🟥🟥🟥🟥🟩\n12 🟩🟩🟩🟩🟩🟩🟩🟩🟩🟥🟥🟥"
    assert svet.bar([(T(7, 6, 30), T(7, 7))], d).startswith("00 🟩🟩🟩🟩🟩🟩🟨🟩")
    assert svet.now_text(g["1.1"], T(7, 8, 15)) == "Сейчас света нет по графику. Включат в 11:00 — через 2 ч 45 мин"
    assert svet.now_text(g["1.1"], T(7, 12)) == "Сейчас свет есть ✅ Выключат в 21:00 — через 9 ч"
    assert svet.sig_min("06:00–11:00, 21:00–24:00") == 480
    assert "Без света 8 ч вместо 14 ч 30 мин 👍" in svet.changed_text("1.1", g["1.1"], d, "Сегодня", "06:00–20:30")
    assert "Свет вернётся через 5 ч" in svet.warn_text(30, "1.1", T(7, 6), T(7, 11))


def test_texts_translated():
    g, _ = svet.from_yasno(YASNO)
    d = date(2026, 12, 7)
    texts = [svet.INTRO, svet.ABOUT_REG, svet.warn_text(30, "1.1", T(7, 6), T(7, 11)), "Сохрани работу и выключи компьютер 💻",
             svet.day_text(g["1.1"], d, "Сегодня", True), svet.day_text([], d, "Завтра", True), svet.day_text([], d, "Сегодня", True), *(svet.day_text([], d, "Сегодня", False, no) for no in svet.WHY), *svet.WHY.values(),
             "🗓 График на завтра, очередь 1.1", "🔄 График изменился, очередь 1.1", "✅ Готово: очередь 1.1",
             "💡 Предупреждаю об отключениях, очередь 19.1", "📍 Киев", "За 30 и 10 мин до отключения",
             "За 60 и 15 мин", "За 5 мин", "📍 Сменить адрес", "⏱ За сколько минут", "Выключить предупреждения", "⚙ Настроить",
             "📍 По геолокации", "🏡 По месту моего участка", "📍 Отправить геолокацию", "Нажми кнопку внизу — по точке выберу место 👇",
             "📍 Днепр и область (ДТЭК)", "Напиши улицу — найду твою очередь по адресу.", "Например: Хрещатик",
             "Выбрать очередь самому", "Выбрать очередь", "Выбрать место", "Выбери свою очередь. Её видно на сайте по адресу 👇",
             "Узнать очередь по адресу", "Такую улицу пока не нашёл. Напиши часть названия, например «Шевч»", "Выбери улицу:",
             "Номер дома?", "Выбери дом:", "Такой дом пока не нашёл. Напиши номер ещё раз, например 12 или 12А",
             "Поиск по адресу сейчас отдыхает. Выбери очередь сам 👇", "За сколько минут предупреждать?",
             "Предупреждения выключены. Включить снова — /svet", "📍 Закарпатская область", "📍 Волынская область", "📍 Львовская область", "📍 Николаевская область", "📍 Черкасская область", "📍 Запорожская область", "📍 Черновицкая область",
             "Напиши свой город или село — найду твою очередь по адресу.", "Такой населённый пункт пока не нашёл. Напиши часть названия",
             "Выбери населённый пункт:", "Напиши улицу.", "Например: Корзо",
             svet.now_text(g["1.1"], T(7, 8, 15)), svet.now_text(g["1.1"], T(7, 12)), svet.now_text([], T(7, 12)),
             svet.day_block(g["1.1"], d, "Сегодня", True), svet.changed_text("1.1", g["1.1"], d, "Сегодня", "-"),
             svet.changed_text("1.1", g["1.1"], d, "Сегодня", "06:00–20:30"), svet.ASIDE, "Проверено в 11:20",
             "Завтра: пришлю график, как только его опубликуют", "🌐 Официальный график"] + [r[0] for r in svet.REG.values()]
    for lang in ("en", "uk"):
        left = [t for t in texts if (i18n.CYR.search(i18n.tr(t, lang)) if lang == "en"
                                     else i18n.tr(t, lang) == t)]
        assert not left, (lang, left[:5])


def test_address(monkeypatch):
    urls = []
    def get(u):
        urls.append(u)
        return {"group": 19, "subgroup": 1}
    assert svet.find_group("kyiv", 907, 41972, get) == "19.1"
    assert urls == [svet.YS + "addresses/v2/group?regionId=25&streetId=907&houseId=41972&dsoId=902"]


def test_fallback_to_mirror(monkeypatch):
    monkeypatch.setattr(svet, "CACHE", {})
    ts = str(int(datetime(2026, 12, 7, tzinfo=K).timestamp()))
    def get(u):
        if "yasno" in u:
            raise OSError("closed")
        return {"fact": {"data": {ts: {"GPV1.1": {"1": "no"}}}}}
    g, days = svet.schedule("kyiv", get)
    assert g["1.1"] == [(T(7, 0), T(7, 1))] and svet.schedule("kyiv", None)[0] == g  # второй раз — из памяти


def test_no_schedule_reason(monkeypatch):
    """29.12: аварийные, молчащий источник и «графика не публиковали» — три разных ответа."""
    for n in ("CACHE", "EMERG", "FAILED", "SILENT"):
        monkeypatch.setattr(svet, n, {})
    monkeypatch.setattr(svet, "SHUT", set())
    now = datetime.now(K)
    day = {"slots": [], "date": now.replace(hour=0, minute=0, second=0, microsecond=0).isoformat(), "status": "EmergencyShutdowns"}
    svet.schedule("kyiv", lambda u: {"1.1": {"today": day}})
    assert svet.web("kyiv", "1.1")["days"] == ["Сегодня: аварийные отключения, графики сейчас не действуют"]
    svet.schedule("lviv", lambda u: [{"menuItems": [{"name": "Today", "rawHtml": ""}]}])
    assert svet.web("lviv", "1.1")["days"] == ["Сегодня: облэнерго пока не публиковало график"]
    def closed(u, raw=False):
        raise OSError("403")
    svet.schedule("chernivtsi", closed)
    d = svet.web("chernivtsi", "1")
    assert d["groups"][-1] == "12" and d["days"] == ["Сегодня: график сюда не загрузился, он есть на сайте облэнерго"]
    ts = str(int(now.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()))
    mir = lambda text: lambda u: {"attention": {"text": text}, "fact": {"data": {ts: {"GPV1.1": {"1": "no"}}}}}
    svet.schedule("odesa", mir("За наказом НЕК Укренерго введені екстрені відключення електроенергії.\nГрафіки не діють."))
    assert "аварийные" in svet.web("odesa", "1.1")["days"][0]
    svet.schedule("kyiv-region", mir("У Броварському районі введені екстрені відключення електроенергії."))
    assert svet.web("kyiv-region", "1.1")["days"] == ["Сегодня свет выключат: 00:00–01:00"]


def test_closed_sites_use_mirrors(monkeypatch):
    """29.12: сайты Запорожья и Черновцов серверу не отвечают — берём копии с GitHub, закрытый сайт зря не ждём."""
    for n in ("CACHE", "EMERG", "FAILED", "SILENT"):
        monkeypatch.setattr(svet, n, {})
    monkeypatch.setattr(svet, "SHUT", set())
    now, urls = datetime.now(K), []
    d0 = now.replace(hour=0, minute=0, second=0, microsecond=0)
    cv = {"checked": now.isoformat(), "days": {f"{now:%Y-%m-%d}": {"1": "1" * 48, "12": "1" * 16 + "00003" + "1" * 25 + "00"}}}
    def get(u, raw=False):
        urls.append(u)
        if "githubusercontent" not in u:
            raise OSError("403")
        return cv if "svitlyachok" in u else {"fact": {"data": {str(int(d0.timestamp())): {"GPV2.1": {"7": "second", "8": "no"}}}}}
    svet.schedule("zaporizhzhia", get)
    assert svet.web("zaporizhzhia", "2.1")["days"] == ["Сегодня свет выключат: 06:30–08:00"]
    svet.schedule("chernivtsi", get)
    assert svet.web("chernivtsi", "12")["days"] == ["Сегодня свет выключат: 08:00–10:00, 23:00–24:00"]
    assert "chernivtsi" not in svet.SHUT and len(urls) == 4
    svet.CACHE.clear()
    svet.schedule("chernivtsi", get)
    assert len(urls) == 5 and "github" in urls[-1]
    svet.CACHE.clear()
    cv["checked"] = (now - timedelta(hours=4)).isoformat()  # сборщик встал — график не выдумываем
    svet.schedule("chernivtsi", get)
    assert "не загрузился" in svet.web("chernivtsi", "12")["days"][0]


def _gpv_png(off: dict) -> bytes:
    """Картинка как у Закарпатьеоблэнерго 07.12.2026: 2020×530, чёрные линии по 2 px, 2 столбца подписей,
    24 часа по 75 px, 12 строк по 28 px, между очередями двойная линия; off — {строка: [половинки часа]}."""
    from io import BytesIO
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (2020, 530), "white")
    d = ImageDraw.Draw(im)
    xs = [2, 10, 103, 195] + [202 + 75 * i for i in range(25)]
    ys, y = [2, 10, 49, 119], 125
    for q in range(6):
        ys += [y, y + 30, y + 60]
        y += 66
    for n in range(12):
        ya = ys[4 + n // 2 * 3 + n % 2] + 2
        d.rectangle([12, ya, 100, ya + 27], fill=(254, 255, 0))  # подписи тоже цветные — их не читаем
        for h in off.get(n, []):
            x = 204 + h // 2 * 75 + h % 2 * 37
            d.rectangle([x, ya, x + 36, ya + 27], fill=(148, 207, 81))
    for x in xs:
        d.rectangle([x, 2, x + 1, 527], fill="black")
    for y in ys + [527]:
        d.rectangle([2, y, 2017, y + 1], fill="black")
    b = BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


def test_gpv_png():
    png = _gpv_png({0: list(range(24, 30)), 7: list(range(16, 21)), 11: [46, 47]})
    g = svet.from_gpv_png(png, date(2026, 12, 7))
    assert len(g) == 12 and g["1.1"] == [(T(7, 12), T(7, 15))] and g["4.2"] == [(T(7, 8), T(7, 10, 30))]
    assert g["6.2"] == [(T(7, 23), T(8, 0))] and g["3.1"] == []


def test_inneti(monkeypatch):
    png = _gpv_png({1: [0, 1]})
    def get(u, raw=False):
        if raw:
            return png
        v = "/media/x.png" if "today" in u else ""
        return [{"value": v}] if "today" in u else {"hydra:member": [{"value": v}]}  # бывает и так, и так
    g, days = svet.from_inneti(("inneti", "https://h", "gpv", True), get)
    today = datetime.now(K).date()
    assert g["1.2"][0][0].date() == today and days["1.2"] == {today}


def test_house_group():
    rows = [{"buildingNames": ", 10, 11, 12А, 17(2поверх,приміщення №2)", "chergGpv": "4.2"}, {"buildingNames": "20", "chergGpv": "6.2"}]
    assert svet.house_group(rows, "12а") == "4.2" and svet.house_group(rows, "20") == "6.2" and svet.house_group(rows, "99") is None
    assert svet.house_group([{"buildingNames": "1, 2", "chergGpv": "3.1"}], "7") == "3.1"  # вся улица в одной очереди


def _voe_png(off: set) -> bytes:
    """Картинка как у Волыньоблэнерго 07.12.2026: 1750×2250, клетки 62×57 со щелями 3 px, шапка таблицы — синяя
    с белым текстом; off — номера получасов (0…47) без света у очереди 3.1."""
    from io import BytesIO
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (1750, 2250), "white")
    d = ImageDraw.Draw(im)
    for t, top in ((0, 420), (1, 1311)):
        d.rectangle([176, top - 70, 1732, top - 4], fill=(68, 110, 155))  # шапка с часами
        for k in range(0, 60, 7):
            d.rectangle([176, top - 70 + k, 1732, top - 70 + k + 2], fill="white")  # белый текст рвёт шапку
        for r in range(12):
            y = top + r * 60
            d.rectangle([15, y, 80, y + 56], fill=(185, 200, 215))
            d.rectangle([83, y, 172, y + 56], fill=(185, 200, 215))
            for c in range(24):
                x = 176 + c * 65
                dark = r == 4 and t * 24 + c in off
                d.rectangle([x, y, x + 61, y + 56], fill=(68, 110, 155) if dark else (185, 200, 215))
    b = BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


def test_voe_png():
    g = svet.from_voe_png(_voe_png({23, 30, 31, 47}), date(2026, 12, 7))
    assert len(g) == 12 and g["1.1"] == []
    assert g["3.1"] == [(T(7, 11, 30), T(7, 12)), (T(7, 15), T(7, 16)), (T(7, 23, 30), T(8, 0))]


LOE = ("<div><p><b>Графік погодинних відключень на 07.12.2026</b></p>\n<p><b>Інформація станом на 12:25 07.12.2026</b></p>\n"
       "<p>Група 1.1. Електроенергії немає з 12:00 до 16:00.</p>\n"
       "<p>Група 3.2. Електроенергії немає з 08:00 до 12:00, з 17:00 до 19:00, з 22:00 до 24:00.</p>\n"
       "<p>Група 4.1. Електроенергія є.</p></div>")


def test_lviv():
    get = lambda u: [{"menuItems": [{"name": "Today", "rawHtml": LOE}, {"name": "Tomorrow", "rawHtml": ""}, {"name": "Arhiv", "rawHtml": LOE}]}]
    g, days = svet.from_loe(("loe", "u"), get)
    assert g["1.1"] == [(T(7, 12), T(7, 16))] and g["4.1"] == [] and days["4.1"] == {date(2026, 12, 7)}
    assert g["3.2"] == [(T(7, 8), T(7, 12)), (T(7, 17), T(7, 19)), (T(7, 22), T(8, 0))]


def test_mykolaiv():
    def get(u):
        if "by-type" in u:
            return [{"id": 14, "name": "1.1"}, {"id": 19, "name": "3.1"}]
        if "time-series" in u:
            return [{"id": i + 1, "start": f"{i // 2:02d}:{i % 2 * 30:02d}:00"} for i in range(48)]
        return [{"from": "2026-12-06T22:00:00.000000Z", "series": [
            {"time_series_id": 25, "outage_queue_id": 19, "type": "OFF"}, {"time_series_id": 26, "outage_queue_id": 19, "type": "SURE_OFF"},
            {"time_series_id": 30, "outage_queue_id": 19, "type": "PROBABLY_OFF"}, {"time_series_id": 1, "outage_queue_id": 99, "type": "OFF"}]}]
    g, days = svet.from_mk(("mk", "api"), get)
    assert g["3.1"] == [(T(7, 12), T(7, 13))] and g["1.1"] == [] and days["1.1"] == {date(2026, 12, 7)}


CK = ('<p style=""><span>Оновлення графіка погодинних відключень (ГПВ) на 7 грудня</span></p><p><b>Години відсутності '
      'електропостачання для всіх споживачів Черкаської області</b><b>:</b></p><p>1.1&nbsp;<span>16</span><span>:00 - 20:00</span></p>'
      '<p>3.1&nbsp;<span>12</span><span>:00 - 16:00</span><span>, </span><span>19</span><span>:00 - 22:00</span></p>'
      '<p>5.2&nbsp; 14  :30 - 19:00  , 22  :00 - 24:00</p>')


def test_cherkasy():
    posts = {"success": True, "data": [
        {"title": "Оновлено графік погодинних відключень (ГПВ) на 7 грудня", "slug": "new", "publishedAt": "2026-12-07T14:00:00"},
        {"title": "Графік погодинних відключень (ГПВ) на 7 грудня", "slug": "old", "publishedAt": "2026-12-06T20:10:00"},
        {"title": "Свято в ліцеї", "slug": "x", "publishedAt": "2026-12-07T12:05:00"}]}
    seen = []
    def get(u):
        if "main" in u:
            return posts
        seen.append(u)
        return {"data": {"content": CK}}
    g, days = svet.from_cherkasy(("ck", "api"), get)
    assert seen == ["api/posts/new?lang=uk"] and days["1.1"] == {date(2026, 12, 7)}
    assert g["1.1"] == [(T(7, 16), T(7, 20))] and g["3.1"] == [(T(7, 12), T(7, 16)), (T(7, 19), T(7, 22))]
    assert g["5.2"] == [(T(7, 14, 30), T(7, 19)), (T(7, 22), T(8, 0))]


ZOE = """<main><p>Перелік адрес для кожної з черг</p>
<h2>ОНОВЛЕНО ГПВ НА 7 ГРУДНЯ ПО ЗАПОРІЗЬКІЙ ОБЛАСТІ (оновлено 08:34)</h2>
<p>За вказівкою НЕК “Укренерго” оновлено ГПВ на 7 Грудня.<br>Години відсутності електропостачання по чергам (підчергам):</p>
<p>1.1: 12:00 – 17:00, 22:00 – 24:00<br>2.1: 00:00 – 04:00, 09:00 – 13:30<br>6.2: 04:00 – 09:00</p>
<h2>ОНОВЛЕНО ГПВ НА 7 ГРУДНЯ ПО ЗАПОРІЗЬКІЙ ОБЛАСТІ (оновлено 06:04)</h2>
<p>1.1: 10:00 – 11:00</p>
<h2>ГПВ НА 6 ГРУДНЯ</h2><p>1.1: 01:00 – 02:00</p></main>"""


def test_page():
    g, days = svet.from_page(ZOE, date(2026, 12, 7))
    assert g["1.1"] == [(T(6, 1), T(6, 2)), (T(7, 12), T(7, 17)), (T(7, 22), T(8, 0))]  # 7-е — только свежий блок
    assert g["2.1"] == [(T(7, 0), T(7, 4)), (T(7, 9), T(7, 13, 30))] and days["6.2"] == {date(2026, 12, 7)}
    assert svet.day_of("2", "січня", date(2026, 12, 31)) == date(2027, 1, 2)


CV = ('<div id="gsv" highlight="0"><ul><p>07.12.2026\n</p><li id="grp1" data-id="1">Група<b>1</b></li></ul></div>'
      '<div id="inf1" data-id="1"><u class="active">з</u><o>в</o><o>в</o><s>мз</s><u>з</u><o>в</o></div>'
      '<div id="inf2" data-id="2"><o class="active">в</o><o>в</o><o>в</o><o>в</o><o>в</o><o>в</o></div>')


def test_chernivtsi():
    g, days = svet.from_cv(("cv", "u"), lambda u, raw=False: CV.encode())
    assert g["1"] == [(T(7, 21, 30), T(7, 22, 30)), (T(7, 23, 30), T(8, 0))] and g["2"] == [(T(7, 21), T(8, 0))]
    assert days["1"] == {date(2026, 12, 7)}


def test_api_svet(monkeypatch, tmp_path):
    """Кнопка внутри Telegram: бот присылает настройку в чат сам (ссылка ?start=svet на Android молчит)."""
    from types import SimpleNamespace
    from fastapi.testclient import TestClient
    from app import nunu_subs, pause
    sent = []

    class Bot:
        session = SimpleNamespace(close=lambda: __import__("asyncio").sleep(0))

        async def send_message(self, uid, text, reply_markup=None):
            sent.append((uid, text))

    monkeypatch.setattr(nunu, "_user", lambda d: SimpleNamespace(id=5, language_code="ru") if d == "ok" else (_ for _ in ()).throw(nunu.HTTPException(401)))
    monkeypatch.setattr(nunu_subs, "_bot", Bot)
    monkeypatch.setattr(svet, "status", lambda m, uid, lang: m.answer(f"меню {uid} {lang}"))
    monkeypatch.setattr(svet, "sub_of", lambda uid: None)
    monkeypatch.setattr(svet, "subscribed", lambda m, uid, lang, reg, grp: m.answer(f"подписка {reg} {grp}"))
    c = TestClient(pause.app)
    assert c.post("/nunu/api/svet", headers={"X-Init-Data": "ok"}).json() == {"ok": True}
    assert sent == [(5, "меню 5 ru")]
    assert c.post("/nunu/api/svet?start=svet-kyiv-region-1_2", headers={"X-Init-Data": "ok"}).json() == {"ok": True}
    assert sent[-1] == (5, "подписка kyiv-region 1.2")
    from app import landing  # регулярка кнопки в Telegram: \b раньше становился символом backspace
    assert r"start=(svet[\w-]*)" in landing.TG_JS and "\x08" not in landing.TG_JS
    assert c.post("/nunu/api/svet").status_code == 401


def test_web_guest(monkeypatch):
    """Гостевой режим на сайте: области, очереди, график очереди — без бота."""
    now = datetime.now(K)
    iv = [(now.replace(hour=6, minute=0, second=0, microsecond=0), now.replace(hour=11, minute=0, second=0, microsecond=0))]
    monkeypatch.setattr(svet, "schedule", lambda reg: ({"1.1": iv, "2.1": []}, {"1.1": {now.date()}, "2.1": {now.date()}}))
    assert ["zakarpattia", "Закарпатская область"] in svet.web()["regs"]
    d = svet.web("kyiv")
    assert d["groups"] == ["1.1", "2.1"] and "days" not in d and d["site"].startswith("https://")
    assert svet.web("kyiv", "1.1")["days"] == ["Сегодня свет выключат: 06:00–11:00"]
    assert svet.web("kyiv", "2.1")["days"] == ["Сегодня по графику свет весь день 💡"]


def test_web_addr(monkeypatch):
    """Очередь по адресу на сайте: Закарпатье — город → улица → дом; Киев (Yasno) — улица → дом → очередь."""
    monkeypatch.setattr(svet, "schedule", lambda reg: ({}, {}))
    calls = []

    def get(url):
        calls.append(url)
        if "pw_cities" in url:
            return [{"id": 7, "name": "Ужгород", "otg": {"name": "Ужгородська"}}]
        if "pw_streets" in url:
            return [{"id": 9, "name": "вул. Минайська"}]
        if "pw_address_queues" in url:
            return [{"buildingNames": "1,2,12А", "chergGpv": "3.1"}, {"buildingNames": "5", "chergGpv": "4.2"}]
        if "/streets?" in url:
            return [{"id": 11, "value": "вул. Хрещатик"}]
        if "/houses?" in url:
            return [{"id": 22, "value": "1"}, {"id": 23, "value": "12А"}]
        if "/group?" in url:
            return {"group": 19, "subgroup": 1}
    assert svet.web("zakarpattia")["addr"] == "city" and svet.web("kyiv")["addr"] == "street" and svet.web("lviv")["addr"] == ""
    assert svet.web_addr("zakarpattia", "city", "Ужг", get=get) == {"list": [[7, "Ужгород (Ужгородська)"]]}
    assert svet.web_addr("zakarpattia", "street", "Мин", cid="7", get=get) == {"list": [[9, "вул. Минайська"]]}
    assert svet.web_addr("zakarpattia", "house", "12а", cid="7", sid="9", get=get) == {"grp": "3.1"}
    assert svet.web_addr("kyiv", "street", "Хрещ", get=get)["list"] == [[11, "вул. Хрещатик"]]
    assert svet.web_addr("kyiv", "house", "1", sid="11", get=get)["list"][1] == [23, "12А"]
    assert svet.web_addr("kyiv", "group", "23", sid="11", get=get) == {"grp": "19.1"}


def test_karta_lines(monkeypatch):
    """ЛЭП для карты — через сервер: первый Overpass отказал, второй ответил; ответ кэшируется."""
    import io
    from app import svet_karta
    svet_karta.CACHE.clear()
    calls = []

    def urlopen(req, timeout):
        calls.append(req.full_url)
        if len(calls) == 1:
            raise OSError("429")
        return io.BytesIO(b'{"elements":[{"type":"way","tags":{"power":"line"},"geometry":[{"lat":1,"lon":2}]},{"type":"node"}]}')
    monkeypatch.setattr(svet_karta.urllib.request, "urlopen", urlopen)
    assert len(svet_karta.lines(48.4394, 22.7178)["elements"]) == 1 and len(calls) == 2
    assert len(svet_karta.lines(48.44, 22.72)["elements"]) == 1 and len(calls) == 2  # из кэша


def test_renamed_street(monkeypatch):
    """Облэнерго знает старое название улицы, человек пишет новое: ищем старые имена в OSM (Nominatim, namedetails)."""
    svet.OLD.clear()
    qs = []

    def nominatim(url, raw=False):
        qs.append(url)
        return [  # как ответил Nominatim 07.12 (сокращено)
            {"namedetails": {"name": "вулиця Кароя Тарці", "old_name": "вулиця Золтана Пашкуя",
                             "old_name:-2022": "вулиця Михайла Щепкіна", "old_name:ru:-2022": "улица Михаила Щепкина"}},
            {"namedetails": {"name": "вулиця Золтана Пашкуя", "old_name": "вулиця Кароя Тарці"}}]  # другая улица
    monkeypatch.setattr(svet, "_get", nominatim)
    monkeypatch.setattr(svet, "schedule", lambda reg: ({}, {}))

    def get(url):
        if "pw_streets" in url:
            return [{"id": 5, "name": "вул. Щепкіна"}] if url.endswith("name=%D0%A9%D0%B5%D0%BF%D0%BA%D1%96%D0%BD%D0%B0") else []
    assert svet.web_addr("zakarpattia", "street", "вул. Кароя Тарці", cid="7", city="м. Мукачево", get=get) == \
        {"list": [[5, "вул. Щепкіна (сейчас: вулиця Кароя Тарці)"]]}
    assert "nominatim" in qs[0] and "city=%D0%9C%D1%83%D0%BA%D0%B0%D1%87%D0%B5%D0%B2%D0%BE" in qs[0]
    assert svet.OLD[("мукачево", "кароя тарці")] == [("Золтана Пашкуя", "вулиця Кароя Тарці"), ("Михайла Щепкіна", "вулиця Кароя Тарці")]
    svet.web_addr("zakarpattia", "street", "Кароя Тарці", cid="7", city="Мукачево", get=get)
    assert len(qs) == 1  # из кэша
    svet.OLD.clear()  # набор по буквам на сайте (full=False) — в OSM не ходим
    assert svet.web_addr("zakarpattia", "street", "Кароя Тарці", cid="7", city="Мукачево", get=get, full=False) == {"list": []}
    assert len(qs) == 1


def test_more_places_and_up(tmp_path, monkeypatch):
    """Несколько адресов (дом, родители…) и «через 10 мин включат свет» по желанию."""
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    svet.save(1, "kyiv", "1.1", "", "ru")
    n = svet.save_more(1, "👵 Родители", "kyiv", "2.1", "")
    sch = lambda reg: svet.from_yasno(YASNO)
    y3 = {**YASNO, "2.1": {**YASNO["1.1"]}}
    sch3 = lambda reg: svet.from_yasno(y3)
    out = [t for _, t, _ in svet.due(T(7, 5, 30), sch3) if t.startswith("⚡")]
    assert len(out) == 2 and not out[0].endswith("Родители") and out[1].endswith("\n👵 Родители")  # дом и родители
    assert [t for _, t, _ in svet.due(T(7, 10, 50), sch3)] == []  # «включат» выключено
    with svet.closing(svet._db()) as c, c:
        c.execute("UPDATE svet SET up=1 WHERE tg_id=1")
    assert [t for _, t, _ in svet.due(T(7, 10, 50), sch3)] == ["💡 Через 10 мин включат свет, очередь 1.1\nСледующее отключение в 21:00",
                                                               "💡 Через 10 мин включат свет, очередь 2.1\nСледующее отключение в 21:00\n👵 Родители"]
    assert svet.due(T(7, 10, 52), sch3) == []  # один раз
    svet.drop_more(1, n)
    with svet.closing(svet._db()) as c:
        assert [p["n"] for p in svet.places(c, svet.sub_of(1))] == [0]
    g, _ = svet.from_yasno(YASNO)
    assert svet.short_now(g["1.1"], T(7, 8), True) == "света нет до 11:00"
    assert svet.short_now(g["1.1"], T(7, 12), True) == "свет есть, выключат в 21:00"
    for lang in ("en", "uk"):
        for t in ("💡 Через 10 мин включат свет, очередь 1.1\nСледующее отключение завтра в 06:00", "Другие адреса:",
                  "👵 Родители — 2.1 · света нет до 11:00", "👵 Родители — 2.1 · свет есть, выключат в 21:00", "✖ 👵 Родители",
                  "💡 Сообщать о включении ✓", "➕ Добавить адрес", "Чей это адрес?", "👵 Родители: где это?", "✅ Готово: очередь 2.1 · 💼 Работа"):
            assert not i18n.CYR.search(i18n.tr(t, "en")) if lang == "en" else i18n.tr(t, lang) != t, (lang, t, i18n.tr(t, lang))


def test_queue_pages(monkeypatch):
    """Страница области и очереди на сайте: /svet/kyiv, /svet/kyiv/1.1."""
    from fastapi.testclient import TestClient
    from app import pause
    now = datetime.now(K)
    iv = [(now.replace(hour=6, minute=0, second=0, microsecond=0), now.replace(hour=11, minute=30, second=0, microsecond=0))]
    monkeypatch.setattr(svet, "schedule", lambda reg: ({"1.1": iv, "2.1": []}, {"1.1": {now.date()}, "2.1": {now.date()}}))
    c = TestClient(pause.app)
    r = c.get("/svet/kyiv/1.1").text
    assert "очередь 1.1, Киев" in r and r.count('class="o"') == 5 and 'class="p"' in r and "start=svet-kyiv-1_1" in r
    assert "Без света 5 ч 30 мин" in r and 'href="/svet/kyiv/2.1"' in r
    r = c.get("/svet/kyiv").text
    assert "06:00–11:30" in r and "свет весь день" in r
    assert c.get("/svet/marс").status_code == 404 and c.get("/svet/kyiv/9.9").status_code == 404
    assert c.get("/svet/karta").status_code == 200 and "/svet/zakarpattia" in c.get("/sitemap.xml").text
    assert 'href="/svet/kyiv"' in c.get("/svet").text


def test_solo_bot(tmp_path, monkeypatch):
    """17.12: свет в отдельном боте — о переезде один раз каждому, кнопки сайта ведут туда."""
    from app import config, pages
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    assert not svet.solo() and "t.me/JOYDAO_bot?start=svet" in svet.links("t.me/JOYDAO_bot?start=svet")
    monkeypatch.setattr(config, "SVET_BOT_TOKEN", "2:x")
    monkeypatch.setattr(config, "SVET_BOT_USERNAME", "JoyDAO_svet_bot")
    assert svet.solo() and svet.move_rows()[0][0][1] == "https://t.me/JoyDAO_svet_bot?start=svet"
    svet.save(1, "kyiv", "1.1", "", "ru")
    svet.save(2, "kyiv", "2.1", "", "uk")
    assert sorted(svet.to_move()) == [(1, "ru"), (2, "uk")] and svet.to_move() == []
    html = pages.render("svet").body.decode()
    assert "t.me/JoyDAO_svet_bot?start=svet" in html and "t.me/JOYDAO_bot?start=svet" not in html
    assert i18n.tr(svet.MOVE, "uk").startswith("💡 Попередження про відключення світла тепер")


def test_lines_area_and_busy(monkeypatch):
    """/svet/lines: точки вне Украины — пусто без запроса к Overpass; больше двух запросов сразу — 503."""
    import pytest
    from fastapi import HTTPException
    from app import svet_karta
    monkeypatch.setattr(svet_karta, "overpass", lambda q: pytest.fail("не должно идти в Overpass"))
    assert svet_karta.lines(55.75, 37.6) == {"elements": []}
    for _ in range(2):
        svet_karta.BUSY.acquire()
    try:
        with pytest.raises(HTTPException) as e:
            svet_karta.lines(48.6, 22.3)
        assert e.value.status_code == 503
    finally:
        for _ in range(2):
            svet_karta.BUSY.release()
