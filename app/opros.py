"""Опрос доверия (17.12.2026, до 23.12 — «Мост доверия»): опросы «Доверяете ли вы …?» с картой стран — /opros, /opros/<адрес>.

- Голос — только с аккаунтом Telegram: в боте (ссылка t.me/JOYDAO_bot?start=op-<адрес>[_<голос>]), внутри приложения
  или на сайте после входа виджетом Telegram. Один аккаунт — один голос на опрос, передумал — голос меняется.
- Страну человек выбирает сам, один раз на все опросы (номер телефона не нужен). Можно не указывать:
  голос идёт в общий итог, на карту — нет.
- Уровень доверия от −100 до +100 (lvl), цвет светофора: 🟢 от +30, 🟡 от −30, 🔴 ниже; ещё «доверяют, %» = («Да» + «Скорее да») / все.
- Опросы правятся в админке («Опросы»): добавить, переписать вопрос (RU/UK/EN), спрятать.
- Языки: вопрос — колонки q/q_uk/q_en; постоянный текст страниц — словари static/i18n (сервер отдаёт /uk/opros, /en/opros…,
  app/pause.site_langs кладёт язык в scope["jd_lang"]); строки, которые рисует браузер, — таблица S в JS; бот — BOT.
Карта: world-atlas 110m (Natural Earth, общественное достояние) в проекции Natural Earth → app/data/karta-mira.json;
названия стран — i18n-iso-countries → app/data/strany.json: [ru, uk, en, другие имена для поиска].
"""
from __future__ import annotations

import html
import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from urllib.parse import quote

from aiogram import F, Router
from aiogram.types import CallbackQuery, InlineKeyboardButton as B, InlineKeyboardMarkup, Message, WebAppInfo
from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import HTMLResponse, Response

from . import config, geo, i18n_web, landing, nunu, pages

DATA = Path(__file__).parent / "data"
STRANY: dict[str, list[str]] = json.loads((DATA / "strany.json").read_text(encoding="utf-8"))
KARTA = (DATA / "karta-mira.json").read_bytes()
OTVETY = ("Да", "Скорее да", "Скорее нет", "Нет")  # голос 1..4
MALO = 101  # 19.12 правило пользователя: балл и место (страна, профессия) — только когда ответов больше 100; меньше — «мало ответов», страна бледная
INDEX = 3  # ponytail: страницу опроса отдаём поисковикам с 3 ответов (раньше пустая)
SLUG = re.compile(r"^[a-z0-9-]{2,40}$")
LANGS = ("ru", "uk", "en")
# Стартовые опросы с переводами и блоком «Почему это важно» (ссылки проверены 17.12.2026). Новые из файла
# добавляются при запуске; правки вопроса в админке файл не перетирает.
POLLS = {p["slug"]: p for p in json.loads((DATA / "opros.json").read_text(encoding="utf-8"))}
SEED = [(k, *p["q"]) for k, p in POLLS.items()]
EN_OLD = {"gosudarstvo": "Do you trust the state system?", "mediki": "Do you trust medical workers?",
          "hochu": "Would you like to trust people more than you manage to now?"}
# 18.12 решение пользователя: спрашиваем о профессиях («доверяете ли полицейским, врачам…»). Опросы переименованы по адресу —
# голоса сохраняются; старый вопрос в базе меняется на новый — каждый язык отдельно, правку из админки не трогаем.
Q_OLD = {"gosudarstvo": ["Доверяете ли вы государственной системе?", "Чи довіряєте ви державній системі?", "Do you trust the government?"],
         "policiya": ["Доверяете ли вы полиции?", "Чи довіряєте ви поліції?", "Do you trust the police?"],
         "sud": ["Доверяете ли вы судам?", "Чи довіряєте ви судам?", "Do you trust the courts?"],
         "parlament": ["Доверяете ли вы парламенту?", "Чи довіряєте ви парламенту?", "Do you trust parliament?"],
         "armiya": ["Доверяете ли вы армии?", "Чи довіряєте ви армії?", "Do you trust the army?"],
         "shkola": ["Доверяете ли вы школе и учителям?", "Чи довіряєте ви школі та вчителям?", "Do you trust schools and teachers?"],
         "smi": ["Доверяете ли вы новостям в СМИ?", "Чи довіряєте ви новинам у ЗМІ?", "Do you trust the news media?"],
         "sotsseti": ["Доверяете ли вы информации из соцсетей?", "Чи довіряєте ви інформації із соцмереж?", "Do you trust information on social media?"],
         "biznes": ["Доверяете ли вы крупным компаниям?", "Чи довіряєте ви великим компаніям?", "Do you trust large companies?"],
         "banki": ["Доверяете ли вы банкам?", "Чи довіряєте ви банкам?", "Do you trust banks?"],
         "volontery": ["Доверяете ли вы волонтёрам и общественным организациям?", "Чи довіряєте ви волонтерам і громадським організаціям?", "Do you trust volunteers and civil society organisations?"],
         "cerkov": ["Доверяете ли вы церкви и религиозным организациям?", "Чи довіряєте ви церкві та релігійним організаціям?", "Do you trust the church and religious organisations?"]}  # ru, uk, en
# Группы профессий (поле g в opros.json), в этом порядке на странице и в боте; опросы без группы — в конце «Другие вопросы».
GROUPS = {"gos": ("Государство", "Держава", "Government"), "med": ("Медицина", "Медицина", "Medicine"),
          "obr": ("Образование и наука", "Освіта й наука", "Education and science"), "media": ("Медиа", "Медіа", "Media"),
          "biz": ("Бизнес и деньги", "Бізнес і гроші", "Business and money"), "obsh": ("Общество", "Суспільство", "Community"),
          "": ("Другие вопросы о доверии", "Інші питання про довіру", "More questions about trust")}
_seeded: set = set()  # базы, где стартовые опросы уже проверены


def _db() -> sqlite3.Connection:
    c = nunu._db()
    c.executescript("""
CREATE TABLE IF NOT EXISTS opros (id INTEGER PRIMARY KEY AUTOINCREMENT, slug TEXT UNIQUE NOT NULL, q TEXT NOT NULL,
    vkl INTEGER NOT NULL DEFAULT 1, at TEXT DEFAULT (datetime('now')));
CREATE TABLE IF NOT EXISTS opros_golos (opros INTEGER NOT NULL, uid INTEGER NOT NULL, v INTEGER NOT NULL,
    at TEXT DEFAULT (datetime('now')), PRIMARY KEY (opros, uid));
CREATE TABLE IF NOT EXISTS opros_strana (uid INTEGER PRIMARY KEY, cc TEXT NOT NULL);""")
    if nunu.DB not in _seeded:  # раз за жизнь процесса
        if "q_en" not in {r[1] for r in c.execute("PRAGMA table_info(opros)")}:  # 17.12: переводы вопроса
            with c:
                c.execute("ALTER TABLE opros ADD COLUMN q_uk TEXT NOT NULL DEFAULT ''")
                c.execute("ALTER TABLE opros ADD COLUMN q_en TEXT NOT NULL DEFAULT ''")
                c.executemany("UPDATE opros SET q_uk=?, q_en=? WHERE slug=? AND q=?", [(u, e, k, r) for k, r, u, e in SEED])
        with c:
            c.executemany("INSERT OR IGNORE INTO opros(slug, q, q_uk, q_en) VALUES(?, ?, ?, ?)", SEED)
            # 17.12 вычитка EN: старый перевод в базе меняем на новый (правку из админки не трогаем)
            c.executemany("UPDATE opros SET q_en=? WHERE slug=? AND q_en=?", [(POLLS[k]["q"][2], k, o) for k, o in EN_OLD.items()])
            for i, col in enumerate(("q", "q_uk", "q_en")):
                c.executemany(f"UPDATE opros SET {col}=? WHERE slug=? AND {col}=?", [(POLLS[k]["q"][i], k, o[i]) for k, o in Q_OLD.items()])
        _seeded.add(nunu.DB)
    return c


def name(cc: str, lang: str = "ru") -> str:
    return STRANY.get(cc, [cc, cc, cc])[LANGS.index(lang) if lang in LANGS else 0]


def qt(p: dict, lang: str = "ru") -> str:
    """Вопрос на языке lang; перевода нет — по-русски."""
    return (p.get(f"q_{lang}") if lang != "ru" else "") or p["q"]


def group(p: dict) -> str:
    return POLLS.get(p["slug"], {}).get("g", "")


def _order(p: dict):
    g, ks = group(p), list(POLLS)
    return list(GROUPS).index(g), ks.index(p["slug"]) if p["slug"] in ks else len(ks), p["id"]


def polls(c, all_: bool = False) -> list[dict]:
    """По группам профессий, внутри — как в opros.json; добавленные в админке — в конце."""
    return sorted((dict(r) for r in c.execute("SELECT * FROM opros" + ("" if all_ else " WHERE vkl=1"))), key=_order)


def poll(c, slug: str) -> dict:
    r = c.execute("SELECT * FROM opros WHERE slug=? AND vkl=1", (slug,)).fetchone()
    if not r:
        raise HTTPException(404, "Такого опроса нет")
    return dict(r)


def results(c, pid: int) -> dict:
    """Итог: v — голоса по ответам, cc — то же по странам ("" — страна не указана)."""
    v, cc = [0, 0, 0, 0], {}
    for r in c.execute("SELECT COALESCE(s.cc, '') cc, g.v, COUNT(*) n FROM opros_golos g LEFT JOIN opros_strana s ON s.uid=g.uid "
                       "WHERE g.opros=? GROUP BY 1, 2", (pid,)):
        v[r["v"] - 1] += r["n"]
        cc.setdefault(r["cc"], [0, 0, 0, 0])[r["v"] - 1] += r["n"]
    return {"n": sum(v), "v": v, "cc": cc}


LEAD = '<p class="lead"><b>{}</b></p>'
PERVYE = 100  # до стольких участников фразы нет, потом показываем, сколько нас (17.12 решение пользователя)


def uchastniki(c=None) -> str:
    """Строка о числе участников (людей, не голосов): «Стань одним из первых.» или «Уже ответили больше 300 человек.»"""
    if c is None:
        with closing(_db()) as c:
            return uchastniki(c)
    n = c.execute("SELECT COUNT(DISTINCT uid) FROM opros_golos").fetchone()[0]
    return f"Уже ответили больше {(n - 1) // 100 * 100} человек." if n > PERVYE else ""  # 18.12 решение пользователя: «Стань одним из первых» убрано


def pct(v: list[int]) -> int | None:
    return round(100 * (v[0] + v[1]) / sum(v)) if sum(v) else None


