"""Погодное семя: дело «под открытым небом» с условиями погоды и своей точкой.
Раз в день вечером сервер смотрит прогноз на завтра (Open-Meteo, без ключа) и, если условия сошлись,
бот пишет: «🌱 По просьбе. Завтра +18 и сухо 😎» + строчка из банка + [Сделаю] [Не сейчас].

Второй режим — «Предупредить» (18.11): ночью до N°, жара от N°, будет дождь/снег, сильный ветер.
Например «затопить котёл, если ночью до +5». Тоже один раз на «окно» (подряд идущие такие дни).

Наука: погода — «если» в плане «если — то» (Gollwitzer & Sheeran 2006); подсказка в момент возможности
(JITAI, Nahum-Shani et al. 2018). Принципы игры: без счётчиков пропусков, «Не сейчас» без вины,
одно сообщение на одно погодное «окно», шутим про погоду, а не про человека.
Банк фраз: claude/nunu-weather-phrases.md (проект «Интервью»).
"""
from __future__ import annotations

import asyncio
import json
import logging
import random
import re
from contextlib import closing
from datetime import date, datetime, timedelta, timezone

from . import nunu

log = logging.getLogger("nunu.wx")
HOUR_UTC = 17  # 19:00 в Киеве зимой: решать про завтра вечером накануне
HOUR_AM_UTC = 5  # 07:00 в Киеве зимой: свежий прогноз на сегодня, уточнить, если разошёлся
DRY_MM, DRY_PROB, CALM_KMH = 0.5, 30, 20  # ponytail: пороги «сухо» и «без ветра»; подстроить по отзывам
WET_MM, WET_PROB, WINDY_KMH = 1, 60, 40  # «будет дождь/снег» и «сильный ветер» для предупреждений
WARN = ("tn", "hot", "wet", "windy")  # условия режима «Предупредить»
LAST = 10  # строчка не повторяется в последних N сообщениях игрока

JOKES = [
    "Семечко ворочается в земле: говорит, завтра его день 🌱",
    "Синоптики иногда ошибаются. Но завтра они на твоей стороне 😎",
    "Прогноз: 100% вероятность хорошего настроения ☀",
    "Тучи взяли выходной ☁🏖", "Тучи покинули чат 🚪☁", "Небо своё сделало. Дальше твоя очередь 🌱",
    "Это знак 👀", "Звёзды сошлись. И тучи разошлись ✨", "Погода дала зелёный свет 🟢",
    "Завтра даже коты пойдут гулять 🐈", "Пчёлы уже на работе. Говорят, на улице отлично 🐝",
    "Солнце забронировало для тебя денёк ☀📅", "Ветер ушёл в отпуск 🪁", "Никто: … Погода завтра: ☀☀☀",
    "Ожидание: дождь. Реальность: солнце 😎", "POV: завтра ты на улице, и всё получается ☀",
    "Когда прогноз наконец за тебя 🤝", "Погода завтра — 10/10, рекомендую ⭐",
    "Это не баг, это фича: завтра сухо 🐞➡☀", "Загрузка хорошего дня… ██████████ 100%",
    "Ачивка разблокирована: идеальная погода 🏆", "Сохраняйте спокойствие и идите на улицу 👑",
    "Солнце: «я тебя услышало» ☀", "Кто-то: а погода будет? Завтра: держи ☀",
    # пословицы и классика
    "Нет плохой погоды — есть неподходящая одежда 🧥",
    "Лучшее время посадить дерево было 20 лет назад. Следующее — сейчас 🌳",
    "Суши сено, пока светит солнце 🌾", "Лови момент ☀", "После ненастья — вёдро ☀",
    "Тепло и солнце — день чудесный! ☀",
]
BY_WORD = [  # строчки «под дело»: если в названии есть одно из слов
    (("пицц", "печ", "тест"), ["Тесто в тепле поднимается быстрее — наука за тебя 🍕", "Печь соскучилась 🔥",
                               "Печь: *разминает кирпичи* 🔥"]),
    (("пицц",), ["Синоптики: +18. Пицца: я готова 🍕", "POV: запах пиццы долетел до соседей 🍕👃"]),
    (("сад", "грядк", "посад", "посе", "огород"), ["Земля прогрелась — настоящие семена тоже рады 🌱",
                                                  "Червяки уже вышли на смену 🪱"]),
    (("друг", "вмест", "позв"), ["Хорошая погода — лучший повод позвать кого-то 🤝",
                                 "Скриншот для друга: «завтра солнце, ты в деле?» 📸"]),
    (("прогул", "лес", "гор", "поход", "гриб"), ["Тропинки сухие, виды бесплатные 🥾"]),
    (("велос", "бег", "пробеж"), ["Ветер попутный. Ну, почти 🚲"]),
]
WARM = [  # строчки для предупреждений: уют, а не тревога
    "Тёплый дом — лучший план на вечер 🏠", "Плед уже ждёт 🧣", "Чайник тоже готов 🫖", "Береги тепло — и себя ❄🏠",
    "Зима не спрашивает. А ты уже готов 😎", "Предупреждён — значит, в тепле 🔥", "Погода своё, а у тебя план 📋",
]
WARN_WORD = [
    (("котел", "котёл", "топ", "печ", "камин"), ["Котёл: *разминает трубы* 🔥", "Дрова уже шепчутся 🪵🔥",
                                                  "Пора, печка соскучилась 🔥"]),
    (("полив", "поли"), ["Небо польёт за тебя 🌧", "Лейка может отдохнуть 🌧"]),
    (("укры", "плён", "плен", "рассад", "теплиц"), ["Растения скажут спасибо 🌱🧣", "Укутаем зелёных 🌱"]),
    (("машин", "авто", "двор", "бельё", "белье"), ["Лучше убрать заранее, чем бегать потом ☔"]),
]
YES = ["Делу время 🙌", "Договорились. Солнце в курсе ☀", "Записано в саду 🌱",
       "Принято! Тучам передам, чтоб не мешали ☁🚫"]
