"""Погодное семя: условия, текст, одно сообщение на одно погодное окно, без повторов строчек."""
import json
import os
import random
from datetime import date

os.environ.setdefault("BOT_TOKEN", "1:test")

from app import nunu, nunu_wx  # noqa: E402

GOOD = {"tmax": 18.4, "dry": True, "sun": True, "calm": True, "rain_before": False}
BAD = GOOD | {"dry": False}
SEED = {"r": "план", "pid": "p1", "life": None,
        "wx": {"dry": True, "sun": False, "calm": False, "t": 15, "ll": "48.44, 22.72", "what": "Испечь пиццу в печи",
               "where": "во дворе"}}


def put(uid, seeds, prefs=None):
    with nunu._db() as c:
        c.execute("INSERT OR REPLACE INTO state(tg_id, data) VALUES(?, ?)",
                  (uid, json.dumps({"nunu-seeds": seeds, "nunu-prefs": prefs or {}})))


def test_fits_and_text():
    assert nunu_wx.fits(SEED["wx"], GOOD) and not nunu_wx.fits(SEED["wx"], BAD)
    assert not nunu_wx.fits(SEED["wx"], GOOD | {"tmax": 12})
    text, line = nunu_wx.message(SEED, GOOD, date(2026, 11, 19), [], random.Random(1))
    assert text.startswith("🌱 По просьбе. Завтра +18 и сухо 😎\n«Испечь пиццу в печи» · 📍 во дворе\n")
    assert line in nunu_wx.lines_for("Испечь пиццу в печи", date(2026, 11, 19), GOOD)
    assert nunu_wx.headline({"sun": True, "dry": True, "calm": True}, GOOD) == "Завтра +18, солнечно и без ветра 😎"
    assert "Тот самый дождичек в четверг" in " ".join(nunu_wx.seasonal(date(2026, 11, 19), GOOD | {"rain_before": True}))


def test_no_repeat():
    pool, last = ["a", "b", "c"], ["a", "b"]
    assert all(nunu_wx.pick(pool, last, random.Random(i)) == "c" for i in range(5))
    assert nunu_wx.pick(pool, pool) in pool  # всё было — любая


def test_one_message_per_window(tmp_path, monkeypatch):
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    put(1, [SEED, SEED | {"pid": "p2", "life": "done"}])  # сделанное не напоминаем
    put(2, [SEED], {"remind": False})  # напоминания выключены
    days = {date(2026, 11, 18): GOOD, date(2026, 11, 19): GOOD, date(2026, 11, 20): BAD, date(2026, 11, 21): GOOD}
    sent = {d: nunu_wx.due(d, get=lambda ll, f=f: f) for d, f in days.items()}
    assert [u for u, _, _, _ in sent[date(2026, 11, 18)]] == [1]
    assert sent[date(2026, 11, 19)] == []  # то же окно: завтра снова хорошо — второй раз не пишем
    assert sent[date(2026, 11, 20)] == []  # не подходит
    assert [p for _, _, p, _ in sent[date(2026, 11, 21)]] == ["p1"]  # новое окно — новое сообщение
    assert nunu_wx.answer("wx:n:p1") in nunu_wx.NO and nunu_wx.answer("wx:y:p1") in nunu_wx.YES


def test_goal_weather(tmp_path, monkeypatch):
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    with nunu._db() as c:
        c.execute("INSERT INTO state(tg_id, data) VALUES(3, ?)", (json.dumps({"nunu-goals": [
            {"id": "g1", "t": "Построить печь", "wx": SEED["wx"] | {"what": "Построить печь"}},
            {"id": "g2", "t": "Старая", "done": "2026-11-01", "wx": SEED["wx"]}]}),))
    out = nunu_wx.due(date(2026, 11, 18), get=lambda ll: GOOD)
    assert [(u, p) for u, _, p, _pic in out] == [(3, "g1")] and out[0][3] == "sun" and "«Построить печь»" in out[0][1]


def test_alert_boiler(tmp_path, monkeypatch):
    """«Затопить котёл, если ночью до +5»: режим «Предупредить», один раз на холодную полосу."""
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    boiler = {"r": "план", "pid": "k1", "wx": {"tn": 5, "ll": "48.44, 22.72", "what": "Затопить котёл"}}
    cold, warm = GOOD | {"tnight": 3.2, "dry": False}, GOOD | {"tnight": 8}
    assert nunu_wx.fits(boiler["wx"], cold) and not nunu_wx.fits(boiler["wx"], warm)
    text, line = nunu_wx.message(boiler, cold, date(2026, 11, 19), [], random.Random(1))
    assert text.startswith("🔔 По просьбе. Сегодня ночью до +3 🌡\n«Затопить котёл»") and line in nunu_wx.WARM + sum(
        (xs for _, xs in nunu_wx.WARN_WORD), [])
    snow = {"wet": True, "windy": True, "ll": "x", "what": "Укрыть рассаду"}
    assert nunu_wx.alert_head(snow, GOOD | {"wet": True, "snow": True, "windy": True, "wind": 52.4}) == \
        "Завтра снег, завтра ветер до 52 км/ч 🌨💨"
    put(5, [boiler])
    days = [(date(2026, 11, 18), cold), (date(2026, 11, 19), cold), (date(2026, 11, 20), warm), (date(2026, 11, 21), cold)]
    assert [len(nunu_wx.due(d, get=lambda ll, f=f: f)) for d, f in days] == [1, 0, 0, 1]


