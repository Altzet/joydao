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
    assert svet.region_by(46.48, 30.72) == "odesa" and svet.region_by(49.84, 24.03) is None  # Львов — пока нет


def test_due(tmp_path, monkeypatch):
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    svet.save(1, "kyiv", "1.1", "", "ru")
    sch = lambda reg: svet.from_yasno(YASNO)
    run = lambda d, h, m: [t for _, t, _ in svet.due(T(d, h, m), sch)]
    assert run(7, 5, 0) == ["🗓 График на завтра, очередь 1.1\nЗавтра свет выключат: 00:00–01:00"]  # сегодня не повторяем
    assert run(7, 5, 29) == [] and run(7, 5, 30)[0].startswith("⚡ Через 30 мин выключат свет: с 06:00 до 11:00")
    assert run(7, 5, 35) == [] and run(7, 5, 50)[0].startswith("⚡ Через 10 мин") and run(7, 5, 55) == []
    late = run(7, 20, 55)  # перезапуск: сразу за 5 минут — одно сообщение
    assert len(late) == 1 and "с 21:00 до 01:00" in late[0]
    y2 = {**YASNO, "1.1": {**YASNO["1.1"], "tomorrow": {**YASNO["1.1"]["tomorrow"], "slots": []}}}
    assert run(7, 22, 0) == []
    svet.save(2, "kyiv", "2.1", "", "ru")  # у 2.1 график на завтра ещё готовится — про завтра молчим
    assert [u for u, _, _ in svet.due(T(7, 22, 0), sch)] == []
    assert [t for _, t, _ in svet.due(T(7, 22, 1), lambda reg: svet.from_yasno(y2))] == \
        ["🔄 График изменился, очередь 1.1\nЗавтра по графику свет весь день 💡"]


def test_texts_translated():
    g, _ = svet.from_yasno(YASNO)
    d = date(2026, 12, 7)
    texts = [svet.INTRO, svet.ABOUT_REG, svet.warn_text(30, "1.1", T(7, 6), T(7, 11)), "Сохрани работу и выключи компьютер 💻",
             svet.day_text(g["1.1"], d, "Сегодня", True), svet.day_text([], d, "Завтра", True), svet.day_text([], d, "Сегодня", True), svet.day_text([], d, "Сегодня", False),
             "🗓 График на завтра, очередь 1.1", "🔄 График изменился, очередь 1.1", "✅ Готово: очередь 1.1",
             "💡 Предупреждаю об отключениях, очередь 19.1", "📍 Киев", "За 30 и 10 мин до отключения",
             "За 60 и 15 мин", "За 5 мин", "📍 Сменить адрес", "⏱ За сколько минут", "Выключить предупреждения", "⚙ Настроить",
             "📍 По геолокации", "🏡 По месту моего участка", "📍 Отправить геолокацию", "Нажми кнопку внизу — по точке выберу место 👇",
             "📍 Днепр и область (ДТЭК)", "Напиши улицу — найду твою очередь по адресу.", "Например: Хрещатик",
             "Выбрать очередь самому", "Выбрать очередь", "Выбрать место", "Выбери свою очередь. Её видно на сайте по адресу 👇",
             "Узнать очередь по адресу", "Такую улицу пока не нашёл. Напиши часть названия, например «Шевч»", "Выбери улицу:",
             "Номер дома?", "Выбери дом:", "Такой дом пока не нашёл. Напиши номер ещё раз, например 12 или 12А",
             "Поиск по адресу сейчас отдыхает. Выбери очередь сам 👇", "За сколько минут предупреждать?",
             "Предупреждения выключены. Включить снова — /svet"] + [r[0] for r in svet.REG.values()]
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
