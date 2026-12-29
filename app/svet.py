"""💡 Отключения света: человек выбирает место и очередь, бот заранее предупреждает (по умолчанию за 30 и 10 минут),
чтобы успеть сохранить работу и выключить компьютер. Ещё присылает график на завтра и пишет, если график изменился.

Источники (07.12.2026):
- Yasno (ДТЭК) — официальный API: Киев (регион 25, ДСО 902), Днепр ДТЭК (3/301), Днепропетровщина ЦЭК (3/303);
  там же поиск очереди по адресу (улица → дом → очередь).
- ДТЭК Киевские региональные и Одесские сети: сайты ДТЭК закрыты от программ, берём их же данные из открытого
  зеркала uapowerguardkit/outage-data-ua (копия графика с сайта ДТЭК каждые несколько минут). Оно же — запасной
  источник для Киева и Днепра, если Yasno не отвечает серверу. Очередь — выбрать самому (подсказка: сайт ДТЭК).
- Закарпатьеоблэнерго (платформа inneti): график — картинка-таблица (12 подочередей × 24 часа, цвет = нет света),
  читаем её по пикселям (from_gpv_png); поиск очереди по адресу: населённый пункт → улица → дом.
- Прочие области (Львов, Николаев, Черкассы…) публикуют картинки и посты — добавлять по одной, когда попросят.
Аварийные отключения графиков не имеют — о них бот не знает.
"""
from __future__ import annotations

import asyncio
import json
import logging
import math
import re
import threading
import time
import urllib.parse
import urllib.request
from contextlib import closing
from datetime import date, datetime, timedelta
from io import BytesIO
from zoneinfo import ZoneInfo

from fastapi import Header
from aiogram import F, Router
from aiogram.exceptions import TelegramForbiddenError
from aiogram.types import (CallbackQuery, InlineKeyboardButton as B, InlineKeyboardMarkup, KeyboardButton, Message,
                           ReplyKeyboardMarkup, ReplyKeyboardRemove)

from . import config, i18n_web, nunu

log = logging.getLogger("svet")
KYIV = ZoneInfo("Europe/Kyiv")
YS = "https://app.yasno.ua/api/blackout-service/public/shutdowns/"
MIRROR = "https://raw.githubusercontent.com/uapowerguardkit/outage-data-ua/main/data/{}.json"
# Черновцы: сайт облэнерго отвечает только из Украины. Этот набор собирает сервер в Украине каждые 15 минут. В MIRROR Черновцы тоже есть,
# но 29.12 там пропали вечерние отключения, поэтому берём отсюда
SVIT = "https://raw.githubusercontent.com/ABovsh/svitlyachok-data/main/data/{}.json"
# место: название, (регион, ДСО) Yasno, файл зеркала, сайт, где узнать очередь,
# свой источник облэнерго: ("inneti", адрес API, вид картинки, есть ли поиск по адресу) | ("loe", адрес) | ("mk", адрес)
REG = {
    "kyiv": ("Киев", (25, 902), "kyiv", "https://www.dtek-kem.com.ua/ua/shutdowns", None),
    "kyiv-region": ("Киевская область", None, "kyiv-region", "https://www.dtek-krem.com.ua/ua/shutdowns", None),
    "dnipro": ("Днепр и область (ДТЭК)", (3, 301), "dnipro", "https://www.dtek-dnem.com.ua/ua/shutdowns", None),
    "dnipro-cek": ("Днепропетровщина (ЦЭК)", (3, 303), None, "https://cek.dp.ua", None),
    "odesa": ("Одесская область", None, "odesa", "https://www.dtek-oem.com.ua/ua/shutdowns", None),
    "zakarpattia": ("Закарпатская область", None, None, "https://outage.zakarpat.energy/schedule_queues",
                    ("inneti", "https://api-outage-zakarpat-energy.inneti.net", "gpv", True)),
    "volyn": ("Волынская область", None, None, "https://www.voe.com.ua/disconnection/detailed",
              ("inneti", "https://api-voe-poweron.inneti.net", "voe", False)),
    "lviv": ("Львовская область", None, None, "https://poweron.loe.lviv.ua",
             ("loe", "https://api.loe.lviv.ua/api/menus?page=1&type=photo-grafic")),
    "mykolaiv": ("Николаевская область", None, None, "https://off.energy.mk.ua", ("mk", "https://off.energy.mk.ua/api")),
    "zaporizhzhia": ("Запорожская область", None, "zaporizhzhia", "https://www.zoe.com.ua/outage/", ("page", "https://www.zoe.com.ua/outage/")),
    "chernivtsi": ("Черновицкая область", None, "svit:chernivtsi", "https://oblenergo.cv.ua/shutdowns/", ("cv", "https://oblenergo.cv.ua/shutdowns/")),
    "cherkasy": ("Черкасская область", None, None, "https://www.cherkasyoblenergo.com",
                 ("ck", "https://www.cherkasyoblenergo.com/api/v1")),
}
# ponytail: место по координатам — ближайший центр в радиусе (км); границы областей точнее не нужны, человек поправит
NEAR = (("kyiv", 50.45, 30.52, 17), ("dnipro", 48.46, 35.04, 25), ("odesa", 46.48, 30.73, 25),
        ("zakarpattia", 48.45, 23.2, 120), ("volyn", 51.2, 25.0, 110), ("lviv", 49.7, 24.0, 110), ("mykolaiv", 47.2, 31.9, 130), ("cherkasy", 49.2, 31.6, 120), ("zaporizhzhia", 47.6, 35.6, 130), ("chernivtsi", 48.3, 25.9, 70), ("kyiv-region", 50.3, 30.6, 140), ("dnipro", 48.4, 35.1, 160), ("odesa", 46.7, 30.2, 220))
LEADS = ("30,10", "60,15", "15", "5")
TTL = 300  # график из источника — не чаще раза в 5 минут на место
NAMES = ("🏠 Дом", "👵 Родители", "💼 Работа", "🏡 Дача", "📍 Ещё адрес")  # 0 — главный адрес, остальные — дополнительные
MAX_MORE = 4
ADDING: dict[int, int] = {}  # кто сейчас добавляет ещё адрес: номер имени из NAMES
PEND: dict[int, dict] = {}  # кто сейчас вводит улицу/дом (в памяти: после перезапуска просто начать заново)
CACHE: dict[str, tuple[float, dict]] = {}
FAILED: dict[str, float] = {}  # когда источники места последний раз промолчали
router = Router()
SOLO = Router()  # только у отдельного бота света: /start и прочие сообщения → меню
MOVED = Router()  # у @JOYDAO_bot, когда свет в отдельном боте: /svet и старые кнопки ведут туда


def solo() -> bool:
    """17.12: предупреждения в отдельном боте (SVET_BOT_TOKEN в .env), чтобы @JOYDAO_bot оставался про JoyDAO."""
    return bool(config.SVET_BOT_TOKEN and config.SVET_BOT_USERNAME)


def bot_name() -> str:
    return config.SVET_BOT_USERNAME if solo() else config.BOT_USERNAME


def links(page: str) -> str:
    """Кнопки сайта «Предупреждать в Telegram» (и из админки) — в бот света."""
    return page.replace("t.me/JOYDAO_bot?start=svet", f"t.me/{bot_name()}?start=svet")