NO = ["Ждём у моря погоды 🏝", "Всему своё время 🌤", "Семечко не торопится. И ты не торопись 🌱",
      "Прогноз переменчив — хороший день ещё будет 🌦", "Тише едешь — дальше будешь 🐢",
      "Окей, семечко досыпает 😴🌱"]


def seasonal(day: date, f: dict) -> list[str]:
    """Сезонные строчки для завтрашнего дня day по прогнозу f."""
    out, m = [], day.month
    if f.get("tmax", 99) <= 0 and f.get("sun"):
        out.append("Мороз и солнце; день чудесный! ❄☀")
    if m in (3, 4, 5) and f.get("tmax", 0) >= 15:
        out += ["Весна идёт, весна идёт! 🌷", "Весна пришла без предупреждения 🌷"]
    if m in (9, 10, 11) and f.get("tmax", 0) >= 15:
        out.append("Бабье лето заглянуло 🍂")
    if day.weekday() == 3 and f.get("rain_before"):
        out.append("Тот самый дождичек в четверг случился! 😄")
    return out


def pick(pool: list[str], last: list[str], rnd=random) -> str:
    """Случайная строчка, которой не было в последних LAST сообщениях (если всё было — любая)."""
    fresh = [x for x in pool if x not in last[-LAST:]] or pool
    return rnd.choice(fresh)


def warn(wx: dict) -> bool:
    return any(wx.get(k) not in (None, "", False) for k in WARN)


def lines_for(what: str, day: date, f: dict, alert: bool = False) -> list[str]:
    w = what.lower()
    if alert:
        return WARM + [x for keys, xs in WARN_WORD if any(k in w for k in keys) for x in xs]
    return JOKES + [x for keys, xs in BY_WORD if any(k in w for k in keys) for x in xs] + seasonal(day, f)


def fits(wx: dict, f: dict) -> bool:
    """Сошлись ли все выбранные условия с прогнозом f на день: по часам (f["H"]) или по дню (старый прогноз)."""
    if isinstance(wx.get("dw"), list) and wx["dw"] and f.get("dow") is not None and f["dow"] not in wx["dw"]:
        return False  # заказ только на некоторые дни недели
    if warn(wx):  # «Предупредить»: все выбранные угрозы сошлись
        return ((wx.get("tn") in (None, "") or f.get("tnight", 99) <= float(wx["tn"]))
                and (wx.get("hot") in (None, "") or f["tmax"] >= float(wx["hot"]))
                and (not wx.get("wet") or f.get("wet", False)) and (not wx.get("windy") or f.get("windy", False)))
    if f.get("H"):
        return window(wx, f) is not None
    return ((not wx.get("dry") or f["dry"]) and (not wx.get("sun") or f["sun"]) and (not wx.get("calm") or f["calm"])
            and (wx.get("t") in (None, "") or f["tmax"] >= float(wx["t"])))