def lvl(v: list[int]) -> int:
    """Уровень доверия от −100 (никто) до +100 (все): «Да» +100, «Скорее да» +50, «Скорее нет» −50, «Нет» −100."""
    return round((100 * v[0] + 50 * v[1] - 50 * v[2] - 100 * v[3]) / sum(v)) if sum(v) else 0


def vote(c, pid: int, uid: int, v: int) -> None:
    if v not in (1, 2, 3, 4):
        raise HTTPException(422, "Нет такого ответа")
    with c:
        c.execute("INSERT INTO opros_golos(opros, uid, v) VALUES(?,?,?) ON CONFLICT(opros, uid) DO UPDATE SET v=excluded.v, at=datetime('now')",
                  (pid, uid, v))
    nunu.mark_src(c, uid, None)  # голос — тоже визит (visit_days), и на сайте, и в боте


def set_cc(c, uid: int, cc: str) -> None:
    """cc — код страны; "-" — человек решил не указывать (больше не спрашиваем)."""
    if cc != "-" and cc not in STRANY:
        raise HTTPException(422, "Нет такой страны")
    with c:
        c.execute("INSERT OR REPLACE INTO opros_strana(uid, cc) VALUES(?, ?)", (uid, "" if cc == "-" else cc))


def my_cc(c, uid: int) -> str | None:
    """Код страны; "" — решил не указывать; None — ещё не спрашивали."""
    r = c.execute("SELECT cc FROM opros_strana WHERE uid=?", (uid,)).fetchone()
    return r["cc"] if r else None


def find(text: str) -> list[str]:
    """Страна по названию, как человек написал: «германия», «USA», «Англия»."""
    n = lambda s: re.sub(r"[^\w]+", " ", s.lower().replace("ё", "е")).strip()  # noqa: E731
    q = n(text)
    if len(q) < 2:
        return []
    exact = [cc for cc, ns in STRANY.items() if any(n(x) == q for x in ns)]
    return exact or [cc for cc, ns in STRANY.items() if len(q) >= 3 and any(n(x).startswith(q) for x in ns)][:8]


# ---------- сайт ----------
router = APIRouter()


def _me(init_data: str | None):
    try:
        return nunu._user(init_data) if init_data else None
    except HTTPException:
        return None


def _out(c, p: dict, uid: int | None = None, lang: str = "ru") -> dict:
    d = {"slug": p["slug"], "q": qt(p, lang), **results(c, p["id"])}
    if uid:
        r = c.execute("SELECT v FROM opros_golos WHERE opros=? AND uid=?", (p["id"], uid)).fetchone()
        d["me"] = {"v": r["v"] if r else 0, "cc": my_cc(c, uid)}
    return d


@router.get("/opros/karta.json")
def karta():
    return Response(KARTA, media_type="application/json", headers={"Cache-Control": "public, max-age=604800"})


@router.get("/opros/api/_mine")  # до /opros/api/{slug}; «_» в адресе опроса не бывает (SLUG)
def api_mine(x_init_data: str | None = Header(default=None)):
    """Мои ответы {адрес: голос} — браузер опускает отвеченные карточки вниз (18.12 просьба пользователя)."""
    u = _me(x_init_data)
    if not u:
        return {}
    with closing(_db()) as c:
        return {r["slug"]: r["v"] for r in c.execute("SELECT o.slug, g.v FROM opros_golos g JOIN opros o ON o.id=g.opros WHERE g.uid=?", (u.id,))}


@router.get("/opros/api/{slug}")
def api_get(slug: str, x_init_data: str | None = Header(default=None)):
    u = _me(x_init_data)
    with closing(_db()) as c:
        return _out(c, poll(c, slug), u and u.id)


@router.post("/opros/api/{slug}/golos")
async def api_vote(slug: str, req: Request, x_init_data: str | None = Header(default=None)):
    u = nunu._user(x_init_data)
    b = await req.json()
    with closing(_db()) as c:
        p = poll(c, slug)
        vote(c, p["id"], u.id, int(b.get("v", 0)))
        if b.get("cc"):
            set_cc(c, u.id, str(b["cc"]))
        return _out(c, p, u.id)


ICONS = "✅🙂🤔❌"
ZONES = ((30, "🟢", "высокое"), (-30, "🟡", "среднее"), (-101, "🔴", "низкое"))  # уровень от … — светофор


def sg(l: int) -> str:
    return f"{l:+d}".replace("-", "−") if l else "0"


def zone(l: int) -> tuple[str, str]:
    return next((z[1], z[2]) for z in ZONES if l >= z[0])


def _head(title: str, desc: str, path: str, ld: list | None = None, noindex: bool = False) -> str:
    E, url = html.escape, landing.SITE + path
    j = json.dumps(ld, ensure_ascii=False).replace("</", "<\\/")
    ldj = f'<script type="application/ld+json">{j}</script>' if ld else ""
    return (f'<!doctype html><html lang="ru"><head><meta charset="utf-8">{landing.I18N}<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{E(title)}</title><meta name="description" content="{E(desc)}"><link rel="canonical" href="{url}">'
            + ('<meta name="robots" content="noindex,follow">' if noindex else "") +
            f'<meta property="og:type" content="website"><meta property="og:site_name" content="JoyDAO"><meta property="og:locale" content="ru_RU">'
            f'<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc)}"><meta property="og:url" content="{url}">'
            f'<meta property="og:image" content="{landing.absu("/img/opros-og.jpg")}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">'
            f'<meta name="twitter:card" content="summary_large_image">{ldj}'
            f'{landing.ICON}<style>{landing.CSS}{landing.HEADER_CSS}{CSS}</style></head><body>{landing.header("/opros")}')


def _foot(d: dict) -> str:
    data = json.dumps(d, ensure_ascii=False).replace("</", "<\\/")
    return (f'<script id="od" type="application/json">{data}</script><script>{JS}</script>'
            f'<footer><div class="w"><span>JoyDAO · Опрос доверия</span><a class="sp" href="/opros">Все опросы →</a></div></footer>{landing.tg_js()}</body></html>')


def _geo(req: Request) -> str:
    """Страна посетителя по IP — только подсказка: карта открывается на ней, при голосе её можно сменить."""
    g = geo.of(req)
    return g if g in STRANY else ""


def _lang(req: Request) -> str:
    """Язык страницы: /uk/opros…, /en/opros… — app/pause.site_langs."""
    return req.scope.get("jd_lang", "ru")


LEGEND = ('<div class="leg"><span><i class="z g"></i>Высокое доверие: от +30</span><span><i class="z y"></i>Среднее: от −30 до +30</span>'
          '<span><i class="z r"></i>Низкое: ниже −30</span><span><i class="z n"></i>Голосов пока нет</span></div>')
WHY = ('<p class="lead">Полицейские, врачи, учителя, судьи, журналисты — какую профессию люди уважают, а какая становится позором? '
       'Мы хотим увидеть это в Украине, Финляндии, Америке и любой другой стране. '
       'Ответь на вопросы, посмотри рейтинг и карту и спроси друзей: «А ты доверяешь?»</p>')
# Рейтинг профессий на /opros (18.12 просьба пользователя: «какая профессия становится позором, а какая вызывает уважение»).
# Пишется сразу на языке страницы; зоны — те же, что у светофора (ZONES).
RATE = {"ru": ("Рейтинг профессий: от уважения до позора", "Выше — те, кому доверяют больше. Место и балл появляются, когда ответов больше 100.",
               ("уважение", "сомнение", "позор"), "ответов: {}", "Пока без ответов: {}.", "Рейтинг появится, как только люди ответят.", "мало ответов"),
        "uk": ("Рейтинг професій: від поваги до ганьби", "Вище — ті, кому довіряють більше. Місце й бал з'являються, коли відповідей більше 100.",
               ("повага", "сумнів", "ганьба"), "відповідей: {}", "Поки без відповідей: {}.", "Рейтинг з'явиться, щойно люди відповідять.", "мало відповідей"),
        "en": ("Professions ranked: from respect to shame", "Higher means more trusted. A place and score appear once there are more than 100 answers.",
               ("respect", "doubt", "shame"), "answers: {}", "No answers yet: {}.", "The ranking appears as soon as people answer.", "few answers")}
# Описание и хвост заголовка страницы опроса — сразу на языке страницы (словарь static/i18n не переводит склеенные фразы).
DESC = {"ru": ("Уровень доверия {}, ответов: {}.", "Ответь через Telegram и посмотри на карте мира, где доверяют больше.", " — карта доверия по странам"),
        "uk": ("Рівень довіри {}, відповідей: {}.", "Відповідай у Telegram і подивись на карті світу, де довіряють більше.", " — карта довіри за країнами"),
        "en": ("Trust level {}, answers: {}.", "Answer in Telegram and see on the world map where trust is higher.", " — trust map by country")}
ZC = {"🟢": "#2E9E5B", "🟡": "#D9A21B", "🔴": "#D64545"}


def rating(c, ps: list[dict], lang: str) -> str:
    """Профессии (опросы с группой) по уровню доверия: сверху уважение, снизу позор."""
    t, li = RATE[lang], LANGS.index(lang)
    rs = [(results(c, p["id"]), p) for p in ps if group(p)]
    on = sorted(((lvl(r["v"]), r["n"], p) for r, p in rs if r["n"] >= MALO), key=lambda x: (-x[0], -x[1]))
    few = sorted(((r["n"], p) for r, p in rs if 0 < r["n"] < MALO), key=lambda x: -x[0])  # балл по 1–2 ответам не показываем
    # 19.12 вариант А (выбор пользователя): строка компактная — название, под ним полоска уровня (или число ответов, пока их мало)
    li_ = lambda rn, n, p, col, val, em, sub: (f'<li><a href="/opros/{p["slug"]}" title="{GROUPS[group(p)][li]} · {t[3].format(n)}"><span class="rn">{rn}</span>'  # noqa: E731
                                               f'<span class="rp"><b>{html.escape(POLLS[p["slug"]]["p"][li])}</b>{sub}</span>'
                                               f'<span class="rl" style="color:{col}">{val}<em>{em}</em></span></a></li>')
    bar = lambda l, col: f'<i class="bar"><i style="width:{(l + 100) // 2}%;background:{col}"></i></i>'  # noqa: E731
    rows = "".join(li_(i + 1, n, p, ZC[zone(l)[0]], sg(l), t[2][[z[1] for z in ZONES].index(zone(l)[0])], bar(l, ZC[zone(l)[0]]))
                   for i, (l, n, p) in enumerate(on)) \
        + "".join(li_("", n, p, "#9A917F", "—", t[6], f'<s>{t[3].format(n)}</s>') for n, p in few)
    zero = ", ".join(POLLS[p["slug"]]["p"][li] for r, p in rs if not r["n"])
    return (f'<section class="card rate" id="rate"><h2>{t[0]}</h2><p class="mut">{t[1] if rows else t[5]}</p>'
            + (f'<ol>{rows}</ol>' if rows else "") + (f'<p class="mut">{html.escape(t[4].format(zero))}</p>' if zero else "") + '</section>')