# ---------- данные ----------
def _get(url: str, raw: bool = False):
    req = urllib.request.Request(url, headers={"User-Agent": "joydao-svet/1.0 (+https://joydao.org/svet)", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as r:
        b = r.read()
    return b if raw else json.loads(b.decode("utf-8"))


def merge(iv: list) -> list:
    """Отрезки «нет света» по порядку, стыкующиеся склеены (в т. ч. через полночь)."""
    out = []
    for a, b in sorted(iv):
        if out and a <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def yasno_emergency(j: dict) -> dict:
    """{очередь: {дни}}, когда вместо графика действуют аварийные (экстренные) отключения."""
    out = {}
    for g, v in j.items():
        for d in (v.get("today"), v.get("tomorrow")) if isinstance(v, dict) else ():
            if d and d.get("date") and "Emergency" in str(d.get("status") or ""):
                out.setdefault(g, set()).add(datetime.fromisoformat(d["date"]).date())
    return out


# Объявление на сайте ДТЭК для всей области. Если названы город или район, часы остальных в силе — такое не трогаем.
EMERG_RE = re.compile(r"(?i)^\W*за наказом нек.{0,40}?введені екстрені відключення електроенергії\s*\.")


def from_yasno(j: dict) -> tuple[dict, set]:
    """({очередь: [(начало, конец)]}, {очередь: {дни с готовым графиком}}) из Yasno: минуты от полуночи, Definite = свет выключат.
    Дни — у каждой очереди свои: одна уже с графиком, другая ещё ждёт."""
    out, days = {}, {}
    for g, v in j.items():
        if not isinstance(v, dict):
            continue
        iv = []
        for day in ("today", "tomorrow"):
            d = v.get(day) or {}
            st = str(d.get("status") or "")
            if not d.get("date") or st == "WaitingForSchedule" or "Emergency" in st:
                continue  # графика ещё нет или действуют аварийные — по нему не предупреждаем
            base = datetime.fromisoformat(d["date"]).replace(tzinfo=None, hour=0, minute=0)
            days.setdefault(g, set()).add(base.date())
            iv += [(at(base, s["start"]), at(base, s["end"])) for s in d.get("slots") or []
                   if s.get("type") == "Definite"]
        out[g] = merge(iv)
    return out, days


def at(base: datetime, mins: int) -> datetime:
    return (base + timedelta(minutes=mins)).replace(tzinfo=KYIV)


def from_mirror(j: dict) -> tuple[dict, dict]:
    """Тот же вид из данных ДТЭК: по часам "1".."24": no — весь час без света, first/second — первые/вторые 30 минут."""
    out, days = {}, {}
    for ts, groups in ((j.get("fact") or {}).get("data") or {}).items():
        base = datetime.fromtimestamp(int(ts), KYIV).replace(tzinfo=None, hour=0, minute=0)
        for gk, hours in groups.items():
            g = gk.replace("GPV", "")
            days.setdefault(g, set()).add(base.date())
            iv = out.setdefault(g, [])
            for h in range(1, 25):
                v = hours.get(str(h))
                for half, off in ((0, v in ("no", "first")), (30, v in ("no", "second"))):
                    if off:
                        m = (h - 1) * 60 + half
                        iv.append((at(base, m), at(base, m + 30)))
    return {g: merge(iv) for g, iv in out.items()}, days


def from_svit(j: dict, now: datetime | None = None) -> tuple[dict, dict]:
    """48 получасов на очередь: 0 — отключение, 1 — свет, 3 — возможно заживлены (не предупреждаем, как в from_cv).
    checked обновляется хотя бы раз в час: молчит больше трёх часов — сборщик встал, такому графику не верим."""
    if (now or datetime.now(KYIV)) - datetime.fromisoformat(j["checked"]) > timedelta(hours=3):
        raise ValueError("данные давно не проверялись")
    out, days = {}, {}
    for d, gs in (j.get("days") or {}).items():
        base = datetime.fromisoformat(d)
        for g, s in gs.items():
            if len(s) != 48:
                raise ValueError(f"не 48 получасов: {d} {g}")
            days.setdefault(g, set()).add(base.date())
            out.setdefault(g, []).extend((at(base, a * 30), at(base, b * 30)) for a, b in _runs(c == "0" for c in s))
    return {g: merge(iv) for g, iv in out.items()}, days


def _runs(flags) -> list:
    """Отрезки подряд идущих True: [(начало, конец)]."""
    out, a = [], None
    for i, f in enumerate(list(flags) + [False]):
        if f and a is None:
            a = i
        elif not f and a is not None:
            out.append((a, i))
            a = None
    return out


def from_gpv_png(png: bytes, day: date) -> dict:
    """{очередь: отрезки} из картинки-графика облэнерго: таблица 12 строк (1.1…6.2) × 24 часа, каждый час делится
    пополам; цветная половина — света нет. Линии таблицы чёрные: часы — последние 24 широких столбца между
    вертикальными линиями, строки — последние 12 высоких полос между горизонтальными. Сверено с 07.12.2026."""
    from PIL import Image
    im = Image.open(BytesIO(png)).convert("RGB")
    W, H = im.size
    g, px = im.convert("L").load(), im.load()
    vx = [x for x in range(W) if sum(g[x, y] < 70 for y in range(H)) > H * 0.4]
    cols = _gaps(vx, 20)[-24:]
    if len(cols) < 24:
        raise ValueError("не нашёл 24 часа в картинке")
    xa, xb = cols[0][0], cols[-1][1]
    hy = [y for y in range(H) if sum(g[x, y] < 70 for x in range(xa, xb)) > (xb - xa) * 0.6]
    rows = _gaps(hy, 15)[-12:]
    if len(rows) < 12:
        raise ValueError("не нашёл 12 строк в картинке")
    base, out = datetime(day.year, day.month, day.day), {}
    for n, (ya, yb) in enumerate(rows):
        y, halves = (ya + yb) // 2, []
        for a, b in cols:
            for x in (a + (b - a) // 4, a + 3 * (b - a) // 4):
                p = px[x, y]
                halves.append(max(p) - min(p) > 60)  # цвет, а не белый/серый
        out[f"{n // 2 + 1}.{n % 2 + 1}"] = [(at(base, i * 30), at(base, j * 30)) for i, j in _runs(halves)]
    return out


def _gaps(lines: list, min_w: int) -> list:
    """Промежутки шире min_w между линиями (линия — подряд идущие координаты)."""
    out, prev = [], None
    for v in lines:
        if prev is not None and v - prev > min_w:
            out.append((prev + 1, v))
        prev = v
    return out


def from_voe_png(png: bytes, day: date) -> dict:
    """{очередь: отрезки} из картинки Волыньоблэнерго: две таблицы (00–12 и 12–24), в каждой 12 строк (1.1…6.2) ×
    24 получаса; клетки голубые (свет есть) и тёмно-синие (нет), между клетками белые щели. Клетки — полосы шириной
    и высотой 40–80 px, где почти всё голубое/синее; шапки с белым текстом рвутся на узкие куски и отпадают. Сверено с 07.12.2026."""
    from PIL import Image
    im = Image.open(BytesIO(png)).convert("RGB")
    W, H = im.size
    px = im.load()
    cell = lambda x, y: (lambda p: p[2] - p[0] > 20 and p[2] > 120)(px[x, y])
    cx = [sum(cell(x, y) for y in range(0, H, 2)) for x in range(W)]
    cols = [(a, b) for a, b in _runs(v > max(cx) * 0.5 for v in cx) if 40 <= b - a <= 80][-24:]
    if len(cols) < 24:
        raise ValueError("не нашёл 24 получаса в картинке")
    xa, xb = cols[0][0], cols[-1][1]
    ry = [sum(cell(x, y) for x in range(xa, xb, 2)) / ((xb - xa) / 2) for y in range(H)]
    rows = [(a, b) for a, b in _runs(v > 0.9 for v in ry) if 40 <= b - a <= 80]
    if len(rows) != 24:
        raise ValueError(f"строк в картинке {len(rows)}, жду 24")
    base, halves = datetime(day.year, day.month, day.day), {}
    for n, (ya, yb) in enumerate(rows):
        y = (ya + yb) // 2
        halves.setdefault(n % 12, []).extend(sum(px[(a + b) // 2, y]) < 450 for a, b in cols)
    return {f"{n // 2 + 1}.{n % 2 + 1}": [(at(base, i * 30), at(base, j * 30)) for i, j in _runs(h)] for n, h in halves.items()}


PNG = {"gpv": from_gpv_png, "voe": from_voe_png}
TIME_RE = re.compile(r"(\d{1,2}):(\d\d)\D{1,4}?(\d{1,2}):(\d\d)")


def from_text(text: str) -> tuple[dict, dict]:
    """График текстом, как у Львовоблэнерго: «…на 07.12.2026 … Група 1.1. Електроенергії немає з 12:00 до 16:00, з 22:00 до 24:00.»"""
    t = re.sub(r"<[^>]+>", "\n", text)
    m = re.search(r"на (\d\d)\.(\d\d)\.(\d{4})", t)
    if not m:
        return {}, {}
    day = date(int(m[3]), int(m[2]), int(m[1]))
    base, groups, days = datetime(day.year, day.month, day.day), {}, {}
    for g, rest in re.findall(r"Груп[аи]\s+(\d+\.\d+)\.?([^\n]*)", t):
        groups[g] = merge([(at(base, int(a) * 60 + int(b)), at(base, int(c) * 60 + int(d)))
                           for a, b, c, d in TIME_RE.findall(rest) if "немає" in rest])
        days[g] = {day}
    return groups, days


def from_loe(src: tuple, get=_get) -> tuple[dict, dict]:
    """Львовоблэнерго: пункты «Today» и «Tomorrow» с графиком текстом (rawHtml)."""
    groups, days = {}, {}
    for m in get(f"{src[1]}&_={int(time.time())}")[0].get("menuItems") or []:
        if m.get("name") in ("Today", "Tomorrow") and m.get("rawHtml"):
            g, d = from_text(m["rawHtml"])
            for k, iv in g.items():
                groups[k] = merge(groups.get(k, []) + iv)
                days.setdefault(k, set()).update(d[k])
    return groups, days


def from_mk(src: tuple, get=_get) -> tuple[dict, dict]:
    """Николаевоблэнерго: активные графики (сутки) — получасы (time_series) × очереди ГПВ (тип 3), OFF/SURE_OFF — нет света."""
    api = src[1]
    names = {q["id"]: q["name"] for q in get(f"{api}/outage-queue/by-type/3")}
    slots = {t["id"]: t["start"][:5] for t in get(f"{api}/schedule/time-series")}
    groups, days = {g: [] for g in names.values()}, {}
    for sch in get(f"{api}/v2/schedule/active"):
        day = datetime.fromisoformat(sch["from"].replace(".000000Z", "+00:00")).astimezone(KYIV).date()
        base = datetime(day.year, day.month, day.day)
        for g in names.values():
            days.setdefault(g, set()).add(day)
        for x in sch.get("series") or []:
            g, st = names.get(x.get("outage_queue_id")), slots.get(x.get("time_series_id"))
            if g and st and x.get("type") in ("OFF", "SURE_OFF"):
                m = int(st[:2]) * 60 + int(st[3:])
                groups[g].append((at(base, m), at(base, m + 30)))
    return {g: merge(iv) for g, iv in groups.items()}, days




def from_inneti(inn: tuple, get=_get) -> tuple[dict, dict]:
    """График облэнерго на платформе inneti: картинки «сегодня» и «завтра» (пустая — графика ещё нет)."""
    _, host, kind, _ = inn
    groups, days, today = {}, {}, datetime.now(KYIV).date()
    for key, day in (("pw_gpv_image_today", today), ("pw_gpv_image_tomorrow", today + timedelta(days=1))):
        j = get(f"{host}/api/options?option_key={key}")
        o = ((j if isinstance(j, list) else j.get("hydra:member")) or [{}])[0]  # с Accept: json — просто список
        if not o.get("value"):
            continue
        # ponytail: «сегодня» верим по ключу; если облэнерго не сменит картинку после полуночи — покажем вчерашнюю
        for g, iv in PNG[kind](get(host + o["value"], raw=True), day).items():
            groups[g] = merge(groups.get(g, []) + iv)
            days.setdefault(g, set()).add(day)
    return groups, days


MONTHS = ("січня", "лютого", "березня", "квітня", "травня", "червня", "липня", "серпня", "вересня", "жовтня", "листопада", "грудня")
SPAN_RE = re.compile(r"(\d{1,2})\s*:\s*(\d\d)\s*[-–—]\s*(\d{1,2})\s*:\s*(\d\d)")


def plain(html: str) -> str:
    """Текст из HTML: абзацы — строки, прочие теги убраны без пробела («16</b>:00» → «16:00»)."""
    t = re.sub(r"(?i)<(br|/p|/div|/li|/h\d)[^>]*>", "\n", html)
    return re.sub(r"<[^>]+>", "", t).replace("&nbsp;", " ")


def from_lines(text: str, day: date) -> dict:
    """Строки «1.1 16:00 - 20:00, 23:00 - 24:00» → {очередь: отрезки} на день."""
    base, out = datetime(day.year, day.month, day.day), {}
    for line in text.split("\n"):
        m = re.match(r"\s*(\d)\s*\.\s*(\d)\b(.*)", line)
        if m:
            out[f"{m[1]}.{m[2]}"] = merge(out.get(f"{m[1]}.{m[2]}", []) + [
                (at(base, int(a) * 60 + int(b)), at(base, int(c) * 60 + int(d))) for a, b, c, d in SPAN_RE.findall(m[3])])
    return out


def from_cherkasy(src: tuple, get=_get) -> tuple[dict, dict]:
    """Черкассыоблэнерго: новости «…графік погодинних відключень (ГПВ) на 7 грудня» с часами по очередям;
    на каждый день берём самую свежую новость."""
    api, best = src[1], {}
    j = get(f"{api}/posts/main?lang=uk&limit=30")
    for p in j.get("data") or [] if isinstance(j, dict) else j:
        m = re.search(r"(?i)графік погодинних відключень.*?на (\d{1,2}) (" + "|".join(MONTHS) + ")", p.get("title") or "")
        if not m:
            continue
        pub = datetime.fromisoformat(p["publishedAt"][:19])
        day = day_of(m[1], m[2], pub.date())
        if day not in best or p["publishedAt"] > best[day]["publishedAt"]:
            best[day] = p
    groups, days = {}, {}
    for day, p in best.items():
        for g, iv in from_lines(plain(get(f"{api}/posts/{p['slug']}?lang=uk")["data"]["content"]), day).items():
            groups[g] = merge(groups.get(g, []) + iv)
            days.setdefault(g, set()).add(day)
    return groups, days


def day_of(d: str, mon: str, now: date | None = None) -> date:
    """«7», «грудня» → дата ближе всего к сегодня (на стыке декабря и января — с нужным годом)."""
    now = now or datetime.now(KYIV).date()
    m = MONTHS.index(mon.lower()) + 1
    return min((date(y, m, int(d)) for y in (now.year - 1, now.year, now.year + 1)), key=lambda x: abs((x - now).days))


def from_page(text: str, now: date | None = None) -> tuple[dict, dict]:
    """Страница с новостями-графиками, свежие сверху, как у Запорожьеоблэнерго:
    «ОНОВЛЕНО ГПВ НА 7 ГРУДНЯ …» и строки «1.1: 12:00 – 17:00, 22:00 – 24:00». На каждый день — первый (свежий) блок."""
    t = plain(text)
    rx = re.compile(r"(?i)(?:ГПВ|графік\w*)[^\n]{0,60}?\bна (\d{1,2}) (" + "|".join(MONTHS) + ")")
    heads = list(rx.finditer(t))
    groups, days = {}, {}
    for i, m in enumerate(heads):
        day = day_of(m[1], m[2], now)
        if any(day in d for d in days.values()):
            continue  # этот день уже взят из более свежего блока
        block = t[m.end():heads[i + 1].start() if i + 1 < len(heads) else len(t)]
        for g, iv in from_lines(block, day).items():
            groups[g] = merge(groups.get(g, []) + iv)
            days.setdefault(g, set()).add(day)
    return groups, days


def from_html(src: tuple, get=_get) -> tuple[dict, dict]:
    return from_page(get(src[1], raw=True).decode("utf-8", "ignore"))


def from_cv(src: tuple, get=_get) -> tuple[dict, dict]:
    """Черновцыоблэнерго: таблица на странице — группы 1…12 (div id="infN"), клетки по полчаса от текущего часа
    до 23:30: «в» — отключены, «з» — заживлены, «мз» — возможно заживлены (не предупреждаем)."""
    t = get(src[1], raw=True).decode("utf-8", "ignore")
    m = re.search(r'id="gsv".*?(\d\d)\.(\d\d)\.(\d{4})', t, re.S)
    if not m:
        return {}, {}
    day = date(int(m[3]), int(m[2]), int(m[1]))
    base, groups, days = datetime(day.year, day.month, day.day), {}, {}
    for g, body in re.findall(r'id="inf(\d+)"[^>]*>(.*?)</div>', t, re.S):
        if g in groups:
            continue
        cells = re.findall(r">\s*(в|з|мз)\s*<", body)
        start = 24 * 60 - 30 * len(cells)  # последняя клетка — 23:30
        groups[g] = [(at(base, start + i * 30), at(base, start + j * 30)) for i, j in _runs(c == "в" for c in cells)]
        days[g] = {day}
    return groups, days


# Почему у дня нет графика (29.12): раньше на всё был один ответ «график ещё готовится»
EMERG: dict = {}  # место: {очередь: {дни с аварийными отключениями}}
SHUT: set = set()  # места, чей источник сейчас не отвечает серверу и данных на сегодня нет
SILENT: dict[str, float] = {}  # когда сайт облэнерго последний раз не ответил, а у места есть зеркало
WHY = {"emergency": "аварийные отключения, графики сейчас не действуют",
       "shut": "график сюда не загрузился, он есть на сайте облэнерго",
       "none": "облэнерго пока не публиковало график"}


def why(reg: str, grp: str, day: date) -> str:
    return "emergency" if day in EMERG.get(reg, {}).get(grp, ()) else "shut" if reg in SHUT else "none"


SRC = {"inneti": from_inneti, "loe": from_loe, "mk": from_mk, "ck": from_cherkasy, "page": from_html, "cv": from_cv}


def schedule(reg: str, get=_get) -> tuple[dict, dict]:
    """График места ({очередь: отрезки}, {дни}): сначала Yasno, если нет — зеркало ДТЭК. Пусто — источники молчат."""
    hit = CACHE.get(reg)
    if hit and time.time() - max(hit[0], FAILED.get(reg, 0)) < TTL:  # источник молчал — не ждать тайм-аут на каждом запросе
        return hit[1]
    _, ys, mirror, _, inn = REG[reg]
    data, emerg, bad = ({}, {}), {}, False
    if inn and mirror and time.time() - SILENT.get(reg, 0) < 3 * 3600:  # сайт закрыт для сервера — не ждать его каждые 5 минут, сразу зеркало
        bad = True
    elif inn:
        try:
            data = SRC[inn[0]](inn, get)
        except Exception as e:
            bad, SILENT[reg] = True, time.time()
            log.info("Облэнерго %s: %s", reg, e)
    if ys:
        try:
            j = get(f"{YS}regions/{ys[0]}/dsos/{ys[1]}/planned-outages")
            data, emerg = from_yasno(j), yasno_emergency(j)
        except Exception as e:
            bad = True
            log.info("Yasno %s: %s", reg, e)
    if not data[0] and mirror:
        try:
            svit = mirror.startswith("svit:")
            j = get(SVIT.format(mirror[5:]) if svit else MIRROR.format(mirror))
            data = (from_svit if svit else from_mirror)(j)
            if EMERG_RE.match(str((j.get("attention") or {}).get("text") or "")):
                today = datetime.now(KYIV).date()
                emerg = {g: {today} for g in data[0]}
                data = ({g: [x for x in iv if x[0].date() != today] for g, iv in data[0].items()},
                        {g: d - {today} for g, d in data[1].items()})
        except Exception as e:
            bad = True
            log.info("Зеркало %s: %s", reg, e)
    if data[0] or not bad:
        EMERG[reg] = emerg
    (SHUT.add if bad and not any(datetime.now(KYIV).date() in d for d in data[1].values()) else SHUT.discard)(reg)
    if data[0] or not hit:
        CACHE[reg] = (time.time(), data)
    else:  # старые данные остаются, время «проверено» — их; повтор — через TTL
        FAILED[reg] = time.time()
    return data if data[0] or not hit else hit[1]


def _addr(reg: str, what: str, get=_get, **q):
    r, d = REG[reg][1]
    q = {"regionId": r, **q, "dsoId": d}
    return get(f"{YS}addresses/v2/{what}?{urllib.parse.urlencode(q)}")


def inneti(reg: str, what: str, get=_get, **q):
    q = {"pagination": "false", **q}
    return get(f"{REG[reg][4][1]}/api/{what}?{urllib.parse.urlencode(q)}")


def house_group(rows: list, house: str) -> str | None:
    """Очередь дома из ответа pw_address_queues: дом в списке buildingNames; одна запись на улицу — её очередь."""
    h = house.strip().lower().replace(" ", "")
    hit = {r["chergGpv"] for r in rows if h in [b.strip().lower().replace(" ", "") for b in str(r.get("buildingNames") or "").split(",")]}
    if not hit and len({r.get("chergGpv") for r in rows}) == 1:
        hit = {rows[0]["chergGpv"]}
    return hit.pop() if len(hit) == 1 and hit != {None} else None


def find_group(reg: str, street: int, house: int, get=_get) -> str:
    j = _addr(reg, "group", get, streetId=street, houseId=house)
    return f"{j['group']}.{j['subgroup']}"


def region_by(lat: float, lon: float) -> str | None:
    for reg, a, b, km in NEAR:
        if math.hypot((lat - a) * 111, (lon - b) * 111 * math.cos(math.radians(a))) <= km:
            return reg
    return None


def plot_ll(uid: int):
    """Координаты участка из игры (Мой участок → место), если человек их указал."""
    try:
        with closing(nunu._db()) as c:
            ll = (((nunu._owner_state(c, uid).get("nunu-plot") or {}).get("site") or {}).get("ll") or "")
        a, b = (float(x) for x in str(ll).split(","))
        return a, b
    except Exception:
        return None


# ---------- тексты ----------
def groups(sch: dict, reg: str = "") -> list:
    return sorted(sch, key=lambda g: tuple(int(x) for x in g.split(".") if x.isdigit())) or \
        ([str(n) for n in range(1, 13)] if reg == "chernivtsi" else []) or [f"{a}.{b}" for a in range(1, 7) for b in (1, 2)]


def web(reg: str = "", grp: str = "") -> dict:
    """GET /svet/api — гостевой режим на сайте: график очереди без бота и без входа."""
    if reg not in REG:
        return {"regs": [[k, v[0]] for k, v in REG.items()]}
    sch, dd = schedule(reg)
    inn, ys = REG[reg][4], REG[reg][1]
    out = {"groups": groups(sch, reg), "site": REG[reg][3],
           "addr": "city" if inn and inn[0] == "inneti" and inn[3] else "street" if ys and not inn else ""}
    if grp in out["groups"] or re.fullmatch(r"\d{1,2}\.\d", grp):  # очередь по адресу может быть вне списка
        d, iv, days = datetime.now(KYIV).date(), sch.get(grp, []), dd.get(grp, set())
        t = d + timedelta(days=1)
        out["days"] = [day_text(iv, d, "Сегодня", d in days, why(reg, grp, d))] + ([day_text(iv, t, "Завтра", True)] if t in days else [])
    return out


CITY = {"kyiv": "Київ", "dnipro": "Дніпро", "dnipro-cek": "Дніпро"}  # город Yasno для поиска переименованных улиц
KIND = r"(вулиця|вул\.?|провулок|пров\.?|площа|пл\.?|проспект|просп\.?|бульвар|бул\.?|узвіз|тупик)\s*"
OLD: dict = {}
NOMI = [threading.Lock(), 0.0]  # Nominatim: не чаще 1 запроса в секунду на весь сервер (правила OSM)


def renamed(city: str, q: str) -> list:
    """[(старое имя, новое)] улиц города по новому имени — из OpenStreetMap (old_name*). Облэнерго часто знает только
    старые названия, а люди — новые (07.12: Щепкіна → Кароя Тарці в Мукачеве)."""
    city = re.sub(r"^(м\.|с\.|смт\.?|селище)\s*", "", city.strip())
    q = re.sub(KIND, "", re.sub(r"[^\w\s'’-]", "", q), flags=re.I).strip()
    if len(q) < 3 or not city:
        return []
    key = (city.lower(), q.lower())
    if key not in OLD:  # Nominatim (поиск OSM): Overpass часто перегружен, а namedetails отдаёт все old_name*
        try:
            with NOMI[0]:  # ponytail: общий замок — запросы встают в очередь; хватит, пока поиск редкий
                time.sleep(max(0.0, NOMI[1] + 1.1 - time.monotonic()))
                NOMI[1] = time.monotonic()
                res = _get("https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode(
                    {"street": q, "city": city, "country": "Україна", "format": "jsonv2", "namedetails": 1, "limit": 10}))
        except Exception as e:
            log.info("Nominatim %s %s: %s", city, q, e)
            return []
        out = []
        for e in res:
            nd = e.get("namedetails") or {}
            if q.lower() not in (nd.get("name") or "").lower():
                continue  # нечёткие совпадения: другая улица, у которой «q» лишь в прошлом
            for o in ";".join(v for k, v in nd.items() if k.startswith("old_name") and k.count(":") <= 1).split(";"):
                core = re.sub(KIND, "", o, flags=re.I).strip()
                if core and (core, nd["name"]) not in out:
                    out.append((core, nd["name"]))
        OLD[key] = out[:4]
    return OLD[key]


def streets(reg: str, q: str, cid="", city: str = "", get=_get, full=True) -> list:
    """[[id, название]] улиц облэнерго; ничего — пробуем старые названия улицы (переименованные).
    full=False — набор на сайте по буквам: в OSM не ходим, сайт спросит full, когда человек допишет."""
    def find(s):
        if REG[reg][4] and REG[reg][4][0] == "inneti":
            return [[x["id"], x["name"]] for x in inneti(reg, "pw_streets", get, **{"city.id": cid, "name": s})]
        return [[x["id"], x["value"]] for x in _addr(reg, "streets", get, query=s)]
    out = find(q)[:10]
    if not out and full:
        for old, new in renamed(city or CITY.get(reg, ""), q):
            hit = find(old) or (find(old.split()[-1]) if " " in old else [])  # «Михайла Щепкіна» → «Щепкіна»
            out += [[i, f"{n} (сейчас: {new})"] for i, n in hit[:5] if [i, f"{n} (сейчас: {new})"] not in out]
    return out[:10]


def web_addr(reg: str, step: str, q: str = "", cid: str = "", sid: str = "", city: str = "", get=_get, full=True) -> dict:
    """GET /svet/addr — очередь по адресу на сайте, тот же путь, что в боте: (город →) улица → дом → очередь."""
    if reg not in REG:
        return {}
    q, inn = q.strip()[:40], web(reg)["addr"] == "city"  # ponytail: web() берёт график из кэша — лишнего запроса нет
    if step == "city" and inn:
        return {"list": [[x["id"], x["name"] + (f" ({x['otg']['name']})" if (x.get("otg") or {}).get("name") else "")]
                         for x in inneti(reg, "pw_cities", get, name=q)[:10]]}
    if step == "street":
        return {"list": streets(reg, q, cid, city[:60], get, full)}
    if step == "house" and inn:
        return {"grp": house_group(inneti(reg, "pw_address_queues", get, **{"city.id": cid, "street.id": sid}), q)}
    if step == "house":
        return {"list": [[x["id"], x["value"]] for x in _addr(reg, "houses", get, streetId=sid, query=q)[:24]]}
    if step == "group":
        return {"grp": find_group(reg, int(sid), int(q), get)}
    return {}


def spans(iv: list, day) -> str:
    """«06:00–11:00, 14:30–21:00» — отрезки, задевающие этот день; через полночь — до 24:00 / с 00:00."""
    out = []
    for a, b in iv:
        if a.date() <= day <= (b - timedelta(seconds=1)).date():
            s = a.strftime("%H:%M") if a.date() == day else "00:00"
            e = b.strftime("%H:%M") if b.date() == day else "24:00"
            out.append(f"{s}–{e}")
    return ", ".join(out)


def day_text(iv: list, day, word: str, known: bool, no: str = "none") -> str:
    if not known:
        return f"{word}: {WHY[no]}"
    s = spans(iv, day)
    return f"{word} свет выключат: {s}" if s else f"{word} по графику свет весь день 💡"


def off_min(iv: list, day) -> int:
    """Сколько минут этого дня без света по графику."""
    d0 = datetime.combine(day, datetime.min.time(), KYIV)
    return round(sum(max(0, (min(b, d0 + timedelta(days=1)) - max(a, d0)).total_seconds()) for a, b in iv) / 60)


def dur(mins: int) -> str:
    """«2 ч 10 мин», «3 ч», «45 мин»."""
    h, m = divmod(max(0, round(mins)), 60)
    return f"{h} ч {m} мин" if h and m else f"{h} ч" if h else f"{m} мин"


def bar(iv: list, day) -> str:
    """День в две строки по 12 часов: 🟩 свет есть, 🟥 нет, 🟨 часть часа."""
    d0 = datetime.combine(day, datetime.min.time(), KYIV)
    cells = []
    for h in range(24):
        a0, b0 = d0 + timedelta(hours=h), d0 + timedelta(hours=h + 1)
        off = sum(max(0, (min(b, b0) - max(a, a0)).total_seconds()) for a, b in iv)
        cells.append("🟥" if off >= 3540 else "🟨" if off > 60 else "🟩")
    return f"00 {''.join(cells[:12])}\n12 {''.join(cells[12:])}"


def day_block(iv: list, day, word: str, known: bool, no: str = "none") -> str:
    """Строка дня + сколько без света + полоса."""
    t = day_text(iv, day, word, known, no)
    m = off_min(iv, day) if known else 0
    return f"{t}\nБез света {dur(m)}\n{bar(iv, day)}" if m else t


def now_text(iv: list, now: datetime) -> str:
    """Что сейчас: свет есть/нет и когда это изменится."""
    cur = next(((a, b) for a, b in iv if a <= now < b), None)
    if cur:
        return f"Сейчас света нет по графику. Включат в {cur[1].strftime('%H:%M')} — через {dur((cur[1] - now).total_seconds() / 60)}"
    nxt = next((a for a, _ in iv if a > now), None)
    if nxt and nxt - now < timedelta(hours=36):
        return f"Сейчас свет есть ✅ Выключат в {nxt.strftime('%H:%M')} — через {dur((nxt - now).total_seconds() / 60)}"
    return "Сейчас свет есть ✅"


def short_now(iv: list, now: datetime, known: bool, no: str = "none") -> str:
    """Одна строка про дополнительный адрес."""
    if not known:
        return WHY[no]
    cur = next(((a, b) for a, b in iv if a <= now < b), None)
    if cur:
        return f"света нет до {cur[1].strftime('%H:%M')}"
    nxt = next((a for a, _ in iv if a > now), None)
    return f"свет есть, выключат в {nxt.strftime('%H:%M')}" if nxt and nxt - now < timedelta(hours=24) else "свет есть"


def sig_min(sig: str) -> int:
    """Минуты без света по подписи дня «06:00–11:00, 21:00–24:00» (так хранится прошлый график)."""
    t = lambda x: int(x[:2]) * 60 + int(x[3:5])
    return sum(t(p[6:11]) - t(p[:5]) for p in sig.split(", ") if len(p) == 11)


def changed_text(grp: str, iv: list, day, word: str, prev: str) -> str:
    """«Было → стало»: новый график дня, старые часы, итог без света."""
    old, new = sig_min(prev), off_min(iv, day)
    t = f"🔄 График изменился, очередь {grp}\n{day_text(iv, day, word, True)}\nБыло: {prev if prev != '-' else 'свет весь день'}"
    if new and old and old != new:
        t += f"\nБез света {dur(new)} вместо {dur(old)}" + (" 👍" if new < old else "")
    elif new:
        t += f"\nБез света {dur(new)}"
    return t + (f"\n{bar(iv, day)}" if new else "")


def leads_text(leads: str) -> str:
    return " и ".join(leads.split(","))


def warn_text(mins: int, grp: str, a: datetime, b: datetime) -> str:
    return (f"⚡ Через {mins} мин выключат свет: с {a.strftime('%H:%M')} до {b.strftime('%H:%M')}, очередь {grp}\n"
            f"Свет вернётся через {dur((b - a).total_seconds() / 60)}\n"
            "Сохрани работу, заряди телефон и павербанк 🔋")


ASIDE = "Аварийные отключения бывают и вне графика — держи павербанк заряженным 🔋"


# ---------- подписки ----------
def _db():
    c = nunu._db()
    c.execute("CREATE TABLE IF NOT EXISTS svet (tg_id INTEGER PRIMARY KEY, reg TEXT NOT NULL, grp TEXT NOT NULL, "
              "leads TEXT NOT NULL DEFAULT '30,10', addr TEXT NOT NULL DEFAULT '', lang TEXT NOT NULL DEFAULT 'ru')")
    c.execute("CREATE TABLE IF NOT EXISTS svet_more (tg_id INTEGER NOT NULL, n INTEGER NOT NULL, name TEXT NOT NULL, "
              "reg TEXT NOT NULL, grp TEXT NOT NULL, addr TEXT NOT NULL DEFAULT '', PRIMARY KEY(tg_id, n))")
    if "up" not in {r[1] for r in c.execute("PRAGMA table_info(svet)")}:  # 09.12: «через 10 мин включат свет», по желанию
        c.execute("ALTER TABLE svet ADD COLUMN up INTEGER NOT NULL DEFAULT 0")
    return c


def places(c, s: dict) -> list[dict]:
    """Главный адрес (n=0) и дополнительные: родители, работа…"""
    return [{**s, "n": 0, "name": NAMES[0]}] + [dict(r) for r in c.execute(
        "SELECT * FROM svet_more WHERE tg_id=? ORDER BY n", (s["tg_id"],))]


def sfx(n: int) -> str:
    """Хвост отметок в reminders для дополнительного адреса."""
    return f":{n}" if n else ""


def save_more(uid: int, name: str, reg: str, grp: str, addr: str) -> int:
    with closing(_db()) as c, c:
        n = c.execute("SELECT COALESCE(MAX(n), 0) + 1 FROM svet_more WHERE tg_id=?", (uid,)).fetchone()[0]
        c.execute("INSERT INTO svet_more VALUES(?,?,?,?,?,?)", (uid, n, name, reg, grp, addr))
    return n


def drop_more(uid: int, n: int) -> None:
    with closing(_db()) as c, c:
        c.execute("DELETE FROM svet_more WHERE tg_id=? AND n=?", (uid, n))
        c.execute("DELETE FROM reminders WHERE tg_id=? AND kind LIKE 'sv%' AND kind LIKE ?", (uid, f"%:{n}"))


def sub_of(uid: int):
    with closing(_db()) as c:
        r = c.execute("SELECT * FROM svet WHERE tg_id=?", (uid,)).fetchone()
    return dict(r) if r else None


def save(uid: int, reg: str, grp: str, addr: str, lang: str) -> None:
    with closing(_db()) as c, c:
        c.execute("INSERT INTO svet(tg_id, reg, grp, addr, lang) VALUES(?,?,?,?,?) ON CONFLICT(tg_id) DO UPDATE SET "
                  "reg=excluded.reg, grp=excluded.grp, addr=excluded.addr, lang=excluded.lang", (uid, reg, grp, addr, lang))
        c.execute("DELETE FROM reminders WHERE tg_id=? AND (kind IN ('svw', 'svu') OR kind GLOB 'svd:????-??-??')", (uid,))


def mark(c, uid: int, kind: str, val: str) -> None:
    c.execute("INSERT INTO reminders VALUES(?,?,?) ON CONFLICT(tg_id, kind) DO UPDATE SET at=excluded.at", (uid, kind, val))


def seen(c, uid: int, kind: str):
    r = c.execute("SELECT at FROM reminders WHERE tg_id=? AND kind=?", (uid, kind)).fetchone()
    return r["at"] if r else None


def up_text(mins: int, grp: str, iv: list, b: datetime) -> str:
    nxt = next((x for x, _ in iv if x >= b), None)
    t = f"💡 Через {mins} мин включат свет, очередь {grp}"
    if nxt and nxt - b < timedelta(hours=24):
        t += f"\nСледующее отключение {'завтра ' if nxt.date() != b.date() else ''}в {nxt.strftime('%H:%M')}"
    return t


def due(now: datetime, sched=schedule) -> list[tuple[int, str, str]]:
    """Что разослать сейчас: (tg_id, текст, язык). Предупреждение — когда до отключения меньше выбранных минут
    (один раз на отключение и порог); «через 10 мин включат» — по желанию; график на завтра — когда появился;
    на сегодня/завтра — когда изменился. Всё — для каждого адреса человека."""
    out = []
    with closing(_db()) as c, c:
        subs = [dict(r) for r in c.execute("SELECT * FROM svet")]
        for s in subs:
            uid = s["tg_id"]
            for p in places(c, s):
                grp, x = p["grp"], sfx(p["n"])
                tail = f"\n{p['name']}" if p["n"] else ""
                sch, dd = sched(p["reg"])
                if grp not in sch:
                    continue
                iv, days = sch[grp], dd.get(grp, set())
                nxt = next(((a, b) for a, b in iv if a > now), None)
                if nxt:
                    mins = (nxt[0] - now).total_seconds() / 60
                    lead = min((int(v) for v in s["leads"].split(",") if mins <= int(v) + 0.5), default=None)
                    last = (seen(c, uid, "svw" + x) or "|").split("|")
                    if lead is not None and (last[0] != nxt[0].isoformat() or int(last[1] or 999) > lead):
                        mark(c, uid, "svw" + x, f"{nxt[0].isoformat()}|{lead}")
                        out.append((uid, warn_text(max(1, round(mins)), grp, *nxt) + tail, s["lang"]))
                cur = next(((a, b) for a, b in iv if a <= now < b), None)
                if s.get("up") and cur and (cur[1] - now).total_seconds() <= 630 and seen(c, uid, "svu" + x) != cur[1].isoformat():
                    mark(c, uid, "svu" + x, cur[1].isoformat())
                    out.append((uid, up_text(max(1, round((cur[1] - now).total_seconds() / 60)), grp, iv, cur[1]) + tail, s["lang"]))
                today, tomorrow = now.date(), now.date() + timedelta(days=1)
                for day, word in ((today, "Сегодня"), (tomorrow, "Завтра")):
                    if day not in days:
                        continue
                    sig, kind = spans(iv, day) or "-", f"svd:{day.isoformat()}{x}"
                    prev = seen(c, uid, kind)
                    if prev == sig:
                        continue
                    mark(c, uid, kind, sig)
                    if prev is None and day == today:
                        continue  # про сегодня рассказали при подписке или вчера вечером
                    out.append((uid, (changed_text(grp, iv, day, word, prev) if prev is not None
                                      else f"🗓 График на завтра, очередь {grp}\n{day_block(iv, day, word, True)}") + tail, s["lang"]))
            c.execute("DELETE FROM reminders WHERE tg_id=? AND kind LIKE 'svd:%' AND kind<?", (uid, f"svd:{today.isoformat()}"))
    return out


MOVE = ("💡 Предупреждения об отключениях света теперь приходят из отдельного бота.\n"
        "Нажми кнопку, потом «Старт» — твои адреса и очереди уже там, настраивать заново ничего не нужно.")
MOVE_TAIL = "Это предупреждение пришло отсюда, потому что ты ещё не открыл бот света. Нажми кнопку и «Старт» 👇"


def move_rows(start: str = "svet") -> list:
    return [[("💡 Перейти в бот света", f"https://t.me/{config.SVET_BOT_USERNAME}?start={start}")]]


def to_move() -> list[tuple[int, str]]:
    """Подписчики, которым @JOYDAO_bot ещё не сказал о переезде (один раз каждому)."""
    with closing(_db()) as c, c:
        rows = [(r["tg_id"], r["lang"]) for r in c.execute(
            "SELECT tg_id, lang FROM svet WHERE tg_id NOT IN (SELECT tg_id FROM reminders WHERE kind='svmv')")]
        for uid, _ in rows:
            mark(c, uid, "svmv", "1")
    return rows


async def loop(bot, old=None) -> None:
    """Раз в минуту: кому пора написать. Ночью (23–7) — без звука, кроме предупреждений.
    old — @JOYDAO_bot, когда свет в отдельном боте: говорит о переезде и пишет тем, кто ещё не нажал там «Старт»
    (бот Telegram первым написать не может)."""
    while True:
        await asyncio.sleep(60 - time.time() % 60 + 1)
        try:
            now = datetime.now(KYIV)
            night = now.hour >= 23 or now.hour < 7
            if old and not night:  # ночью о переезде не будим
                for uid, lang in await asyncio.to_thread(to_move):
                    try:
                        await old.send_message(uid, i18n_web.tr(MOVE, lang), reply_markup=_kb(move_rows(), lang))
                    except Exception as e:
                        log.info("Не сказал о переезде %s: %s", uid, e)
                    await asyncio.sleep(0.05)
            for uid, text, lang in await asyncio.to_thread(due, now):
                quiet = not text.startswith("⚡") and night
                try:
                    await bot.send_message(uid, i18n_web.tr(text, lang), disable_notification=quiet,
                                           reply_markup=_kb([[("⚙ Настроить", "sv:menu")]], lang))
                except TelegramForbiddenError as e:
                    if not old or "initiate" not in str(e):  # заблокировал бот света — молчим
                        log.info("Не отправил свет %s: %s", uid, e)
                        continue
                    try:
                        await old.send_message(uid, i18n_web.tr(text, lang) + "\n\n" + i18n_web.tr(MOVE_TAIL, lang),
                                               disable_notification=quiet, reply_markup=_kb(move_rows(), lang))
                    except Exception as e2:
                        log.info("Не отправил свет %s: %s", uid, e2)
                except Exception as e:
                    log.info("Не отправил свет %s: %s", uid, e)
                await asyncio.sleep(0.05)
        except Exception as e:
            log.warning("Свет: %s", e)


# ---------- разговор в боте ----------
def _lang(uid: int, code: str | None) -> str:
    """Язык: выбранный в игре, иначе язык Telegram."""
    with closing(nunu._db()) as c:
        g = (nunu._owner_state(c, uid).get("nunu-prefs") or {}).get("lang")
    if g in ("ru", "uk", "en"):
        return g
    c = (code or "ru").lower()
    return "uk" if c.startswith("uk") else "en" if c.startswith("en") else "ru"


def _kb(rows, lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[B(text=i18n_web.tr(t, lang), **({"url": d} if d.startswith("http") else {"callback_data": d}))
                                                  for t, d in row] for row in rows])


class To:
    """Вместо Message, когда пишем человеку не в ответ (кнопка на сайте внутри Telegram)."""
    def __init__(self, bot, uid: int):
        self.bot, self.uid = bot, uid

    async def answer(self, text: str, reply_markup=None):
        await self.bot.send_message(self.uid, text, reply_markup=reply_markup)


async def api(start: str = "", x_init_data: str | None = Header(default=None)):
    """POST /nunu/api/svet. Ссылка t.me/<бот>?start=svet из мини-приложения того же бота на Android не срабатывает,
    поэтому внутри Telegram страница просит бота прислать настройку в чат сам."""
    from . import nunu_subs
    u = nunu._user(x_init_data)
    bot = nunu_subs._bot()
    try:
        await from_link(To(bot, u.id), u.id, _lang(u.id, getattr(u, "language_code", None)), start)
    finally:
        await bot.session.close()
    return {"ok": True}


async def _say(m: Message, text: str, lang: str, rows=None, reply_markup=None):
    await m.answer(i18n_web.tr(text, lang), reply_markup=_kb(rows, lang) if rows else reply_markup)


INTRO = "💡 Предупрежу об отключении света заранее — успеешь сохранить работу и выключить компьютер.\nГде ты живёшь?"
FROM_US = "🌉 Бота сделало сообщество JoyDAO: строим мосты доверия между людьми. Заглядывай, если интересно."
US = ("🌉 Сообщество JoyDAO", f"https://t.me/{config.BOT_USERNAME}?start=src_svet")
ABOUT_REG = "Сейчас графики есть для Киева и областей: Киевской, Днепропетровской, Одесской, Закарпатской, Волынской, Львовской, Николаевской, Черкасской, Запорожской, Черновицкой. Другие области добавим."


async def ask_place(m: Message, uid: int, lang: str) -> None:
    PEND.pop(uid, None)
    rows = [[(REG[k][0], f"sv:r:{k}")] for k in REG] + [[("📍 По геолокации", "sv:geo")]]
    if plot_ll(uid):
        rows.append([("🏡 По месту моего участка", "sv:plot")])
    i = ADDING.get(uid)
    await _say(m, f"{NAMES[i]}: где это?\n\n{ABOUT_REG}" if i else f"{INTRO}\n\n{ABOUT_REG}" + (f"\n\n{FROM_US}" if solo() else ""), lang, rows)


async def status(m: Message, uid: int, lang: str) -> None:
    s = sub_of(uid)
    if not s:
        return await ask_place(m, uid, lang)
    now = datetime.now(KYIV)
    sch, dd = await asyncio.to_thread(schedule, s["reg"])
    days = dd.get(s["grp"], set())
    iv, tm = sch.get(s["grp"], []), now.date() + timedelta(days=1)
    where = f"📍 {REG[s['reg']][0]}" + (f"\n🏠 {s['addr']}" if s["addr"] else "")
    got = CACHE.get(s["reg"], (time.time(),))[0]
    t = (f"💡 Предупреждаю об отключениях, очередь {s['grp']}\n{where}\nЗа {leads_text(s['leads'])} мин до отключения\n\n"
         + (now_text(iv, now) + "\n\n" if now.date() in days else "")
         + day_block(iv, now.date(), "Сегодня", now.date() in days, why(s["reg"], s["grp"], now.date())) + "\n\n"
         + (day_block(iv, tm, "Завтра", True) if tm in days else "Завтра: пришлю график, как только его опубликуют")
         + f"\n\nПроверено в {datetime.fromtimestamp(got, KYIV).strftime('%H:%M')}\n{ASIDE}")
    with closing(_db()) as c:
        more = places(c, s)[1:]
    if more:
        t += "\n\nДругие адреса:"
    for p in more:
        sch2, dd2 = await asyncio.to_thread(schedule, p["reg"])
        t += f"\n{p['name']} — {p['grp']} · {short_now(sch2.get(p['grp'], []), now, now.date() in dd2.get(p['grp'], set()), why(p['reg'], p['grp'], now.date()))}"
    rows = [[("📍 Сменить адрес", "sv:chg"), ("⏱ За сколько минут", "sv:lm")],
            [("💡 Сообщать о включении" + (" ✓" if s.get("up") else ""), "sv:up")]]
    rows += [[(f"✖ {p['name']}", f"sv:del:{p['n']}")] for p in more]
    if len(more) < MAX_MORE:
        rows.append([("➕ Добавить адрес", "sv:add")])
    await _say(m, t, lang, rows + [[("🌐 Официальный график", REG[s["reg"]][3])], [("Выключить предупреждения", "sv:off")]]
               + ([[US]] if solo() else []))


async def region_chosen(m: Message, uid: int, lang: str, reg: str) -> None:
    name, ys, _, site, inn = REG[reg]
    if inn and inn[0] == "inneti" and inn[3]:
        PEND[uid] = {"st": "city", "reg": reg}
        await _say(m, f"📍 {name}\nНапиши свой город или село — найду твою очередь по адресу.", lang,
                   [[("Выбрать очередь самому", f"sv:q:{reg}")]])
    elif ys:
        PEND[uid] = {"st": "street", "reg": reg}
        await _say(m, f"📍 {name}\nНапиши улицу — найду твою очередь по адресу.\nНапример: Хрещатик", lang,
                   [[("Выбрать очередь самому", f"sv:q:{reg}")]])
    else:
        await queues(m, uid, lang, reg)


async def queues(m: Message, uid: int, lang: str, reg: str) -> None:
    PEND.pop(uid, None)
    sch, _ = await asyncio.to_thread(schedule, reg)
    gs = groups(sch, reg)
    rows = [[(g, f"sv:g:{reg}:{g}") for g in gs[i:i + 6]] for i in range(0, len(gs), 6)]
    await _say(m, f"📍 {REG[reg][0]}\nВыбери свою очередь. Её видно на сайте по адресу 👇", lang,
               [[("Узнать очередь по адресу", REG[reg][3])]] + rows)


async def subscribed(m: Message, uid: int, lang: str, reg: str, grp: str, addr: str = "") -> None:
    PEND.pop(uid, None)
    i = ADDING.pop(uid, None)
    if i and sub_of(uid):
        n = await asyncio.to_thread(save_more, uid, NAMES[i], reg, grp, addr)
    else:
        n = 0
        await asyncio.to_thread(save, uid, reg, grp, addr, lang)
    now = datetime.now(KYIV)
    sch, dd = await asyncio.to_thread(schedule, reg)
    days = dd.get(grp, set())
    with closing(_db()) as c, c:  # то, что покажем сейчас, второй раз не присылать
        for d in (now.date(), now.date() + timedelta(days=1)):
            if d in days:
                mark(c, uid, f"svd:{d.isoformat()}{sfx(n)}", spans(sch.get(grp, []), d) or "-")
    await _say(m, f"✅ Готово: очередь {grp}" + (f" · {NAMES[i]}" if n else ""), lang)
    await status(m, uid, lang)


@router.message(F.chat.type == "private", F.text.regexp(r"^/(svet|start svet)\b"))
async def cmd(msg: Message):
    await from_link(msg, msg.from_user.id, _lang(msg.from_user.id, msg.from_user.language_code), (msg.text or "").removeprefix("/start "))


async def from_link(m, uid: int, lang: str, start: str) -> None:
    """svet-<место>-<очередь с _ вместо точки> (страница очереди на сайте) — сразу подписка, если её ещё нет; иначе меню."""
    q = re.fullmatch(r"svet-([a-z-]+)-(\d{1,2}(?:_\d)?)", start or "")
    if q and q[1] in REG and not sub_of(uid):
        return await subscribed(m, uid, lang, q[1], q[2].replace("_", "."))
    await status(m, uid, lang)


@router.message(F.chat.type == "private", F.location)
async def got_location(msg: Message):
    uid, lang = msg.from_user.id, _lang(msg.from_user.id, msg.from_user.language_code)
    reg = region_by(msg.location.latitude, msg.location.longitude)
    await msg.answer("📍", reply_markup=ReplyKeyboardRemove())
    if not reg:
        return await _say(msg, ABOUT_REG, lang, [[("Выбрать место", "sv:chg")]])
    await region_chosen(msg, uid, lang, reg)


@router.message(F.chat.type == "private", F.text, F.func(lambda m: m.from_user and m.from_user.id in PEND))
async def typed(msg: Message):
    uid, lang = msg.from_user.id, _lang(msg.from_user.id, msg.from_user.language_code)
    p, q = PEND[uid], (msg.text or "").strip()[:40]
    if q.startswith("/"):
        PEND.pop(uid, None)
        return
    inn = bool(REG[p["reg"]][4])
    try:
        if p["st"] == "city":
            res = (await asyncio.to_thread(inneti, p["reg"], "pw_cities", name=q))[:10]
            if not res:
                return await _say(msg, "Такой населённый пункт пока не нашёл. Напиши часть названия", lang,
                                  [[("Выбрать очередь самому", f"sv:q:{p['reg']}")]])
            p["cities"] = {str(x["id"]): x["name"] for x in res}
            return await _say(msg, "Выбери населённый пункт:", lang,
                              [[(x["name"] + (f" ({x['otg']['name']})" if (x.get("otg") or {}).get("name") else ""), f"sv:c:{x['id']}")] for x in res])
        if p["st"] == "street":
            res = [{"id": i, "value": n} for i, n in
                   await asyncio.to_thread(streets, p["reg"], q, p.get("cid", ""), p.get("cname", ""))]
        if p["st"] == "street":
            if not res:
                return await _say(msg, "Такую улицу пока не нашёл. Если её переименовали, напиши старое название: облэнерго часто знает только его", lang,
                                  [[("Выбрать очередь самому", f"sv:q:{p['reg']}")]])
            p["names"] = {str(x["id"]): x["value"] for x in res[:10]}
            return await _say(msg, "Выбери улицу:", lang, [[(x["value"], f"sv:s:{x['id']}")] for x in res[:10]])
        if inn:
            rows = await asyncio.to_thread(inneti, p["reg"], "pw_address_queues", **{"city.id": p["cid"], "street.id": p["sid"]})
            grp = house_group(rows, q)
            if not grp:
                return await _say(msg, "Такой дом пока не нашёл. Напиши номер ещё раз, например 12 или 12А", lang,
                                  [[("Выбрать очередь самому", f"sv:q:{p['reg']}")]])
            return await subscribed(msg, uid, lang, p["reg"], grp, f"{p.get('cname', '')}, {p.get('sname', '')} {q}".strip(", "))
        res = await asyncio.to_thread(_addr, p["reg"], "houses", streetId=p["sid"], query=q)
        exact = [x for x in res if x["value"].lower() == q.lower()]
        if len(exact) == 1:
            return await found(msg, uid, lang, exact[0]["id"], exact[0]["value"])
        if not res:
            return await _say(msg, "Такой дом пока не нашёл. Напиши номер ещё раз, например 12 или 12А", lang)
        p["houses"] = {str(x["id"]): x["value"] for x in res[:24]}
        rows = [[(x["value"], f"sv:h:{x['id']}") for x in res[i:i + 4]] for i in range(0, min(len(res), 24), 4)]
        await _say(msg, "Выбери дом:", lang, rows)
    except Exception as e:
        log.info("Адрес %s: %s", p, e)
        await _say(msg, "Поиск по адресу сейчас отдыхает. Выбери очередь сам 👇", lang, [[("Выбрать очередь", f"sv:q:{p['reg']}")]])


async def found(m: Message, uid: int, lang: str, hid, house: str) -> None:
    p = PEND.get(uid) or {}
    try:
        grp = await asyncio.to_thread(find_group, p["reg"], p["sid"], int(hid))
    except Exception as e:
        log.info("Очередь %s: %s", p, e)
        return await queues(m, uid, lang, p.get("reg", "kyiv"))
    await subscribed(m, uid, lang, p["reg"], grp, f"{p.get('sname', '')} {house}".strip())


@router.callback_query(F.data.startswith("sv:"))
async def button(cb: CallbackQuery):
    await cb.answer()
    m, uid = cb.message, cb.from_user.id
    if not m:
        return
    lang = _lang(uid, cb.from_user.language_code)
    a = cb.data.split(":")
    if a[1] in ("start", "menu"):
        await status(m, uid, lang)
    elif a[1] == "chg":
        ADDING.pop(uid, None)
        await ask_place(m, uid, lang)
    elif a[1] == "add":
        await _say(m, "Чей это адрес?", lang, [[(NAMES[i], f"sv:an:{i}")] for i in range(1, len(NAMES))])
    elif a[1] == "an" and a[2].isdigit() and 0 < int(a[2]) < len(NAMES):
        ADDING[uid] = int(a[2])
        await ask_place(m, uid, lang)
    elif a[1] == "del" and a[2].isdigit():
        await asyncio.to_thread(drop_more, uid, int(a[2]))
        await status(m, uid, lang)
    elif a[1] == "up":
        with closing(_db()) as c, c:
            c.execute("UPDATE svet SET up=1-up WHERE tg_id=?", (uid,))
        await status(m, uid, lang)
    elif a[1] == "geo":
        kb = ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text=i18n_web.tr("📍 Отправить геолокацию", lang), request_location=True)]],
                                 resize_keyboard=True, one_time_keyboard=True)
        await _say(m, "Нажми кнопку внизу — по точке выберу место 👇", lang, reply_markup=kb)
    elif a[1] == "plot":
        ll = plot_ll(uid)
        reg = region_by(*ll) if ll else None
        await (region_chosen(m, uid, lang, reg) if reg else _say(m, ABOUT_REG, lang, [[("Выбрать место", "sv:chg")]]))
    elif a[1] == "r" and a[2] in REG:
        await region_chosen(m, uid, lang, a[2])
    elif a[1] == "q" and a[2] in REG:
        await queues(m, uid, lang, a[2])
    elif a[1] == "c" and uid in PEND:
        p = PEND[uid]
        p.update(st="street", cid=int(a[2]), cname=(p.get("cities") or {}).get(a[2], ""))
        await _say(m, f"{p['cname']}\nНапиши улицу.\nНапример: Корзо", lang)
    elif a[1] == "s" and uid in PEND:
        p = PEND[uid]
        p.update(st="house", sid=int(a[2]), sname=(p.get("names") or {}).get(a[2], ""))
        await _say(m, f"{p['sname']}\nНомер дома?", lang)
    elif a[1] == "h" and uid in PEND:
        await found(m, uid, lang, a[2], (PEND[uid].get("houses") or {}).get(a[2], ""))
    elif a[1] == "g" and len(a) == 4 and a[2] in REG:
        await subscribed(m, uid, lang, a[2], a[3])
    elif a[1] == "lm":
        await _say(m, "За сколько минут предупреждать?", lang, [[(f"За {leads_text(x)} мин", f"sv:l:{x}")] for x in LEADS])
    elif a[1] == "l" and a[2] in LEADS:
        with closing(_db()) as c, c:
            c.execute("UPDATE svet SET leads=? WHERE tg_id=?", (a[2], uid))
        await status(m, uid, lang)
    elif a[1] == "off":
        with closing(_db()) as c, c:
            c.execute("DELETE FROM svet WHERE tg_id=?", (uid,))
            c.execute("DELETE FROM svet_more WHERE tg_id=?", (uid,))
        await _say(m, "Предупреждения выключены. Включить снова — /svet", lang)


# ---------- 17.12: свет в отдельном боте ----------
@SOLO.message(F.chat.type == "private")
async def solo_any(msg: Message):
    """Бот света: /start и любое сообщение вне разговора об адресе — меню (или выбор места для новичка)."""
    await from_link(msg, msg.from_user.id, _lang(msg.from_user.id, msg.from_user.language_code), "")


@MOVED.message(F.chat.type == "private", F.text.regexp(r"^/(svet|start svet)\b"))
async def moved_cmd(msg: Message):
    start = (msg.text or "").removeprefix("/start ").removeprefix("/")
    await _say(msg, MOVE, _lang(msg.from_user.id, msg.from_user.language_code), move_rows(start if start.startswith("svet") else "svet"))


@MOVED.callback_query(F.data.startswith("sv:"))
async def moved_btn(cb: CallbackQuery):
    await cb.answer()
    if cb.message:
        await _say(cb.message, MOVE, _lang(cb.from_user.id, cb.from_user.language_code), move_rows())