def rng(hs: list[dict]) -> str:
    """«+3» или «−1…+2»: температура часов (среднее по моделям)."""
    ts = [round(mid(h)) for h in hs if h["t"]]
    if not ts:
        return ""
    lo, hi = min(ts), max(ts)
    return sg(lo) if lo == hi else f"{sg(lo)}…{sg(hi)}"


def sg(t: float) -> str:
    t = round(t) + 0  # без «-0»
    return f"{'+' if t > 0 else '−' if t < 0 else ''}{abs(t)}"


def alert_head(wx: dict, f: dict) -> str:
    """«Сегодня ночью до +3, завтра снег ❄🌨»."""
    p, e = [], ""
    if wx.get("tn") not in (None, ""):
        p.append(f"сегодня ночью до {sg(f['tnight'])}")
        e += "❄" if f["tnight"] <= 0 else "🌡"
    if wx.get("hot") not in (None, ""):
        p.append(f"завтра жара {sg(f['tmax'])}")
        e += "🔥"
    if wx.get("wet"):
        p.append("завтра снег" if f.get("snow") else "завтра дождь")
        e += "🌨" if f.get("snow") else "🌧"
    if wx.get("windy"):
        p.append(f"завтра ветер до {round(f.get('wind', 0))} км/ч")
        e += "💨"
    t = ", ".join(p)
    return t[:1].upper() + t[1:] + " " + e


def headline(wx: dict, f: dict, when: str = "Завтра") -> str:
    """«Завтра с 11 до 15: +4…+7, сухо 😎» — часы, которые подходят, и только то, что игрок заказал."""
    pp, wm = _num(wx.get("pp")), _num(wx.get("wmax"))
    dry, calm = wx.get("dry") or (pp is not None and pp <= DRY_PROB), wx.get("calm") or (wm is not None and wm <= CALM_KMH)
    words = [w for k, w in ((wx.get("sun"), "солнечно"), (dry, "сухо"), (calm, "без ветра")) if k]
    if wx.get("sun") and dry:
        words.remove("сухо")  # «солнечно и сухо» — масло масляное
    e = "😎" if f["sun"] else "🪁" if calm and not dry else "🙌"
    tail = (", ".join(words[:-1]) + " и " + words[-1]) if len(words) > 1 else (words[0] if words else "")
    sep = " и " if len(words) == 1 else ", "  # «+18 и сухо», «+18, солнечно и без ветра»
    win = window(wx, f) if f.get("H") else None
    if win:
        return f"{when} с {win[0]} до {win[1]}: {rng(f['H'][win[0]:win[1]])}{sep + tail if tail else ''} {e}"
    t = round(f["tmax"])
    return f"{when} {'+' if t > 0 else ''}{t}{sep + tail if tail else ''} {e}"


def wx_pic(wx: dict, f: dict, uid: int, pid: str):
    """Картинка к погодному сообщению: своё фото игрока к делу, иначе по прогнозу (холст «Картинки бота»)."""
    own = nunu.seed_pic(uid, pid)
    if own:
        return own
    has = lambda k: wx.get(k) not in (None, "", False)  # noqa: E731
    if has("tn"):
        return "frost"  # холодная ночь
    if has("windy") and not has("wet"):
        return "wind"
    return "snow" if f.get("snow") else "rain" if f.get("wet") else "sun"


def message(seed: dict, f: dict, day: date, last: list[str], rnd=random) -> tuple[str, str]:
    wx = seed["wx"]
    a = warn(wx)
    line = pick(lines_for(wx.get("what") or seed.get("r", ""), day, f, a), last, rnd)
    where = f" · 📍 {wx['where']}" if wx.get("where") else ""
    return f"{'🔔' if a else '🌱'} По просьбе. {alert_head(wx, f) if a else headline(wx, f)}\n«{wx.get('what') or seed.get('r', '')}»{where}\n{line}", line


MODELS = ("best_match", "icon_seamless", "ecmwf_ifs025", "gfs_seamless")  # несколько моделей: верим самой осторожной
HVARS = ("temperature_2m", "precipitation", "precipitation_probability", "wind_speed_10m", "weather_code")
DAY = (9, 19)  # простой заказ: «днём» — с 9 до 19 по местному времени
NEED = 2  # простой заказ: хватит двух часов подряд