def _om(temps, rain=None, extra=None):
    """Ответ Open-Meteo на 4 дня (вчера, сегодня, завтра, послезавтра) по часам: temps(час) → температура best_match;
    extra — та же температура у второй модели (icon_seamless) со сдвигом."""
    n = 96
    h = {"time": [f"2026-12-{4 + i // 24:02d}T{i % 24:02d}:00" for i in range(n)],
         "temperature_2m_best_match": [temps(i % 24) for i in range(n)],
         "precipitation_best_match": [(rain or (lambda x: 0))(i % 24) for i in range(n)],
         "precipitation_probability_best_match": [10] * n, "wind_speed_10m_best_match": [8] * n,
         "weather_code_best_match": [1] * n}
    if extra is not None:
        h["temperature_2m_icon_seamless"] = [temps(i % 24) + extra for i in range(n)]
    return {"hourly": h}


def test_hourly_cold_model_wins():
    """5.12: бот обещал +3, а было −1…0. Днём +3 только в один час у одной модели; другая модель на 4° холоднее."""
    j = _om(lambda hh: 3 if hh == 13 else 0, extra=-4)
    f = nunu_wx.day_of(nunu_wx._hours(j), 2, j["hourly"]["time"])
    assert f["dow"] == 6 and f["tmax"] == 3  # 6.12.2026 — воскресенье
    assert not nunu_wx.fits({"t": 2, "ll": "x"}, f)  # простой заказ: тепло по самой холодной модели и 2 часа подряд
    warm = nunu_wx.day_of(nunu_wx._hours(_om(lambda hh: 6 if 10 <= hh < 16 else 1, extra=-1)), 2)
    wx = {"t": 4, "dry": True, "ll": "x"}
    assert nunu_wx.window(wx, warm) == (10, 16)
    assert nunu_wx.headline(wx, warm) == "Завтра с 10 до 16: +6 и сухо 😎"  # среднее по моделям 5.5 → +6


def test_detailed_order():
    """Расширенный заказ: часы, сколько подряд, диапазон температуры, осадки, ветер, дни недели."""
    j = _om(lambda hh: hh - 5, rain=lambda hh: 1 if hh == 15 else 0)  # тепло растёт с часом; дождь в 15
    f = nunu_wx.day_of(nunu_wx._hours(j), 2, j["hourly"]["time"])
    wx = {"adv": True, "t": 5, "tx": 9, "pp": 30, "wmax": 15, "h": [8, 18], "need": 3, "ll": "x"}
    assert nunu_wx.window(wx, f) == (10, 15)  # 10…14: +5…+9, в 15 дождь
    assert nunu_wx.fits(wx, f) and not nunu_wx.fits(wx | {"need": 6}, f)
    assert not nunu_wx.fits(wx | {"wmax": 5}, f) and not nunu_wx.fits(wx | {"dw": [0, 1]}, f) and nunu_wx.fits(wx | {"dw": [6]}, f)
    assert nunu_wx.headline(wx, f) == "Завтра с 10 до 15: +5…+9, сухо и без ветра 😎"


def test_morning_recheck(tmp_path, monkeypatch):
    """Вечером сказали «подходит», утром прогноз разошёлся — одно уточнение, и окно начинается заново."""
    monkeypatch.setattr(nunu, "DB", tmp_path / "n.db")
    put(1, [SEED])
    good = nunu_wx.day_of(nunu_wx._hours(_om(lambda hh: 18)), 2)
    cold = nunu_wx.day_of(nunu_wx._hours(_om(lambda hh: -1 if hh < 12 else 0)), 2)
    assert len(nunu_wx.due(date(2026, 12, 5), get=lambda ll: good)) == 1
    assert nunu_wx.recheck(date(2026, 12, 6), get=lambda ll: good) == []  # сошлось — молчим
    out = nunu_wx.recheck(date(2026, 12, 6), get=lambda ll: cold)
    assert len(out) == 1 and out[0][1].startswith("🌦 Уточнение. Прогноз на сегодня изменился: с 9 до 19 −1…0\n«Испечь пиццу в печи»")
    assert nunu_wx.recheck(date(2026, 12, 6), get=lambda ll: cold) == []  # второй раз не пишем
    assert len(nunu_wx.due(date(2026, 12, 6), get=lambda ll: good)) == 1  # окно новое — снова напишем


def test_forecast_request(monkeypatch):
    """Точка из «Здесь» с 2 знаками тоже работает; модель недоступна — прогноз по одной best_match."""
    urls = []

    def get(url, timeout=8):
        urls.append(url)
        if "models=" in url:
            raise OSError("400")
        h = _om(lambda hh: 5)["hourly"]
        return url, json.dumps({"hourly": {k.replace("_best_match", ""): v for k, v in h.items()}}).encode()
    monkeypatch.setattr(nunu, "_get", get)
    f = nunu_wx.forecast("48.44, 22.72")
    assert "latitude=48.4400&longitude=22.7200" in urls[0] and len(urls) == 2 and f["tmax"] == 5 and f["dow"] == 6
    assert nunu_wx.forecast("48.44, 22.72", on=date(2026, 12, 5))["dow"] == 5  # по местной дате точки
    assert nunu_wx.forecast("48.44, 22.72", on=date(2026, 12, 20)) is None


def test_wx_pic():
    """Картинка идёт к своей погоде: ночной холод, ветер, дождь, снег, солнце."""
    pic = lambda wx, **f: nunu_wx.wx_pic(wx, f, 1, "")  # noqa: E731
    assert pic({"tn": 3}, wet=True) == "frost" and pic({"windy": True}) == "wind"
    assert pic({"windy": True, "wet": True}, wet=True) == "rain" and pic({"wet": True}, wet=True, snow=True) == "snow"
    assert pic({"hot": 30}) == "sun" and pic({"dry": True}) == "sun"