# 18.12 просьба пользователя: большая карта первым экраном — «там доверяют, там не доверяют». Цвет страны — её общий уровень доверия
# по всем ответам жителей во всех опросах (или по одной профессии на выбор); страна на карте → её рейтинг профессий и ответы (JS world()).
WORLD = ('<section class="card wm"><div class="wf"><label>Цвет страны: <select id="wsel"></select></label><label>Страна: <select id="wcc"></select></label></div>'
         + LEGEND + '<div class="map"><svg id="wmap" viewBox="0 0 1000 500" role="img" aria-label="Карта доверия к профессиям по странам"></svg>'
         '<div id="wtip" class="tip" hidden></div></div><div id="cp"></div></section>')
HOW = ('<details class="how"><summary>Как считаем уровень доверия</summary><p>«Да» = +100, «Скорее да» = +50, «Скорее нет» = −50, «Нет» = −100. '
       'Уровень — среднее всех ответов: от −100 (никто не доверяет) до +100 (доверяют все). '
       'Голосуют через Telegram: один аккаунт — один голос. Страну человек выбирает сам, номер телефона не нужен. '
       'Балл и место в рейтинге показываем, когда ответов больше 100: раньше делать выводы рано. Пока их меньше, страна на карте бледная.</p></details>')
# Видимый итог словами — для людей и поисковиков (карту и шкалы рисует браузер). Пишется сразу на языке страницы.
ITOG = {"ru": ("Ответов: {n}, стран: {m}. Уровень доверия {l} ({z}), «да» или «скорее да» ответили {p}%.", "Больше всего доверяют: {}.",
               "Меньше всего: {}.", ("высокий", "средний", "низкий"), "Ответов пока нет: стань одним из первых."),
        "uk": ("Відповідей: {n}, країн: {m}. Рівень довіри {l} ({z}), «так» або «радше так» відповіли {p}%.", "Найбільше довіряють: {}.",
               "Найменше: {}.", ("високий", "середній", "низький"), "Відповідей ще немає: стань одним із перших."),
        "en": ("Answers: {n}, countries: {m}. Trust level {l} ({z}); {p}% answered “yes” or “mostly yes”.", "Highest trust: {}.",
               "Lowest trust: {}.", ("high", "medium", "low"), "No answers yet: be one of the first.")}


def itog(r: dict, lang: str) -> str:
    t = ITOG[lang]
    if not r["n"]:
        return t[4]
    l = lvl(r["v"])
    cc = sorted(((lvl(v), k) for k, v in r["cc"].items() if k and sum(v) >= MALO), reverse=True)
    s = t[0].format(n=r["n"], m=len([k for k in r["cc"] if k]), l=sg(l), z=t[3][[z[1] for z in ZONES].index(zone(l)[0])], p=pct(r["v"]))
    if len(cc) > 1:
        f = lambda xs: ", ".join(f"{name(k, lang)} ({sg(v)})" for v, k in xs)  # noqa: E731
        s += " " + t[1].format(f(cc[:3])) + " " + t[2].format(f(cc[::-1][:3]))
    return s


def _card(c, p: dict, i: int, lang: str) -> tuple[str, dict]:
    r = results(c, p["id"])
    cc = {k: v for k, v in r["cc"].items() if k}
    return (f'<a class="oc" href="/opros/{p["slug"]}"><svg class="mini" viewBox="0 0 1000 500" data-i="{i}" aria-hidden="true"></svg>'
            f'<div class="ob"><b class="oq">{html.escape(qt(p, lang))}</b><div class="gauge" data-i="{i}"><p class="mut">{html.escape(itog(r, lang).split(". ")[0])}</p></div>'
            f'<span class="go">Ответить и смотреть карту →</span></div></a>'), {"v": r["v"], "n": r["n"], "cc": cc, "slug": p["slug"], "g": group(p),
                                                                    "p": POLLS[p["slug"]]["p"][LANGS.index(lang)] if group(p) else qt(p, lang)}


def sitemap() -> str:
    """Опросы для sitemap.xml: список и каждый опрос на трёх языках."""
    with closing(_db()) as c:
        ps = ["/opros"] + [f"/opros/{p['slug']}" for p in polls(c) if results(c, p["id"])["n"] >= INDEX]  # остальные пока noindex
    return "".join(f"<url><loc>{landing.SITE}{i18n_web.url(l, u)}</loc><priority>{0.8 if u == '/opros' else 0.7}</priority></url>"
                   for l in LANGS for u in ps)


WHY_H = {"ru": ("Почему это важно", "Источники")}  # заголовки переводят словари static/i18n


def _why(slug: str, lang: str) -> str:
    """«Почему это важно» со ссылками на исследования и документы; уже на языке страницы."""
    p = POLLS.get(slug)
    if not p:
        return ""
    h, src = WHY_H["ru"], "".join(f'<li><a href="{html.escape(u)}" target="_blank" rel="noopener">{html.escape(n)}</a></li>' for n, u in p["src"])
    return (f'<section class="card why"><h2>{h[0]}</h2><p>{html.escape(p["why"][LANGS.index(lang)])}</p>'
            f'<p class="mut">{h[1]}:</p><ul>{src}</ul></section>')


def _crumbs(*xs) -> dict:
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": landing.SITE + u} for i, (n, u) in enumerate(xs)]}