def _hours(j: dict) -> list[dict]:
    """Часы прогноза: t — температура каждой модели, p/pp/w/c — худшее из моделей (больше осадков, ветра, облаков)."""
    h = j.get("hourly") or {}
    cols = lambda v: [h[k] for k in [v] + [f"{v}_{m}" for m in MODELS] if k in h]  # noqa: E731
    out = []
    for i in range(len(h.get("time") or [])):
        vals = {v: [x[i] for x in cols(v) if i < len(x) and x[i] is not None] for v in HVARS}
        out.append({"t": vals["temperature_2m"], "p": max(vals["precipitation"], default=0),
                    "pp": max(vals["precipitation_probability"], default=0), "w": max(vals["wind_speed_10m"], default=0),
                    "c": max(vals["weather_code"], default=0)})
    return out


def mid(h: dict) -> float:
    """Температура часа для текста: среднее по моделям."""
    return sum(h["t"]) / len(h["t"]) if h["t"] else 0


def forecast(ll: str, day: int = 1, on: date | None = None) -> dict | None:
    """Прогноз по точке «lat, lon» (или ссылке Google Карт) на день day (0 — сегодня, 1 — завтра), по часам и нескольким
    моделям: H — 24 часа дня; tmax, dry, sun, calm, wet, snow, windy, wind — по дню; tnight — минимум ночи перед днём
    (20:00 — 08:00 по местному времени), rain_before — дождь накануне. Холод — по самой холодной модели, жара — по самой жаркой."""
    m = re.search(r"(-?\d{1,2}\.\d+)\s*,\s*(-?\d{1,3}\.\d+)", ll)  # «Здесь» до 05.12 давало 2 знака — nunu._coords их не берёт
    xy = (float(m[1]), float(m[2])) if m else nunu._coords(ll)
    if not xy:
        return None
    url = (f"https://api.open-meteo.com/v1/forecast?latitude={xy[0]:.4f}&longitude={xy[1]:.4f}&timezone=auto"
           f"&past_days=1&forecast_days=3&hourly={','.join(HVARS)}&models={','.join(MODELS)}")
    try:
        j = json.loads(nunu._get(url)[1])
    except Exception as e:  # ponytail: модель переименовали или убрали — живём на одной best_match, пока не поправим MODELS
        log.info("Прогноз по моделям %s: %s", MODELS, e)
        j = json.loads(nunu._get(url.replace(f"&models={','.join(MODELS)}", ""))[1])
    times = (j.get("hourly") or {}).get("time") or []
    if on:  # день по местной дате точки, а не по UTC (утренняя проверка)
        ks = [k for k in range(len(times) // 24) if str(times[24 * k])[:10] == on.isoformat()]
        return day_of(_hours(j), ks[0], times) if ks else None
    return day_of(_hours(j), day + 1, times)  # +1: первый день — вчера (past_days=1)


def day_of(hs: list[dict], k: int, times: list | None = None) -> dict | None:
    """Сводка дня k (по 24 часа, k=0 — первый день в hs)."""
    H, prev = hs[24 * k:24 * k + 24], hs[24 * (k - 1):24 * k] if k else []
    if len(H) < 24:
        return None
    day_h = H[DAY[0]:DAY[1]]
    tmax = max((max(h["t"]) for h in day_h if h["t"]), default=0)
    psum, pp, wind = sum(h["p"] for h in H), max(h["pp"] for h in H), max(h["w"] for h in day_h)
    night = [min(h["t"]) for h in (prev[20:] + H[:8]) if h["t"]]
    snow = any(h["c"] in (71, 73, 75, 77, 85, 86) for h in day_h)
    f = {"H": H, "tmax": tmax, "dry": psum < DRY_MM and pp <= DRY_PROB, "sun": max(h["c"] for h in day_h) <= 2,
         "calm": wind <= CALM_KMH, "rain_before": sum(h["p"] for h in prev) >= DRY_MM, "wet": psum >= WET_MM or pp >= WET_PROB,
         "snow": snow, "windy": wind >= WINDY_KMH, "wind": wind, "tnight": min(night) if night else tmax}
    if times and len(times) > 24 * k:
        f["dow"] = date.fromisoformat(str(times[24 * k])[:10]).weekday()
    return f


def hour_ok(wx: dict, h: dict) -> bool:
    """Подходит ли час под заказ. Тепло — по самой холодной модели, «не жарче» — по самой тёплой."""
    t, tx, pp, wm = (_num(wx.get(k)) for k in ("t", "tx", "pp", "wmax"))
    if pp is None and wx.get("dry"):
        pp = DRY_PROB
    if wm is None and wx.get("calm"):
        wm = CALM_KMH
    return (bool(h["t"]) and (t is None or min(h["t"]) >= t) and (tx is None or max(h["t"]) <= tx)
            and (pp is None or (h["pp"] <= pp and (pp > DRY_PROB or h["p"] < 0.1)))
            and (wm is None or h["w"] <= wm) and (not wx.get("sun") or h["c"] <= 2))


def _num(v):
    return None if v in (None, "") else float(v)


def span(wx: dict) -> tuple[int, int, int]:
    """Часы заказа (с, до) и сколько часов подряд нужно."""
    a, b = (wx.get("h") or DAY)[:2] if isinstance(wx.get("h"), list) and len(wx["h"]) >= 2 else DAY
    a, b = max(0, min(23, int(a))), max(1, min(24, int(b)))
    if b <= a:
        a, b = DAY
    return a, b, max(1, min(b - a, int(wx.get("need") or NEED)))


def window(wx: dict, f: dict) -> tuple[int, int] | None:
    """Самая длинная полоса подходящих часов в заказанных часах, если она не короче нужного: (с, до)."""
    a, b, need = span(wx)
    best, run = None, None
    for i in range(a, b):
        if hour_ok(wx, f["H"][i]):
            run = (run[0], i + 1) if run else (i, i + 1)
            if run[1] - run[0] >= need and (not best or run[1] - run[0] > best[1] - best[0]):
                best = run
        else:
            run = None
    return best


def _orders(c):
    """(tg_id, заказы погоды): живые семена и цели с wx; кто выключил напоминания — пропускаем."""
    for r in c.execute("SELECT tg_id, data FROM state").fetchall():
        try:
            d = json.loads(r["data"])
            seeds = [s for s in (d.get("nunu-seeds") or []) if isinstance(s, dict) and isinstance(s.get("wx"), dict) and not s.get("life")]
            seeds += [{"pid": g.get("id"), "r": g.get("t", ""), "wx": g["wx"]} for g in (d.get("nunu-goals") or [])
                      if isinstance(g, dict) and isinstance(g.get("wx"), dict) and not g.get("done") and not g.get("gone")]  # «Моя цель» тоже
        except Exception:
            continue
        if (d.get("nunu-prefs") or {}).get("remind") is not False:
            yield r["tg_id"], seeds


def _cached(cache: dict, ll: str, get):
    if ll not in cache:
        try:
            cache[ll] = get(ll)
        except Exception as e:
            log.info("Прогноз %s: %s", ll, e)
            cache[ll] = None
    return cache[ll]


def recheck(today: date, get=None) -> list[tuple[int, str, str, str]]:
    """Утром в день, про который вчера сказали «подходит», смотрим свежий прогноз. Разошёлся — пишем уточнение
    и забываем окно: когда погода снова сойдётся, бот напишет заново. Сошёлся — молчим."""
    out, cache, get = [], {}, get or (lambda ll: forecast(ll, on=today))  # тот самый день, про который писали вечером
    with closing(nunu._db()) as c, c:
        for uid, seeds in _orders(c):
            for s in seeds:
                wx, kind = s["wx"], "wx:" + str(s.get("pid") or "")[:40]
                r = c.execute("SELECT at FROM reminders WHERE tg_id=? AND kind=?", (uid, kind)).fetchone()
                if warn(wx) or not s.get("pid") or not r or r["at"] != today.isoformat():
                    continue
                f = _cached(cache, str(wx.get("ll") or ""), get)
                if not f or fits(wx, f):
                    continue
                c.execute("DELETE FROM reminders WHERE tg_id=? AND kind=?", (uid, kind))
                text, rain = fix_text(wx, f, wx.get("what") or s.get("r", ""))
                out.append((uid, text, s["pid"], ("snow" if f.get("snow") else "rain") if rain else "wind"))
    return out


def fix_text(wx: dict, f: dict, what: str) -> tuple[str, bool]:
    """Утреннее уточнение: что теперь в заказанные часы."""
    a, b, _ = span(wx)
    H = (f.get("H") or [])[a:b]
    rain = any(h["p"] >= 0.1 for h in H) if H else not f.get("dry", True)
    head = f"Прогноз на сегодня изменился: с {a} до {b} {rng(H)}" if H else "Прогноз на сегодня изменился"
    return (f"🌦 Уточнение. {head}{', будут осадки' if rain else ''}\n«{what}»\n"
            "Перенесём: бот напишет, когда погода снова подойдёт 🌱"), rain


def due(today: date, get=forecast) -> list[tuple[int, str, str]]:
    """Кому написать сегодня вечером про завтра: (tg_id, текст, pid). Окно — подряд идущие подходящие дни:
    про одно окно пишем один раз; отметки в таблице reminders (kind wx:<pid> = день, про который написали)."""
    out, tomorrow, cache = [], today + timedelta(days=1), {}
    with closing(nunu._db()) as c, c:
        for uid, seeds in _orders(c):
            lr = c.execute("SELECT at FROM reminders WHERE tg_id=? AND kind='wxlast'", (uid,)).fetchone()
            last = json.loads(lr["at"]) if lr else []
            for s in seeds:
                ll, kind = str(s["wx"].get("ll") or ""), "wx:" + str(s.get("pid") or "")[:40]
                if not ll or not s.get("pid"):
                    continue
                f = _cached(cache, ll, get)
                if not f or not fits(s["wx"], f):
                    continue
                prev = c.execute("SELECT at FROM reminders WHERE tg_id=? AND kind=?", (uid, kind)).fetchone()
                c.execute("INSERT INTO reminders VALUES(?,?,?) ON CONFLICT(tg_id, kind) DO UPDATE SET at=excluded.at",
                          (uid, kind, tomorrow.isoformat()))
                if prev and prev["at"] in (today.isoformat(), tomorrow.isoformat()):
                    continue  # то же окно: вчера уже писали про сегодня
                text, line = message(s, f, tomorrow, last)
                last = (last + [line])[-LAST:]
                out.append((uid, text, s["pid"], wx_pic(s["wx"], f, uid, s["pid"])))
            c.execute("INSERT INTO reminders VALUES(?, 'wxlast', ?) ON CONFLICT(tg_id, kind) DO UPDATE SET at=excluded.at",
                      (uid, json.dumps(last, ensure_ascii=False)))
    return out


async def send(bot, uid: int, text: str, pid: str, pic="sun") -> None:
    from aiogram.types import FSInputFile, InlineKeyboardButton, InlineKeyboardMarkup
    t_ = nunu.user_tr(uid)
    text = t_(text)
    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=t_("Сделаю"), callback_data=f"wx:y:{pid}"),
        InlineKeyboardButton(text=t_("Не сейчас"), callback_data=f"wx:n:{pid}")]])
    f = pic if isinstance(pic, nunu.Path) else nunu.pic_file(pic)
    try:
        if f.exists() and len(text) <= 1024:
            await bot.send_photo(uid, FSInputFile(f), caption=text, reply_markup=kb)
        else:
            await bot.send_message(uid, text, reply_markup=kb)
    except Exception as e:
        log.info("Не отправил погоду %s: %s", uid, e)


def answer(data: str, rnd=random) -> str:
    """Ответ на кнопку: «Сделаю» или «Не сейчас» — без вины и без счётчиков."""
    return pick(YES if data.startswith("wx:y:") else NO, [], rnd)


async def loop(bot) -> None:
    """Дважды в сутки: вечером в HOUR_UTC — про завтра, утром в HOUR_AM_UTC — уточнение, если прогноз разошёлся.
    Прогноз тянется в потоке, чтобы не держать бота."""
    while True:
        now = datetime.now(timezone.utc)
        target = min(t + timedelta(days=1) if t <= now else t for t in
                     (now.replace(hour=h, minute=0, second=0, microsecond=0) for h in (HOUR_UTC, HOUR_AM_UTC)))
        await asyncio.sleep((target - now).total_seconds())
        try:
            run = due if target.hour == HOUR_UTC else recheck
            for uid, text, pid, pic in await asyncio.to_thread(run, datetime.now(timezone.utc).date()):
                await send(bot, uid, text, pid, pic)
                await asyncio.sleep(0.05)
        except Exception as e:
            log.warning("Погода: %s", e)