@router.get("/opros")
def page_list(req: Request):
    lang = _lang(req)
    with closing(_db()) as c:
        ps = polls(c)
        cards = [_card(c, p, i, lang) for i, p in enumerate(ps)]
        rate = rating(c, ps, lang)
    li, by = LANGS.index(lang), {}
    for p, (h, _) in zip(ps, cards):
        by.setdefault(group(p), []).append(h)
    grouped = "".join(f'<details class="gd"><summary class="gh">{GROUPS[g][li]} <span class="mut">{len(by[g])}</span></summary><div class="ocs">{"".join(by[g])}</div></details>'
                      for g in GROUPS if g in by)  # группы свёрнуты: просьба пользователя «категории по умолчанию скрыты»
    ld = [{"@context": "https://schema.org", "@type": "ItemList", "name": "Опрос доверия", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": qt(p, lang), "url": f"{landing.SITE}/opros/{p['slug']}"} for i, p in enumerate(ps)]}]
    return HTMLResponse(_head("Рейтинг доверия к профессиям по странам — каким профессиям доверяют люди · Опрос доверия JoyDAO",
                              "Уровень доверия к полицейским, врачам, судьям, учителям, журналистам в разных странах. Ответь на опрос через Telegram и смотри рейтинг доверия профессиям "
                              "от уважения до позора и карту доверия по странам.", "/opros", ld)
                        # 18.12 просьба пользователя: на широком экране три колонки — категории слева (свёрнуты), посередине заголовок и карта, справа рейтинг
                        + f'<main class="r op ls"><div class="mid"><section class="hero"><p class="lbl">🌉 Опрос доверия</p><h1>Доверие к профессиям по странам</h1>'
                        '<p class="lead">Нажми на свою страну: увидишь, каким профессиям там доверяют, и ответишь сам.</p></section>'
                        + WORLD + f'<section class="hero">{WHY}{LEAD.format(uchastniki()) if uchastniki() else ""}</section>{HOW}</div>{rate}'
                        f'<section class="card cats"><h2>Категории опросов</h2>{grouped}</section></main><div class="relw">{pages.rel("opros")}</div>'
                        + _foot({"list": [d for _, d in cards], "bot": config.BOT_USERNAME, "malo": MALO, "names": {k: v[0] for k, v in STRANY.items()},
                                 "geo": _geo(req)}))


@router.get("/opros/{slug}")
def page_poll(slug: str, req: Request):
    lang = _lang(req)
    with closing(_db()) as c:
        p = poll(c, slug)
        d = _out(c, p, lang=lang)
        others = [_card(c, x, i, lang) for i, x in enumerate(y for y in polls(c) if y["id"] != p["id"])]
    q, path, T = qt(p, lang), f"/opros/{slug}", DESC[lang]
    desc = f"{q} " + (T[0].format(sg(lvl(d['v'])), d['n']) + " " if d["n"] >= MALO else "") + T[1]  # мало ответов — без числа
    title = f"{q}{T[2]} · JoyDAO"
    if len(title) > 65:
        title = f"{q} · JoyDAO"
    ld = [{"@context": "https://schema.org", "@type": "WebPage", "name": q, "description": itog(d, lang), "url": landing.SITE + path,
           "isPartOf": {"@type": "WebSite", "name": "JoyDAO", "url": landing.SITE + "/"}},
          _crumbs(("JoyDAO", "/"), ("Опрос доверия", "/opros"), (q, path))]
    btns = "".join(f'<button type="button" data-v="{i + 1}" class="a{i}"><span>{ICONS[i]}</span>{o}</button>' for i, o in enumerate(OTVETY))
    return HTMLResponse(_head(title, desc, path, ld, noindex=d["n"] < INDEX)
                        + f'<main class="r op"><p class="lbl"><a href="/opros">← 🌉 Опрос доверия</a></p>'
                        f'<section class="card q"><h1>{html.escape(q)}</h1><p class="mut">Твой ответ — одна точка на карте мира. Один аккаунт Telegram — один голос, передумаешь — нажми другой.</p>'
                        f'<div class="btns">{btns}</div><div id="ask" hidden></div></section>'
                        '<section class="card sum" id="sum"></section>'
                        '<section class="card"><h2>Карта доверия</h2>' + LEGEND
                        + '<div class="map"><svg id="map" viewBox="0 0 1000 500" role="img" aria-label="Карта доверия по странам"></svg><div id="tip" hidden></div></div>'
                        f'<p class="mut">Наведи или нажми на страну. Бледная — пока ответов 100 или меньше.</p><div id="tops"></div><p class="itog">{html.escape(itog(d, lang))}</p></section>'
                        + _why(slug, lang)
                        + '<section class="card shr"><h2>А твои друзья доверяют?</h2><p>Отправь опрос — посмотрим, совпадёте ли вы.</p><div class="share" id="share"></div></section>'
                        + HOW + (f'<h2>Другие опросы</h2><div class="ocs">{"".join(h for h, _ in others)}</div>' if others else "")
                        + pages.rel("opros") + "</main>" + _foot({**d, "bot": config.BOT_USERNAME, "names": {k: v[0] for k, v in STRANY.items()},
                                             "url": landing.SITE + i18n_web.url(lang, path), "malo": MALO, "geo": _geo(req), "list": [x for _, x in others]}))


CSS = """.relw{padding:16px 16px 48px;text-align:center}.relw h2{font-size:1.4rem;margin:0 0 12px}.relw .rel{justify-content:center}body{background:#FBF3E6}.op details.gd{border:0;padding:0}.gd summary{display:flex;align-items:center;gap:8px;cursor:pointer;list-style:none;font-weight:600;font-size:15px;padding:9px 10px;margin:0;border:0;border-radius:10px}.gd summary::-webkit-details-marker{display:none}.gd summary:hover{background:#F6EFE2}.gd summary .mut{margin-left:auto;background:#F3ECDF;border-radius:20px;padding:1px 8px;font-size:12px}.op .gd summary:after{content:"›";font-size:20px;line-height:1;color:#B9AE97}.op .gd[open] summary:after{content:"⌄"}.cats>h2{font:600 13px/1.2 Golos,sans-serif;letter-spacing:.06em;text-transform:uppercase;color:#8A8170;margin:2px 10px 10px}.op .rate h2{font-size:1.25rem}.bar{display:block;height:5px;border-radius:3px;margin-top:6px;background:#F0E9DB;overflow:hidden}.bar i{display:block;height:100%;border-radius:3px}@media(min-width:1100px){main.op.ls{max-width:1440px;display:grid;grid-template-columns:230px minmax(0,1fr) 330px;gap:24px;align-items:start}.ls .mid{grid-column:2;grid-row:1}.ls .cats{grid-column:1;grid-row:1}.ls .rate{grid-column:3;grid-row:1}.ls .cats,.ls .rate{position:sticky;top:76px;max-height:calc(100vh - 96px);overflow:auto;scrollbar-width:thin;margin:8px 0;padding:16px}.ls .cats .gauge,.ls .cats .mini,.ls .cats .go{display:none}.ls .cats .ocs{grid-template-columns:1fr;gap:0;margin:2px 0 8px}.ls .cats .oc{box-shadow:none;border-radius:8px;background:none}.ls .cats .oc:hover{background:#F6EFE2;transform:none}.ls .cats .ob{padding:6px 10px}.ls .cats .oq{font-size:14px;font-weight:500}.ls .rate h2{font-size:1.05rem}main.r.op.ls h1{font-size:2.3rem;line-height:1.1}.ls .hero{padding:0}.ls .hero .lead{font-size:1rem;margin:.3em 0 0}.ls .wm{margin-top:14px}.ls .leg{font-size:13px;gap:6px 14px}}main.op{max-width:1040px;margin:0 auto;padding:28px clamp(16px,4vw,48px) 80px}.op .lbl{margin:0 0 6px;color:var(--acc);font-weight:600}.op .lbl a{color:inherit;text-decoration:none}
main.r.op h1{font-size:clamp(1.7rem,5vw,2.8rem);margin:.1em 0 .3em}.op h2{margin:0 0 10px}.mut{color:var(--muted,#5E655C);font-size:14px}
.hero{padding:8px 0 4px}.op .lead{font-size:1.15rem;line-height:1.55;max-width:720px}
.leg{display:flex;flex-wrap:wrap;gap:6px 18px;font-size:14px;margin:12px 0}.leg span{display:flex;align-items:center;gap:7px}
.z{display:inline-block;width:14px;height:14px;border-radius:50%}.z.g{background:#2E9E5B}.z.y{background:#F2B632}.z.r{background:#D64545}.z.n{background:#E3DCCD}
.ocs{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:16px;margin:16px 0 32px}
.oc{display:flex;flex-direction:column;border-radius:20px;background:#fff;box-shadow:0 1px 0 #E8DEC8,0 8px 24px rgba(80,60,20,.07);text-decoration:none;color:inherit;overflow:hidden;transition:transform .15s,box-shadow .15s}
.oc:hover{transform:translateY(-3px);box-shadow:0 1px 0 #E8DEC8,0 14px 32px rgba(80,60,20,.13)}
.mini{display:block;width:100%;height:auto;background:#EAF2F1;padding:10px}.mini path,#map path{fill:#E3DCCD;stroke:#fff;stroke-width:.6}
.ob{display:flex;flex-direction:column;gap:10px;padding:16px 18px 18px;flex:1}.oq{font-size:1.15rem;line-height:1.3}.go{margin-top:auto;color:var(--acc);font-weight:600}
.gauge .t{display:flex;align-items:baseline;gap:10px;flex-wrap:wrap}.gauge .l{font:500 1.9rem/1 Unbounded,sans-serif}.gauge .s{font-size:14px;color:var(--muted,#5E655C)}
.gb{position:relative;height:10px;border-radius:6px;margin:10px 0 4px;background:linear-gradient(90deg,#D64545 0,#D64545 35%,#F2B632 35%,#F2B632 65%,#2E9E5B 65%)}
.gb b{position:absolute;top:50%;width:20px;height:20px;border-radius:50%;background:#fff;border:4px solid #1F2A24;transform:translate(-50%,-50%);transition:left .6s}
.gs{display:flex;justify-content:space-between;font-size:12px;color:var(--muted,#5E655C)}
.card{margin:16px 0;padding:clamp(18px,3vw,28px);border-radius:22px;background:#fff;box-shadow:0 1px 0 #E8DEC8,0 8px 24px rgba(80,60,20,.07)}
.card.q{background:linear-gradient(135deg,#FFFDF8,#F3EBDC)}
.btns{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-top:14px}
.btns button{display:flex;flex-direction:column;align-items:center;gap:4px;font:inherit;font-weight:600;font-size:16px;padding:16px 8px;border-radius:16px;border:0;cursor:pointer;background:#fff;color:var(--ink);box-shadow:inset 0 0 0 1px var(--line),0 2px 6px rgba(0,0,0,.04);transition:transform .1s}
.btns button span{font-size:26px}.btns button:hover{transform:translateY(-2px)}.btns button:active{transform:scale(.97)}
.btns .a0.on{box-shadow:inset 0 0 0 3px #2E9E5B}.btns .a1.on{box-shadow:inset 0 0 0 3px #8CC152}.btns .a2.on{box-shadow:inset 0 0 0 3px #F29E4C}.btns .a3.on{box-shadow:inset 0 0 0 3px #D64545}
@media(max-width:600px){.btns{grid-template-columns:1fr 1fr}}
#ask{margin:14px 0 0;padding:16px;border-radius:16px;background:#fff;box-shadow:inset 0 0 0 2px var(--acc)}#ask p{margin:0 0 10px}
#ask select{font:inherit;padding:10px;border-radius:10px;border:1px solid var(--line);max-width:100%}#ask .acts{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}
.pb{display:inline-block;font:inherit;font-weight:600;padding:12px 18px;border-radius:12px;border:0;cursor:pointer;text-decoration:none;background:var(--acc);color:#fff}
.pb.g,.share a,.share button{display:inline-block;font:inherit;font-weight:600;padding:11px 16px;border-radius:12px;border:0;cursor:pointer;text-decoration:none;background:#fff;color:var(--ink);box-shadow:inset 0 0 0 1px var(--line)}
.sum{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.3fr);gap:18px 32px;align-items:center}.sum .gauge .l{font-size:3.2rem}
.sbar{display:flex;height:14px;border-radius:7px;overflow:hidden;background:#EFE8DA}.sbar i{display:block}
.sum ul{display:grid;grid-template-columns:1fr 1fr;gap:6px 16px;list-style:none;padding:0;margin:10px 0 0;font-size:14px}.sum li i{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:6px}
@media(max-width:720px){.sum{grid-template-columns:1fr}}
.map{position:relative;margin:8px 0;padding:8px;border-radius:16px;background:#EAF2F1}#map{display:block;width:100%;height:auto}
#map path.v{cursor:pointer}#map path:hover{stroke:#1F2A24;stroke-width:1.4}
#tip{position:absolute;pointer-events:none;padding:8px 12px;border-radius:10px;background:#1F2A24;color:#fff;font-size:14px;white-space:nowrap;transform:translate(-50%,-125%);z-index:2}
#tops{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-top:14px}#tops h3{margin:0 0 6px;font-size:1rem}@media(max-width:600px){#tops{grid-template-columns:1fr}}
.row{display:flex;align-items:center;gap:8px;padding:6px 0;border-bottom:1px solid #F0E9DB;font-size:15px}.row b{margin-left:auto;font-variant-numeric:tabular-nums}.row s{text-decoration:none;color:var(--muted,#5E655C);font-size:13px;white-space:nowrap}
.shr{background:linear-gradient(135deg,#E3F1EA,#FFFDF8)}.share{display:flex;flex-wrap:wrap;gap:8px}
.gh{margin:28px 0 0}.home{font-size:15px}.home select{font:inherit;padding:6px 8px;border-radius:10px;border:1px solid var(--line);max-width:100%}.oc.done{opacity:.75}.oc.done .oq:before{content:"✓ ";color:#2E9E5B}.wm{padding:clamp(12px,2vw,22px)}.wf{display:flex;flex-wrap:wrap;gap:8px 20px;font-size:15px}.wf label{display:flex;flex-direction:column;gap:4px;flex:1 1 240px;min-width:0}.cmore summary{display:block;cursor:pointer;font-size:16px;font-weight:600;color:var(--acc);padding:12px 0}.op .cmore summary:after{content:" ▾";font-size:16px;color:inherit}.op .cmore[open] summary:after{content:" ▴"}.wf select{width:100%;font:inherit;padding:8px 10px;border-radius:10px;border:1px solid var(--line);max-width:100%}
.wm .map{margin:8px 0 0}#wmap{display:block;width:100%;height:auto}#wmap path{fill:#E3DCCD;stroke:#fff;stroke-width:.6;cursor:pointer}#wmap path:hover{stroke:#1F2A24;stroke-width:1.4}#wmap path.sel{stroke:#1F2A24;stroke-width:2.4}
.tip{position:absolute;pointer-events:none;padding:8px 12px;border-radius:10px;background:#1F2A24;color:#fff;font-size:14px;white-space:nowrap;transform:translate(-50%,-125%);z-index:2}
#cp{margin-top:16px}#cp h2{margin:0 0 4px}.cr{display:flex;align-items:center;gap:10px;padding:8px 0;border-bottom:1px solid #F0E9DB}.cr .rn{width:22px;text-align:right;color:var(--muted,#5E655C);font-weight:600}
.cr a{display:flex;flex-direction:column;flex:1;min-width:0;color:inherit;text-decoration:none}.cr s{text-decoration:none;font-size:13px;color:var(--muted,#5E655C)}.cr .cl{font:500 1.1rem/1 Unbounded,sans-serif;min-width:44px;text-align:right}
.qv{display:flex;gap:4px}.qv button{display:flex;flex-direction:column;align-items:center;gap:1px;font-size:18px;line-height:1.2;min-width:44px;padding:4px 5px;border-radius:10px;border:0;cursor:pointer;background:#fff;box-shadow:inset 0 0 0 1px var(--line)}.qv button.on{box-shadow:inset 0 0 0 3px var(--acc)}.qv small{font-size:10px;line-height:1.1;color:var(--muted,#5E655C);white-space:nowrap}
@media(max-width:560px){.cr{flex-wrap:wrap}.cr .qv{width:100%;justify-content:flex-end}}.rate ol{list-style:none;margin:10px 0 0;padding:0}.rate li a{display:flex;align-items:center;gap:10px;padding:8px 0;border-bottom:1px solid #F0E9DB;text-decoration:none;color:inherit}
.rate .rn{width:28px;text-align:right;font-weight:600;color:var(--muted,#5E655C);font-variant-numeric:tabular-nums}.rate .rp{display:flex;flex-direction:column;flex:1;min-width:0}
.rate .rp b{font-size:15px}.rate .rp s{text-decoration:none;font-size:12px;color:var(--muted,#5E655C)}.rate .rl{font:600 15px/1 Golos,sans-serif;min-width:44px;text-align:right;font-variant-numeric:tabular-nums}
.rate .rl em{display:block;margin-top:3px;font-size:11px;font-weight:400;font-style:normal;color:#9A917F}
.how{margin:16px 0;padding:14px 18px;border-radius:16px;background:rgba(255,255,255,.6);box-shadow:inset 0 0 0 1px var(--line)}.how summary{cursor:pointer;font-weight:600;color:var(--acc)}.itog{margin:14px 0 0;line-height:1.55}.why p{line-height:1.6;max-width:760px}.why ul{margin:0;padding-left:20px}.why li{margin:4px 0}"""

# Страницы считаются в браузере из одних данных: и при загрузке, и при живом обновлении раз в 20 с.
JS = r"""(function(){
var D=JSON.parse(document.getElementById("od").textContent),$=function(s){return document.querySelector(s)},K=null,
LG=(window.I18N&&I18N.lang)||document.documentElement.lang||"ru",COL=["#2E9E5B","#8CC152","#F29E4C","#D64545"];
/* строки, которые рисует браузер; постоянный текст страницы переводят словари static/i18n */
var S={ru:{ans:["Да","Скорее да","Скорее нет","Нет"],z:["высокое доверие","среднее доверие","низкое доверие"],n:["ответ","ответа","ответов"],tr:"доверяют {p}%",none:"ответов пока нет — стань одним из первых",lvl:"Уровень доверия · стран: {m}",wait:"Как только люди ответят, здесь появится итог, а страны на карте окрасятся.",
 hi:"🟢 Где доверяют больше",lo:"🔴 Где доверяют меньше",tip:"уровень {l}, доверяют {p}%",tip0:"ответов пока нет",cc:"<b>Голос учтён ✓</b> Из какой ты страны? Тогда твой ответ появится на карте. Спросим один раз, номер телефона не нужен.",pick:"— выбери страну —",ok:"Готово",no:"Не указывать",thx:"Спасибо! Твоя страна на карте 🌍 Теперь спроси друзей 👇",
 done:"Голос учтён ✓",done2:"Голос учтён ✓ Спроси друзей 👇",tg:"Отвечают через Telegram: так один человек — один голос. Бот запомнит твой ответ «{a}» и спросит страну.",tgb:"Ответить в Telegram",login:"Уже входил на сайт через Telegram? Нажми «Войти» вверху и отвечай прямо здесь.",err:"Не получилось.",err2:"Ответь в Telegram",cp:"🔗 Скопировать ссылку",cpd:"Готово ✓",sh:"Ответь и посмотри карту доверия:",allp:"общий уровень доверия (все ответы)",tap:"Нажми на страну на карте или выбери её в списке.",cpl:"Каким профессиям здесь доверяют. Ответь сам: ✅ да · 🙂 скорее да · 🤔 скорее нет · ❌ нет.",none2:"ответов пока нет",few:"мало ответов для балла: нужно больше 100",tgn:"Отвечают через Telegram: кнопка откроет бота, он запомнит ответ. Уже входил на сайт? Нажми «Войти» вверху и отвечай прямо здесь.",yours:"Твои ответы учитываются в стране: {c}.",pickc:"— выбери страну —",world:"весь мир",home:"Твои ответы запишутся в страну:",more:"Ещё {n}: ответов пока нет — ответь первым"},
uk:{ans:["Так","Радше так","Радше ні","Ні"],z:["високий рівень довіри","середній рівень довіри","низький рівень довіри"],n:["відповідь","відповіді","відповідей"],tr:"довіряють {p}%",none:"відповідей ще немає — стань одним із перших",lvl:"Рівень довіри · країн: {m}",wait:"Щойно люди відповідять, тут з'явиться підсумок, а країни на карті розфарбуються.",
 hi:"🟢 Де довіряють більше",lo:"🔴 Де довіряють менше",tip:"рівень {l}, довіряють {p}%",tip0:"відповідей ще немає",cc:"<b>Голос враховано ✓</b> З якої ти країни? Тоді твоя відповідь з'явиться на карті. Запитаємо один раз, номер телефону не потрібен.",pick:"— обери країну —",ok:"Готово",no:"Не вказувати",thx:"Дякуємо! Твоя країна на карті 🌍 Тепер запитай друзів 👇",
 done:"Голос враховано ✓",done2:"Голос враховано ✓ Запитай друзів 👇",tg:"Відповідають через Telegram: так одна людина — один голос. Бот запам'ятає твою відповідь «{a}» і запитає країну.",tgb:"Відповісти в Telegram",login:"Уже входив на сайт через Telegram? Натисни «Увійти» вгорі й відповідай просто тут.",err:"Не вийшло.",err2:"Відповідай у Telegram",cp:"🔗 Скопіювати посилання",cpd:"Готово ✓",sh:"Відповідай і подивись карту довіри:",allp:"загальний рівень довіри (усі відповіді)",tap:"Натисни на країну на карті або обери її у списку.",cpl:"Яким професіям тут довіряють. Відповідай сам: ✅ так · 🙂 радше так · 🤔 радше ні · ❌ ні.",none2:"відповідей ще немає",few:"мало відповідей для бала: потрібно більше 100",tgn:"Відповідають через Telegram: кнопка відкриє бота, він запам'ятає відповідь. Уже входив на сайт? Натисни «Увійти» вгорі й відповідай просто тут.",yours:"Твої відповіді враховуються в країні: {c}.",pickc:"— обери країну —",world:"увесь світ",home:"Твої відповіді запишуться в країну:",more:"Ще {n}: відповідей ще немає — відповідай першим"},
en:{ans:["Yes","Mostly yes","Mostly no","No"],z:["high trust","medium trust","low trust"],n:["answer","answers","answers"],tr:"{p}% trust",none:"no answers yet — be one of the first",lvl:"Trust level · countries: {m}",wait:"Once people answer, the result appears here and the countries on the map get their colours.",
 hi:"🟢 Highest trust",lo:"🔴 Lowest trust",tip:"level {l}, {p}% trust",tip0:"no answers yet",cc:"<b>Vote counted ✓</b> Which country are you from? Then your answer appears on the map. We ask once, no phone number needed.",pick:"— choose your country —",ok:"Done",no:"Skip",thx:"Thank you! Your country is on the map 🌍 Now ask your friends 👇",
 done:"Vote counted ✓",done2:"Vote counted ✓ Ask your friends 👇",tg:"Answers go through Telegram: one person, one vote. The bot remembers your answer “{a}” and asks your country.",tgb:"Answer in Telegram",login:"Signed in on the site with Telegram before? Tap “Sign in” at the top and answer right here.",err:"Something went wrong.",err2:"Answer in Telegram",cp:"🔗 Copy link",cpd:"Done ✓",sh:"Answer and see the trust map:",allp:"overall trust level (all answers)",tap:"Tap a country on the map or choose it from the list.",cpl:"Which professions people trust here. Answer yourself: ✅ yes · 🙂 mostly yes · 🤔 mostly no · ❌ no.",none2:"no answers yet",few:"too few answers for a score: needs more than 100",tgn:"Answers go through Telegram: the button opens the bot, which remembers your answer. Signed in on the site before? Tap “Sign in” at the top and answer right here.",yours:"Your answers count for: {c}.",pickc:"— choose a country —",world:"the whole world",home:"Your answers will count for:",more:"{n} more with no answers yet — be the first"}};S=S[LG]||S.ru;
function t(k,o){var s=S[k];for(var x in o||{})s=s.replace("{"+x+"}",o[x]);return s}
function N(v){return v[0]+v[1]+v[2]+v[3]}
function lvl(v){var n=N(v);return n?Math.round((100*v[0]+50*v[1]-50*v[2]-100*v[3])/n):null}
function pct(v){var n=N(v);return n?Math.round(100*(v[0]+v[1])/n):null}
function sg(l){return(l>0?"+":l<0?"−":"")+Math.abs(l)}
function zn(l){return l>=30?["#2E9E5B",t("z")[0]]:l>=-30?["#D9A21B",t("z")[1]]:["#D64545",t("z")[2]]}
function mix(a,b,f){var x=parseInt(a.slice(1),16),y=parseInt(b.slice(1),16),r=function(s){return Math.round(((x>>s)&255)*(1-f)+((y>>s)&255)*f)};return"rgb("+r(16)+","+r(8)+","+r(0)+")"}
function col(l){return l<0?mix("#D64545","#F2B632",(l+100)/100):mix("#F2B632","#2E9E5B",l/100)}
function w(n){var f=t("n"),m=n%10,h=n%100;return n+" "+(LG=="en"?(n==1?f[0]:f[1]):m==1&&h!=11?f[0]:m>=2&&m<=4&&(h<10||h>=20)?f[1]:f[2])}
function esc(s){return String(s).replace(/[&<>"]/g,function(c){return"&#"+c.charCodeAt(0)+";"})}
var DN=null;try{if(LG!="ru")DN=new Intl.DisplayNames([LG],{type:"region"})}catch(e){}
function nm(k){try{if(DN)return DN.of(k)}catch(e){}return D.names&&D.names[k]||k}
function gauge(v){var n=N(v),l=lvl(v),sc='<div class="gs"><span>−100</span><span>0</span><span>+100</span></div>';if(!n)return'<div class="t"><span class="l" style="color:#9A917F">—</span><span class="s">'+t("none")+'</span></div><div class="gb"></div>'+sc;
 var z=zn(l);return'<div class="t"><span class="l" style="color:'+z[0]+'">'+sg(l)+'</span><span class="s"><b style="color:'+z[0]+'">'+z[1]+'</b><br>'+t("tr",{p:pct(v)})+' · '+w(n)+'</span></div><div class="gb"><b style="left:'+(l+100)/2+'%"></b></div>'+sc}
function fill(svg,cc){svg.querySelectorAll("path").forEach(function(e){var c=cc[e.id.split("-")[1]],n=c?N(c):0;e.classList.toggle("v",!!n);e.style.fill=n?col(lvl(c)):"";e.style.fillOpacity=n&&n<(D.malo||3)?.4:""})}
function draw(svg,pre){var s="";for(var c in K)s+='<path id="'+pre+"-"+c+'" d="'+K[c]+'"/>';svg.innerHTML=s}
/* мини-карты рисуем, когда карточка показалась на экране: карточек много */
var io=window.IntersectionObserver&&new IntersectionObserver(function(es){es.forEach(function(e){if(e.isIntersecting){io.unobserve(e.target);mini(e.target)}})},{rootMargin:"300px"});
function mini(m){var i=+m.dataset.i,x=(D.list||[])[i];if(K&&x){draw(m,"m"+i);fill(m,x.cc)}}
/* по data-i, а не по порядку: на странице опроса итог #sum тоже .gauge — без этого карточки «Другие опросы» показывали соседний опрос */
function cards(){(D.list||[]).forEach(function(x,i){var g=document.querySelector('.gauge[data-i="'+i+'"]'),m=document.querySelector('.mini[data-i="'+i+'"]');if(g)g.innerHTML=gauge(x.v);if(m&&K)io?io.observe(m):mini(m)})}
var WP=null;
fetch("/opros/karta.json").then(function(r){return r.json()}).then(function(k){K=k;cards();if(D.slug){draw($("#map"),"c");fill($("#map"),D.cc)}else if(WP)WP()});
cards();
/* отвеченные карточки — вниз своего списка, с галочкой; неотвеченные остаются наверху */
var MINE={};function done(){document.querySelectorAll(".ocs").forEach(function(o){[].slice.call(o.children).forEach(function(c){if(MINE[c.getAttribute("href").split("/").pop()]){c.classList.add("done");o.appendChild(c)}})})}
if(auth())fetch("/opros/api/_mine",{headers:{"X-Init-Data":auth()}}).then(function(r){return r.ok?r.json():{}}).then(function(m){MINE=m;done();if(window.WPM)WPM()});
if(!D.slug){world();return}
/* /opros: большая карта — цвет по всем профессиям или по одной; страна → её рейтинг профессий и ответы прямо здесь */
function world(){var M=$("#wmap");if(!M)return;var L=D.list||[],P=L.filter(function(x){return x.g}),cur="",CC=D.geo||tzc()||guess()||"",HOME=CC,MY,ICN=["✅","🙂","🤔","❌"],ME={},
 sel=$("#wsel"),wcc=$("#wcc"),cp=$("#cp"),tp=$("#wtip"),box=M.parentNode;
 sel.innerHTML='<option value="">'+t("allp")+'</option>'+P.map(function(x){return'<option value="'+x.slug+'">'+esc(x.p)+'</option>'}).join("");
 var OPTS=Object.keys(D.names).map(function(k){return[k,nm(k)]}).sort(function(a,b){return a[1].localeCompare(b[1],LG)}).map(function(x){return'<option value="'+x[0]+'">'+esc(x[1])+'</option>'}).join("");
 cp.addEventListener("change",function(e){if(e.target.id=="home")HOME=e.target.value});
 wcc.innerHTML='<option value="">'+t("pickc")+'</option>'+Object.keys(D.names).map(function(k){return[k,nm(k)]}).sort(function(a,b){return a[1].localeCompare(b[1],LG)}).map(function(x){return'<option value="'+x[0]+'">'+esc(x[1])+'</option>'}).join("");
 function agg(){var r={};(cur?L.filter(function(x){return x.slug==cur}):L).forEach(function(x){for(var k in x.cc){var a=r[k]||(r[k]=[0,0,0,0]);for(var j=0;j<4;j++)a[j]+=x.cc[k][j]}});return r}
 function paint(){if(!K)return;if(!M.firstChild)draw(M,"w");fill(M,agg());M.querySelectorAll(".sel").forEach(function(e){e.classList.remove("sel")});var e=CC&&document.getElementById("w-"+CC);if(e)e.classList.add("sel")}
 function panel(){wcc.value=CC;if(!CC){cp.innerHTML='<p class="mut">'+t("tap")+'</p>';return}
  var rows=P.map(function(x){var c=x.cc[CC],n=c?N(c):0;return[x,n>=D.malo?lvl(c):null,n]}).sort(function(a,b){return(b[1]===null?-999:b[1])-(a[1]===null?-999:a[1])||b[2]-a[2]});  /* 100 ответов и меньше — без балла и места, ниже по числу ответов */
  var all=(function(){var a=[0,0,0,0];L.forEach(function(x){var c=x.cc[CC];if(c)for(var j=0;j<4;j++)a[j]+=c[j]});return a})(),az=N(all)>=D.malo?zn(lvl(all)):null;
  cp.innerHTML='<h2>'+esc(nm(CC))+(az?' <span style="color:'+az[0]+'">'+sg(lvl(all))+'</span>':"")+'</h2>'+(az?'<p><b style="color:'+az[0]+'">'+az[1]+'</b> · '+w(N(all))+'</p>':N(all)?'<p class="mut">'+w(N(all))+' · '+t("few")+'</p>':"")+'<p class="mut">'+t("cpl")+'</p>'+(!auth()?'<p class="mut">'+t("tgn")+'</p>':MY===null?'<p class="home">'+t("home")+' <select id="home"><option value="">'+t("pickc")+'</option>'+OPTS.replace('value="'+HOME+'"','value="'+HOME+'" selected')+'</select></p>':MY&&MY!=CC?'<p class="mut">'+t("yours",{c:esc(nm(MY))})+'</p>':"")
   +'<div class="cpl">'+rows.filter(function(r){return r[2]}).map(row).join("")+'</div>'
   +(function(z){return z.length?'<details class="cmore"><summary>'+t("more",{n:z.length})+'</summary>'+z.map(row).join("")+'</details>':""})(rows.filter(function(r){return!r[2]}))}
 function row(r,i){var x=r[0],z=r[1]===null?null:zn(r[1]);return'<div class="cr" data-s="'+x.slug+'"><span class="rn">'+(r[1]===null?"":i+1)+'</span><a href="/opros/'+x.slug+'"><b>'+esc(x.p)+'</b><s>'+(r[2]?w(r[2]):t("none2"))+'</s></a><span class="cl" style="color:'+(z?z[0]:"#9A917F")+'">'+(z?sg(r[1]):"—")+'</span><span class="qv">'
   +[1,2,3,4].map(function(v){return'<button type="button" data-v="'+v+'" aria-label="'+t("ans")[v-1]+'"'+(ME[x.slug]==v?' class="on"':"")+'>'+ICN[v-1]+'<small>'+t("ans")[v-1]+'</small></button>'}).join("")+'</span></div>'}
 function pick(c){CC=c;paint();panel()}
 window.WPM=function(){for(var k in MINE)ME[k]=MINE[k];panel()};
 WP=paint;sel.onchange=function(){cur=sel.value;paint()};wcc.onchange=function(){pick(wcc.value)};
 M.addEventListener("click",function(e){var p=e.target.closest&&e.target.closest("path");if(p){pick(p.id.slice(2));cp.scrollIntoView({behavior:"smooth",block:"nearest"})}});
 M.addEventListener("mousemove",function(e){var p=e.target.closest&&e.target.closest("path");if(!p){tp.hidden=true;return}var k=p.id.slice(2),c=agg()[k],n=c?N(c):0,b=box.getBoundingClientRect();
  tp.innerHTML="<b>"+esc(nm(k))+"</b><br>"+(n>=D.malo?t("tip",{l:sg(lvl(c)),p:pct(c)})+" · "+w(n):n?w(n)+" · "+t("few"):t("tip0"));tp.hidden=false;tp.style.left=Math.min(Math.max(e.clientX-b.left,100),b.width-100)+"px";tp.style.top=(e.clientY-b.top)+"px"});
 M.addEventListener("mouseleave",function(){tp.hidden=true});
 cp.addEventListener("click",function(e){var bt=e.target.closest&&e.target.closest("button[data-v]");if(!bt)return;var s=bt.closest(".cr").dataset.s,v=+bt.dataset.v,tg="https://t.me/"+D.bot+"?start=op-"+s+"_"+v;
  if(!auth()){location.href=tg;return}var body={v:v};if(MY===null&&HOME)body.cc=HOME;  /* страну ещё не выбирал — ту, что подтвердил в «Твои ответы запишутся в страну» */
  fetch("/opros/api/"+s+"/golos",{method:"POST",headers:{"X-Init-Data":auth(),"Content-Type":"application/json"},body:JSON.stringify(body)}).then(function(r){if(!r.ok)throw r;return r.json()}).then(function(d){try{gtag("event","poll_vote",{slug:s})}catch(e){}
   var x=L.filter(function(y){return y.slug==s})[0];x.v=d.v;x.n=d.n;x.cc={};for(var k in d.cc)if(k)x.cc[k]=d.cc[k];MY=d.me.cc;ME[s]=v;MINE[s]=v;paint();panel();cards();done()}).catch(function(){location.href=tg})});
 if(auth()&&P[0])fetch("/opros/api/"+P[0].slug,{headers:{"X-Init-Data":auth()}}).then(function(r){return r.ok?r.json():null}).then(function(d){if(d&&d.me){MY=d.me.cc;if(MY)CC=MY;paint();panel()}});
 paint();panel()}
function sum(){var v=D.v,n=D.n,cc=Object.keys(D.cc).filter(function(k){return k}),A=t("ans");
 $("#sum").innerHTML='<div class="gauge">'+gauge(v)+'<p class="mut">'+t("lvl",{m:cc.length})+'</p></div><div>'+(n?'<div class="sbar">'+v.map(function(x,i){return'<i style="width:'+(100*x/n)+'%;background:'+COL[i]+'"></i>'}).join("")+'</div><ul>'+v.map(function(x,i){return'<li><i style="background:'+COL[i]+'"></i>'+A[i]+': <b>'+Math.round(100*x/n)+'%</b> ('+x+')</li>'}).join("")+'</ul>':'<p>'+t("wait")+'</p>')+'</div>';
 var rows=cc.map(function(k){return[k,lvl(D.cc[k]),N(D.cc[k])]}).filter(function(r){return r[2]>=D.malo});
 function lst(a){return a.map(function(r){return'<div class="row"><i class="z" style="background:'+col(r[1])+'"></i>'+esc(nm(r[0]))+'<s>'+w(r[2])+'</s><b>'+sg(r[1])+'</b></div>'}).join("")}
 $("#tops").innerHTML=rows.length>1?'<div><h3>'+t("hi")+'</h3>'+lst(rows.slice().sort(function(a,b){return b[1]-a[1]}).slice(0,5))+'</div><div><h3>'+t("lo")+'</h3>'+lst(rows.slice().sort(function(a,b){return a[1]-b[1]}).slice(0,5))+'</div>':"";
 if(K)fill($("#map"),D.cc);if(D.me&&D.me.v)document.querySelectorAll(".btns button").forEach(function(b){b.classList.toggle("on",+b.dataset.v===D.me.v)})}
var tip=$("#tip"),box=$(".map");
function show(e){var p=e.target.closest&&e.target.closest("path");if(!p||p.id.charAt(2)=="_"){tip.hidden=true;return}var k=p.id.slice(2),c=D.cc[k],n=c?N(c):0,b=box.getBoundingClientRect(),x=(e.touches?e.touches[0]:e).clientX,y=(e.touches?e.touches[0]:e).clientY;
 tip.innerHTML="<b>"+esc(nm(k))+"</b><br>"+(n>=D.malo?t("tip",{l:sg(lvl(c)),p:pct(c)})+" · "+w(n):n?w(n)+" · "+t("few"):t("tip0"));tip.hidden=false;
 tip.style.left=Math.min(Math.max(x-b.left,100),b.width-100)+"px";tip.style.top=(y-b.top)+"px"}
box.addEventListener("mousemove",show);box.addEventListener("click",show);box.addEventListener("mouseleave",function(){tip.hidden=true});
function auth(){if(window.Telegram&&Telegram.WebApp&&Telegram.WebApp.initData)return Telegram.WebApp.initData;try{var s=JSON.parse(sessionStorage.getItem("__telegram__initParams")||"{}").tgWebAppData;if(s)return s}catch(e){}try{var l=localStorage.getItem("obmen-login");return l?"tglogin:"+l:""}catch(e){return""}}
function put(d){var nm0=D.names,ls=D.list,q=D.q;D=Object.assign(D,d);D.names=nm0;D.list=ls;D.q=q;sum();return d}
function load(){fetch("/opros/api/"+D.slug,{headers:auth()?{"X-Init-Data":auth()}:{}}).then(function(r){return r.ok?r.json():null}).then(function(d){if(d)put(d)})}
var tgLink="https://t.me/"+D.bot+"?start=op-"+D.slug;
function tzc(){return{"Europe/Kiev":"UA","Europe/Kyiv":"UA","Europe/Uzhgorod":"UA","Europe/Simferopol":"UA"}[Intl.DateTimeFormat().resolvedOptions().timeZone||""]||""}
function guess(){var l=(navigator.languages||[navigator.language||""]).map(function(x){return(x.split("-")[1]||"").toUpperCase()}).filter(function(x){return D.names[x]})[0];
 if(l)return l;var tz=(Intl.DateTimeFormat().resolvedOptions().timeZone||"");return{"Europe/Kiev":"UA","Europe/Kyiv":"UA","Europe/Uzhgorod":"UA","Europe/Moscow":"RU","Europe/Minsk":"BY","Asia/Almaty":"KZ","Europe/Berlin":"DE","Europe/Warsaw":"PL","Europe/Chisinau":"MD","Europe/Riga":"LV","Europe/Vilnius":"LT","Europe/Tallinn":"EE","Asia/Tbilisi":"GE","Europe/London":"GB","Europe/Prague":"CZ","Europe/Helsinki":"FI"}[tz]||""}
function send(v,cc){var body={v:v};if(cc)body.cc=cc;
 return fetch("/opros/api/"+D.slug+"/golos",{method:"POST",headers:{"X-Init-Data":auth(),"Content-Type":"application/json"},body:JSON.stringify(body)}).then(function(r){if(!r.ok)throw r;return r.json()}).then(function(d){try{gtag("event","poll_vote",{slug:D.slug})}catch(e){}return put(d)})}
function ask(h){$("#ask").innerHTML=h;$("#ask").hidden=false}
function askCc(v){var g=D.geo||guess(),o=Object.keys(D.names).map(function(k){return[k,nm(k)]}).sort(function(a,b){return a[1].localeCompare(b[1],LG)});
 ask('<p>'+t("cc")+'</p><select id="cc"><option value="">'+t("pick")+'</option>'+o.map(function(x){return'<option value="'+x[0]+'"'+(x[0]==g?" selected":"")+'>'+esc(x[1])+'</option>'}).join("")+'</select><div class="acts"><button class="pb" id="ccok">'+t("ok")+'</button><button class="pb g" id="ccno">'+t("no")+'</button></div>');
 $("#ccok").onclick=function(){var c=$("#cc").value;if(c)send(v,c).then(function(){ask("<p>"+t("thx")+"</p>")})};
 $("#ccno").onclick=function(){send(v,"-").then(function(){ask("<p>"+t("done")+"</p>")})}}
document.querySelectorAll(".btns button").forEach(function(b){b.onclick=function(){var v=+b.dataset.v;
 if(!auth())return ask('<p>'+t("tg",{a:t("ans")[v-1]})+'</p><div class="acts"><a class="pb" href="'+tgLink+'_'+v+'">'+t("tgb")+'</a></div><p class="mut">'+t("login")+'</p>');
 send(v).then(function(d){d.me&&d.me.cc===null?askCc(v):ask("<p>"+t("done2")+"</p>")}).catch(function(){ask('<p>'+t("err")+' <a href="'+tgLink+'_'+v+'">'+t("err2")+'</a></p>')})}});
/* 18.12 решение пользователя: делиться — только «Скопировать ссылку» */
$("#share").innerHTML='<button type="button" id="cp">'+t("cp")+'</button>';
$("#cp").onclick=function(){(navigator.clipboard?navigator.clipboard.writeText(D.url):Promise.reject()).catch(function(){return navigator.share?navigator.share({title:D.q,url:D.url}):Promise.reject()}).then(function(){$("#cp").textContent=t("cpd")}).catch(function(){$("#share").innerHTML='<input readonly style="font:inherit;padding:10px;border-radius:10px;border:1px solid var(--line);width:100%" value="'+esc(D.url)+'">';$("#share input").select()})};  /* скопировать не дали — показываем ссылку выделенной */
sum();if(auth())load();setInterval(function(){if(!document.hidden)load()},20000)})()"""


# ---------- бот ----------
bot = Router()
WAIT: dict[int, int] = {}  # кто пишет название страны → опрос, к которому вернуться (ponytail: в памяти, перезапуск забывает)
GUESS = {"ru": ("UA", "RU", "BY", "KZ"), "uk": ("UA", "PL", "DE", "CZ"), "be": ("BY",), "kk": ("KZ",), "en": ("US", "GB", "CA", "AU"),
         "de": ("DE", "AT", "CH"), "pl": ("PL",), "fr": ("FR", "BE", "CA"), "es": ("ES", "MX", "AR"), "it": ("IT",), "pt": ("BR", "PT"),
         "tr": ("TR",), "uz": ("UZ",), "ro": ("RO", "MD"), "he": ("IL",), "lv": ("LV",), "lt": ("LT",), "et": ("EE",), "ka": ("GE",),
         "hy": ("AM",), "az": ("AZ",), "cs": ("CZ",), "sk": ("SK",), "bg": ("BG",), "sr": ("RS",), "hu": ("HU",), "nl": ("NL", "BE")}
LINK = re.compile(r"^/start op-([a-z0-9-]{2,40})(?:_([1-4]))?$")
# Тексты бота на языке Telegram человека (как приветствие в app/pause.py).
BT = {"ru": {"ans": OTVETY, "title": "Опрос доверия", "now": "Твой ответ: {}. Передумаешь — нажми другой.", "one": "Один аккаунт — один голос.",
             "res": "📊 Результаты и карта", "other": "🌍 Другая — напишу название", "skip": "Не указывать",
             "done": "✅ Голос учтён: {}.", "lvl": "Уровень доверия: {z} <b>{l}</b> из ±100 ({zn}), доверяют {p}% · ответов: {n}, стран: {m}.",
             "zn": ("высокий", "средний", "низкий"), "inc": "{c}: {z} {l} (ответов: {n}).", "share": "📤 Позвать друзей",
             "sharet": " Ответь и посмотри карту доверия", "next": "➡️ Следующий опрос", "cc": "🌍 Страна: {} — сменить", "nocc": "не указана",
             "closed": "Этот опрос закрыт. Все опросы: ", "ask": "Голос учтён ✓\n\nИз какой ты страны? Так на карте будет видно, где доверяют больше. "
             "Спрошу один раз, номер телефона не нужен.", "pick": "Выбери свою страну:", "type": "Напиши название своей страны, например: Германия",
             "nf": "Такую страну не нашёл. Напиши ещё раз, например: Германия, Казахстан, США", "which": "Какая из них?"},
      "uk": {"ans": ("Так", "Радше так", "Радше ні", "Ні"), "title": "Опитування про довіру", "now": "Твоя відповідь: {}. Передумаєш — натисни іншу.",
             "one": "Один акаунт — один голос.", "res": "📊 Результати й карта", "other": "🌍 Інша — напишу назву", "skip": "Не вказувати",
             "done": "✅ Голос враховано: {}.", "lvl": "Рівень довіри: {z} <b>{l}</b> з ±100 ({zn}), довіряють {p}% · відповідей: {n}, країн: {m}.",
             "zn": ("високий", "середній", "низький"), "inc": "{c}: {z} {l} (відповідей: {n}).", "share": "📤 Покликати друзів",
             "sharet": " Відповідай і подивись карту довіри", "next": "➡️ Наступне опитування", "cc": "🌍 Країна: {} — змінити", "nocc": "не вказана",
             "closed": "Це опитування закрите. Усі опитування: ", "ask": "Голос враховано ✓\n\nЗ якої ти країни? Так на карті буде видно, де довіряють більше. "
             "Запитаю один раз, номер телефону не потрібен.", "pick": "Обери свою країну:", "type": "Напиши назву своєї країни, наприклад: Польща",
             "nf": "Такої країни не знайшов. Напиши ще раз, наприклад: Польща, Німеччина, Україна", "which": "Яка з них?"},
      "en": {"ans": ("Yes", "Mostly yes", "Mostly no", "No"), "title": "Trust survey", "now": "Your answer: {}. Changed your mind? Tap another one.",
             "one": "One account, one vote.", "res": "📊 Results and map", "other": "🌍 Other — I'll type it", "skip": "Skip",
             "done": "✅ Vote counted: {}.", "lvl": "Trust level: {z} <b>{l}</b> out of ±100 ({zn}), {p}% trust · answers: {n}, countries: {m}.",
             "zn": ("high", "medium", "low"), "inc": "{c}: {z} {l} (answers: {n}).", "share": "📤 Invite friends",
             "sharet": " Answer and see the trust map", "next": "➡️ Next poll", "cc": "🌍 Country: {} — change", "nocc": "not set",
             "closed": "This poll is closed. All polls: ", "ask": "Vote counted ✓\n\nWhich country are you from? Then the map shows where trust is higher. "
             "I ask once, no phone number needed.", "pick": "Choose your country:", "type": "Type the name of your country, for example: Germany",
             "nf": "I couldn't find that country. Try again, for example: Germany, Canada, USA", "which": "Which one?"}}


def _lg(u) -> str:
    from .pause import lang_of  # pause подключает этот модуль: импорт здесь
    return lang_of(getattr(u, "language_code", None))


def _url(lang: str, path: str) -> str:
    return landing.SITE + i18n_web.url(lang, path)


def _kb(rows) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _ask(p: dict, lang: str, now: int = 0) -> tuple[str, InlineKeyboardMarkup]:
    T = BT[lang]
    t = f"🌉 <b>{T['title']}</b>\n\n<b>{html.escape(qt(p, lang))}</b>\n\n" + (T["now"].format(T["ans"][now - 1]) if now else T["one"])
    b = [B(text=f"{ICONS[i]} {o}", callback_data=f"op:{p['id']}:{i + 1}") for i, o in enumerate(T["ans"])]
    return t, _kb([b[:2], b[2:], [B(text=T["res"], web_app=WebAppInfo(url=_url(lang, f"/opros/{p['slug']}")))]])


def _cc_kb(pid: int, code: str | None, lang: str) -> InlineKeyboardMarkup:
    lc, _, reg = (code or "ru").partition("-")
    ccs = list(dict.fromkeys(([reg.upper()] if reg.upper() in STRANY else []) + list(GUESS.get(lc.lower(), GUESS["en"]))))
    b = [B(text=name(cc, lang), callback_data=f"oc:{pid}:{cc}") for cc in ccs]
    return _kb([b[i:i + 2] for i in range(0, len(b), 2)] + [[B(text=BT[lang]["other"], callback_data=f"oc:{pid}:?")],
                                                          [B(text=BT[lang]["skip"], callback_data=f"oc:{pid}:-")]])


def _done(c, p: dict, uid: int, lang: str) -> tuple[str, InlineKeyboardMarkup]:
    T, r, cc = BT[lang], results(c, p["id"]), my_cc(c, uid)
    v = c.execute("SELECT v FROM opros_golos WHERE opros=? AND uid=?", (p["id"], uid)).fetchone()
    lv, zi = lvl(r["v"]), [z[1] for z in ZONES]
    t = (T["done"].format(T["ans"][v["v"] - 1]) + f"\n\n<b>{html.escape(qt(p, lang))}</b>\n"
         + T["lvl"].format(z=zone(lv)[0], l=sg(lv), zn=T["zn"][zi.index(zone(lv)[0])], p=pct(r["v"]), n=r["n"], m=len([k for k in r["cc"] if k])))
    if cc and cc in r["cc"]:
        lc = lvl(r["cc"][cc])
        t += "\n" + T["inc"].format(c=name(cc, lang), z=zone(lc)[0], l=sg(lc), n=sum(r["cc"][cc]))
    url = _url(lang, f"/opros/{p['slug']}")
    rows = [[B(text=T["res"], web_app=WebAppInfo(url=url))],
            [B(text=T["share"], url=f"https://t.me/share/url?url={quote(url)}&text={quote(qt(p, lang) + T['sharet'])}")]]
    done = {r[0] for r in c.execute("SELECT opros FROM opros_golos WHERE uid=?", (uid,))}
    nxt = next((x for x in polls(c) if x["id"] not in done), None)  # следующий — в порядке страницы: сначала профессии
    if nxt:
        rows.append([B(text=T["next"], callback_data=f"on:{nxt['id']}")])
    rows.append([B(text=T["cc"].format(name(cc, lang) if cc else T["nocc"]), callback_data=f"oc:{p['id']}:!")])
    return t, _kb(rows)


def _by_id(c, pid: int) -> dict | None:
    r = c.execute("SELECT * FROM opros WHERE id=? AND vkl=1", (pid,)).fetchone()
    return dict(r) if r else None


@bot.message(F.chat.type == "private", F.text.regexp(LINK.pattern))
async def start_link(msg: Message):
    slug, v = LINK.match(msg.text).groups()
    uid, lang = msg.from_user.id, _lg(msg.from_user)
    with closing(_db()) as c:
        nunu.mark_src(c, uid, f"op-{slug}"[:32] + ":bot")  # «Откуда приходят» в админке
        r = c.execute("SELECT * FROM opros WHERE slug=? AND vkl=1", (slug,)).fetchone()
        if not r:
            return await msg.answer(BT[lang]["closed"] + _url(lang, "/opros"))
        p = dict(r)
        if v:
            vote(c, p["id"], uid, int(v))
            return await _after(msg, c, p, uid, msg.from_user)
        now = c.execute("SELECT v FROM opros_golos WHERE opros=? AND uid=?", (p["id"], uid)).fetchone()
    t, kb = _ask(p, lang, now["v"] if now else 0)
    await msg.answer(t, parse_mode="HTML", reply_markup=kb)


async def _after(m: Message, c, p: dict, uid: int, u):
    """После голоса: страну спросить один раз, потом итог."""
    lang = _lg(u)
    if my_cc(c, uid) is None:
        return await m.answer(BT[lang]["ask"], reply_markup=_cc_kb(p["id"], u.language_code, lang))
    t, kb = _done(c, p, uid, lang)
    await m.answer(t, parse_mode="HTML", reply_markup=kb)


@bot.callback_query(F.data.regexp(r"^(op|oc|on):"))
async def buttons(cb: CallbackQuery):
    k, pid, x = (cb.data.split(":") + [""])[:3]
    uid, lang = cb.from_user.id, _lg(cb.from_user)
    await cb.answer()
    with closing(_db()) as c:
        p = _by_id(c, int(pid))
        if not p:
            return await cb.message.answer(BT[lang]["closed"] + _url(lang, "/opros"))
        if k == "on":
            t, kb = _ask(p, lang)
            return await cb.message.answer(t, parse_mode="HTML", reply_markup=kb)
        if k == "op":
            vote(c, p["id"], uid, int(x))
            return await _after(cb.message, c, p, uid, cb.from_user)
        if x == "!":
            return await cb.message.answer(BT[lang]["pick"], reply_markup=_cc_kb(p["id"], cb.from_user.language_code, lang))
        if x == "?":
            WAIT[uid] = p["id"]
            return await cb.message.answer(BT[lang]["type"])
        set_cc(c, uid, x)
        WAIT.pop(uid, None)  # выбрал кнопкой после «Какая из них?» — больше не ждём названия
        t, kb = _done(c, p, uid, lang)
    await cb.message.answer(t, parse_mode="HTML", reply_markup=kb)


@bot.message(F.chat.type == "private", F.text, F.func(lambda m: m.from_user and m.from_user.id in WAIT and not m.text.startswith("/")))
async def typed_country(msg: Message):
    uid, found, lang = msg.from_user.id, find(msg.text), _lg(msg.from_user)
    if not found:
        return await msg.answer(BT[lang]["nf"])
    if len(found) > 1:
        return await msg.answer(BT[lang]["which"], reply_markup=_kb([[B(text=name(cc, lang), callback_data=f"oc:{WAIT[uid]}:{cc}")] for cc in found]))
    pid = WAIT.pop(uid)
    with closing(_db()) as c:
        set_cc(c, uid, found[0])
        p = _by_id(c, pid)
        if p:
            t, kb = _done(c, p, uid, lang)
            await msg.answer(t, parse_mode="HTML", reply_markup=kb)


# ---------- админка ----------
admin = APIRouter(prefix="/nunu/admin/api/x/opros")


@admin.get("")
def adm_list(req: Request, x_admin_key: str | None = Header(default=None)):
    from . import admin_more
    admin_more._a(req, x_admin_key)
    with closing(_db()) as c:
        rs = [(p, results(c, p["id"])) for p in polls(c, True)]
    return [{**p, "n": r["n"], "v": r["v"], "pct": pct(r["v"]), "lvl": lvl(r["v"])} for p, r in rs]


@admin.post("")
async def adm_save(req: Request, x_admin_key: str | None = Header(default=None)):
    """{slug, q, q_uk, q_en, vkl}: новый опрос или правка вопроса/видимости по адресу."""
    from . import admin_more
    admin_more._a(req, x_admin_key)
    b = await req.json()
    slug, q = str(b.get("slug", "")).strip().lower(), str(b.get("q", "")).strip()[:200]
    if not SLUG.match(slug) or not q:
        raise HTTPException(422, "Адрес — латиницей, цифрами и дефисом (2–40 знаков), вопрос — не пустой")
    with closing(_db()) as c, c:
        c.execute("INSERT INTO opros(slug, q, q_uk, q_en, vkl) VALUES(?,?,?,?,?) ON CONFLICT(slug) DO UPDATE SET "
                  "q=excluded.q, q_uk=excluded.q_uk, q_en=excluded.q_en, vkl=excluded.vkl",
                  (slug, q, str(b.get("q_uk", "")).strip()[:200], str(b.get("q_en", "")).strip()[:200], 1 if b.get("vkl", True) else 0))
    return {"ok": True}
