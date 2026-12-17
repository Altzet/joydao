"""Мост доверия (17.12.2026): опросы «Доверяете ли вы …?» с картой стран — /opros, /opros/<адрес>.

- Голос — только с аккаунтом Telegram: в боте (ссылка t.me/JOYDAO_bot?start=op-<адрес>[_<голос>]), внутри приложения
  или на сайте после входа виджетом Telegram. Один аккаунт — один голос на опрос, передумал — голос меняется.
- Страну человек выбирает сам, один раз на все опросы (номер телефона не нужен). Можно не указывать:
  голос идёт в общий итог, на карту — нет.
- Уровень доверия от −100 до +100 (lvl), цвет светофора: 🟢 от +30, 🟡 от −30, 🔴 ниже; ещё «доверяют, %» = («Да» + «Скорее да») / все.
- Опросы правятся в админке («Опросы»): добавить, переписать вопрос, спрятать.
Карта: world-atlas 110m (Natural Earth, общественное достояние) в проекции Natural Earth → app/data/karta-mira.json;
названия стран — i18n-iso-countries → app/data/strany.json (первое имя — как показываем).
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

from . import config, landing, nunu

DATA = Path(__file__).parent / "data"
STRANY: dict[str, list[str]] = json.loads((DATA / "strany.json").read_text(encoding="utf-8"))
KARTA = (DATA / "karta-mira.json").read_bytes()
OTVETY = ("Да", "Скорее да", "Скорее нет", "Нет")  # голос 1..4
MALO = 3  # ponytail: меньше голосов — страна на карте бледная («мало голосов»); подстроить по данным
SLUG = re.compile(r"^[a-z0-9-]{2,40}$")
SEED = (("gosudarstvo", "Доверяете ли вы государственной системе?"), ("policiya", "Доверяете ли вы полиции?"),
        ("mediki", "Доверяете ли вы медикам?"), ("druzya", "Доверяете ли вы своим друзьям?"),
        ("sosedi", "Доверяете ли вы соседям?"))


def _db() -> sqlite3.Connection:
    c = nunu._db()
    c.executescript("""
CREATE TABLE IF NOT EXISTS opros (id INTEGER PRIMARY KEY AUTOINCREMENT, slug TEXT UNIQUE NOT NULL, q TEXT NOT NULL,
    vkl INTEGER NOT NULL DEFAULT 1, at TEXT DEFAULT (datetime('now')));
CREATE TABLE IF NOT EXISTS opros_golos (opros INTEGER NOT NULL, uid INTEGER NOT NULL, v INTEGER NOT NULL,
    at TEXT DEFAULT (datetime('now')), PRIMARY KEY (opros, uid));
CREATE TABLE IF NOT EXISTS opros_strana (uid INTEGER PRIMARY KEY, cc TEXT NOT NULL);""")
    if not c.execute("SELECT 1 FROM opros").fetchone():
        with c:
            c.executemany("INSERT INTO opros(slug, q) VALUES(?, ?)", SEED)
    return c


def name(cc: str) -> str:
    return STRANY.get(cc, [cc])[0]


def polls(c, all_: bool = False) -> list[dict]:
    return [dict(r) for r in c.execute("SELECT * FROM opros" + ("" if all_ else " WHERE vkl=1") + " ORDER BY id")]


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
# Опросы пока только по-русски: translate="no" на <main>, чтобы перевод сайта (static/i18n.js) не смешивал языки.
router = APIRouter()


def _me(init_data: str | None):
    try:
        return nunu._user(init_data) if init_data else None
    except HTTPException:
        return None


def _out(c, p: dict, uid: int | None = None) -> dict:
    d = {"slug": p["slug"], "q": p["q"], **results(c, p["id"])}
    if uid:
        r = c.execute("SELECT v FROM opros_golos WHERE opros=? AND uid=?", (p["id"], uid)).fetchone()
        d["me"] = {"v": r["v"] if r else 0, "cc": my_cc(c, uid)}
    return d


@router.get("/opros/karta.json")
def karta():
    return Response(KARTA, media_type="application/json", headers={"Cache-Control": "public, max-age=604800"})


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


def _head(title: str, desc: str, path: str) -> str:
    E, url = html.escape, landing.SITE + path
    return (f'<!doctype html><html lang="ru"><head><meta charset="utf-8">{landing.I18N}<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{E(title)}</title><meta name="description" content="{E(desc)}"><link rel="canonical" href="{url}">'
            f'<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc)}"><meta property="og:url" content="{url}">'
            f'<meta property="og:image" content="{landing.absu("/img/og-joydao.jpg")}"><meta name="twitter:card" content="summary_large_image">'
            f'{landing.ICON}<style>{landing.CSS}{landing.HEADER_CSS}{CSS}</style></head><body>{landing.header("/opros")}')


def _foot(d: dict) -> str:
    data = json.dumps(d, ensure_ascii=False).replace("</", "<\\/")
    return (f'<script id="od" type="application/json">{data}</script><script>{JS}</script>'
            f'<footer><div class="w"><span>JoyDAO · Мост доверия</span><a class="sp" href="/opros">Все опросы →</a></div></footer>{landing.tg_js()}</body></html>')


LEGEND = ('<div class="leg"><span><i class="z g"></i>Высокое доверие: от +30</span><span><i class="z y"></i>Среднее: от −30 до +30</span>'
          '<span><i class="z r"></i>Низкое: ниже −30</span><span><i class="z n"></i>Голосов пока нет</span></div>')
WHY = ('<p class="lead">Сегодня людям трудно доверять друг другу. Мы хотим увидеть, <b>где и кому доверяют люди</b>: '
       'полиции, врачам, государству, друзьям — в Украине, Финляндии, Америке и любой другой стране. '
       'Ответь на вопрос, посмотри карту и спроси друзей: «А ты доверяешь?»</p>')
HOW = ('<details class="how"><summary>Как считаем уровень доверия</summary><p>«Да» = +100, «Скорее да» = +50, «Скорее нет» = −50, «Нет» = −100. '
       'Уровень — среднее всех ответов: от −100 (никто не доверяет) до +100 (доверяют все). '
       'Голосуют через Telegram: один аккаунт — один голос. Страну человек выбирает сам, номер телефона не нужен. '
       'Страна, где меньше 3 голосов, на карте бледная: рано делать выводы.</p></details>')


def _card(c, p: dict, i: int) -> str:
    r = results(c, p["id"])
    cc = {k: v for k, v in r["cc"].items() if k}
    return (f'<a class="oc" href="/opros/{p["slug"]}"><svg class="mini" viewBox="0 0 1000 500" data-i="{i}" aria-hidden="true"></svg>'
            f'<div class="ob"><b class="oq">{html.escape(p["q"])}</b><div class="gauge" data-i="{i}"></div>'
            f'<span class="go">Ответить и смотреть карту →</span></div></a>'), {"v": r["v"], "n": r["n"], "cc": cc}


@router.get("/opros")
def page_list():
    with closing(_db()) as c:
        cards = [_card(c, p, i) for i, p in enumerate(polls(c))]
    return HTMLResponse(_head("Мост доверия — кому доверяют люди в разных странах · опросы JoyDAO",
                              "Доверяете ли вы государству, полиции, медикам, друзьям? Ответь через Telegram и смотри на карте мира, где доверяют больше.", "/opros")
                        + f'<main class="r op" translate="no"><section class="hero"><p class="lbl">🌉 Мост доверия</p><h1>Кому доверяют люди в&nbsp;разных странах?</h1>{WHY}'
                        f'{LEGEND}</section><div class="ocs">{"".join(h for h, _ in cards)}</div>{HOW}</main>'
                        + _foot({"list": [d for _, d in cards]}))


@router.get("/opros/{slug}")
def page_poll(slug: str):
    with closing(_db()) as c:
        p = poll(c, slug)
        d = _out(c, p)
        others = [_card(c, x, i) for i, x in enumerate(y for y in polls(c) if y["id"] != p["id"])]
    desc = (f"Уровень доверия {sg(lvl(d['v']))}, ответов: {d['n']}. " if d["n"] else "") + "Ответь через Telegram и посмотри на карте мира, где доверяют больше."
    btns = "".join(f'<button type="button" data-v="{i + 1}" class="a{i}"><span>{ICONS[i]}</span>{o}</button>' for i, o in enumerate(OTVETY))
    return HTMLResponse(_head(f"{p['q']} — карта доверия по странам · JoyDAO", desc, f"/opros/{slug}")
                        + f'<main class="r op" translate="no"><p class="lbl"><a href="/opros">← 🌉 Мост доверия</a></p>'
                        f'<section class="card q"><h1>{html.escape(p["q"])}</h1><p class="mut">Твой ответ — одна точка на карте мира. Один аккаунт Telegram — один голос, передумаешь — нажми другой.</p>'
                        f'<div class="btns">{btns}</div><div id="ask" hidden></div></section>'
                        '<section class="card sum" id="sum"></section>'
                        '<section class="card"><h2>Карта доверия</h2>' + LEGEND
                        + '<div class="map"><svg id="map" viewBox="0 0 1000 500" role="img" aria-label="Карта доверия по странам"></svg><div id="tip" hidden></div></div>'
                        '<p class="mut">Наведи или нажми на страну. Бледная — меньше 3 голосов.</p><div id="tops"></div></section>'
                        '<section class="card shr"><h2>А твои друзья доверяют?</h2><p>Отправь опрос — посмотрим, совпадёте ли вы.</p><div class="share" id="share"></div></section>'
                        + HOW + (f'<h2>Другие опросы</h2><div class="ocs">{"".join(h for h, _ in others)}</div>' if others else "")
                        + "</main>" + _foot({**d, "bot": config.BOT_USERNAME, "names": {k: v[0] for k, v in STRANY.items()},
                                             "url": f"{landing.SITE}/opros/{slug}", "malo": MALO, "list": [x for _, x in others]}))


CSS = """body{background:#FBF3E6}main.op{max-width:1040px;margin:0 auto;padding:28px clamp(16px,4vw,48px) 80px}.op .lbl{margin:0 0 6px;color:var(--acc);font-weight:600}.op .lbl a{color:inherit;text-decoration:none}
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
.how{margin:16px 0;padding:14px 18px;border-radius:16px;background:rgba(255,255,255,.6);box-shadow:inset 0 0 0 1px var(--line)}.how summary{cursor:pointer;font-weight:600;color:var(--acc)}"""

# Страницы считаются в браузере из одних данных: и при загрузке, и при живом обновлении раз в 20 с.
JS = r"""(function(){
var D=JSON.parse(document.getElementById("od").textContent),$=function(s){return document.querySelector(s)},K=null,
COL=["#2E9E5B","#8CC152","#F29E4C","#D64545"],ANS=["Да","Скорее да","Скорее нет","Нет"];
function N(v){return v[0]+v[1]+v[2]+v[3]}
function lvl(v){var n=N(v);return n?Math.round((100*v[0]+50*v[1]-50*v[2]-100*v[3])/n):null}
function pct(v){var n=N(v);return n?Math.round(100*(v[0]+v[1])/n):null}
function sg(l){return(l>0?"+":l<0?"−":"")+Math.abs(l)}
function zn(l){return l>=30?["#2E9E5B","высокое доверие"]:l>=-30?["#D9A21B","среднее доверие"]:["#D64545","низкое доверие"]}
function mix(a,b,t){var x=parseInt(a.slice(1),16),y=parseInt(b.slice(1),16),r=function(s){return Math.round(((x>>s)&255)*(1-t)+((y>>s)&255)*t)};return"rgb("+r(16)+","+r(8)+","+r(0)+")"}
function col(l){return l<0?mix("#D64545","#F2B632",(l+100)/100):mix("#F2B632","#2E9E5B",l/100)}
function w(n,a,b,c){var m=n%10,h=n%100;return m==1&&h!=11?a:m>=2&&m<=4&&(h<10||h>=20)?b:c}
function esc(s){return String(s).replace(/[&<>"]/g,function(c){return"&#"+c.charCodeAt(0)+";"})}
function gauge(v){var n=N(v),l=lvl(v);if(!n)return'<div class="t"><span class="l" style="color:#9A917F">—</span><span class="s">ответов пока нет, будь первым</span></div><div class="gb"></div><div class="gs"><span>−100</span><span>0</span><span>+100</span></div>';
 var z=zn(l);return'<div class="t"><span class="l" style="color:'+z[0]+'">'+sg(l)+'</span><span class="s"><b style="color:'+z[0]+'">'+z[1]+'</b><br>доверяют '+pct(v)+'% · '+n+' '+w(n,"ответ","ответа","ответов")+'</span></div><div class="gb"><b style="left:'+(l+100)/2+'%"></b></div><div class="gs"><span>−100</span><span>0</span><span>+100</span></div>'}
function fill(svg,cc){svg.querySelectorAll("path").forEach(function(e){var c=cc[e.id.split("-")[1]],n=c?N(c):0;e.classList.toggle("v",!!n);e.style.fill=n?col(lvl(c)):"";e.style.fillOpacity=n&&n<(D.malo||3)?.4:""})}
function draw(svg,pre){var s="";for(var c in K)s+='<path id="'+pre+"-"+c+'" d="'+K[c]+'"/>';svg.innerHTML=s}
function cards(){(D.list||[]).forEach(function(x,i){var g=document.querySelectorAll(".gauge")[i],m=document.querySelectorAll(".mini")[i];if(g)g.innerHTML=gauge(x.v);if(m&&K){draw(m,"m"+i);fill(m,x.cc)}})}
fetch("/opros/karta.json").then(function(r){return r.json()}).then(function(k){K=k;cards();if(D.slug){draw($("#map"),"c");fill($("#map"),D.cc)}});
cards();if(!D.slug)return;
function sum(){var v=D.v,n=D.n,cc=Object.keys(D.cc).filter(function(k){return k});
 $("#sum").innerHTML='<div class="gauge">'+gauge(v)+'<p class="mut">Уровень доверия · стран: '+cc.length+'</p></div><div>'+(n?'<div class="sbar">'+v.map(function(x,i){return'<i style="width:'+(100*x/n)+'%;background:'+COL[i]+'"></i>'}).join("")+'</div><ul>'+v.map(function(x,i){return'<li><i style="background:'+COL[i]+'"></i>'+ANS[i]+': <b>'+Math.round(100*x/n)+'%</b> ('+x+')</li>'}).join("")+'</ul>':'<p>Как только люди ответят, здесь появится итог, а страны на карте окрасятся.</p>')+'</div>';
 var rows=cc.map(function(k){return[k,lvl(D.cc[k]),N(D.cc[k])]}).filter(function(r){return r[2]>=D.malo});
 function lst(a){return a.map(function(r){return'<div class="row"><i class="z" style="background:'+col(r[1])+'"></i>'+esc(D.names[r[0]]||r[0])+'<s>'+r[2]+' '+w(r[2],"ответ","ответа","ответов")+'</s><b>'+sg(r[1])+'</b></div>'}).join("")}
 $("#tops").innerHTML=rows.length>1?'<div><h3>🟢 Где доверяют больше</h3>'+lst(rows.slice().sort(function(a,b){return b[1]-a[1]}).slice(0,5))+'</div><div><h3>🔴 Где доверяют меньше</h3>'+lst(rows.slice().sort(function(a,b){return a[1]-b[1]}).slice(0,5))+'</div>':"";
 if(K)fill($("#map"),D.cc);if(D.me&&D.me.v)document.querySelectorAll(".btns button").forEach(function(b){b.classList.toggle("on",+b.dataset.v===D.me.v)})}
var tip=$("#tip"),box=$(".map");
function show(e){var p=e.target.closest&&e.target.closest("path");if(!p||p.id.charAt(2)=="_"){tip.hidden=true;return}var k=p.id.slice(2),c=D.cc[k],n=c?N(c):0,b=box.getBoundingClientRect(),x=(e.touches?e.touches[0]:e).clientX,y=(e.touches?e.touches[0]:e).clientY;
 tip.innerHTML="<b>"+esc(D.names[k]||k)+"</b><br>"+(n?"уровень "+sg(lvl(c))+", доверяют "+pct(c)+"% · "+n+" "+w(n,"ответ","ответа","ответов"):"ответов пока нет");tip.hidden=false;
 tip.style.left=Math.min(Math.max(x-b.left,100),b.width-100)+"px";tip.style.top=(y-b.top)+"px"}
box.addEventListener("mousemove",show);box.addEventListener("click",show);box.addEventListener("mouseleave",function(){tip.hidden=true});
function auth(){if(window.Telegram&&Telegram.WebApp&&Telegram.WebApp.initData)return Telegram.WebApp.initData;try{var s=JSON.parse(sessionStorage.getItem("__telegram__initParams")||"{}").tgWebAppData;if(s)return s}catch(e){}try{var l=localStorage.getItem("obmen-login");return l?"tglogin:"+l:""}catch(e){return""}}
function put(d){var nm=D.names,ls=D.list;D=Object.assign(D,d);D.names=nm;D.list=ls;sum();return d}
function load(){fetch("/opros/api/"+D.slug,{headers:auth()?{"X-Init-Data":auth()}:{}}).then(function(r){return r.ok?r.json():null}).then(function(d){if(d)put(d)})}
var tgLink="https://t.me/"+D.bot+"?start=op-"+D.slug;
function guess(){var l=(navigator.languages||[navigator.language||""]).map(function(x){return(x.split("-")[1]||"").toUpperCase()}).filter(function(x){return D.names[x]})[0];
 if(l)return l;var tz=(Intl.DateTimeFormat().resolvedOptions().timeZone||"");return{"Europe/Kiev":"UA","Europe/Kyiv":"UA","Europe/Uzhgorod":"UA","Europe/Moscow":"RU","Europe/Minsk":"BY","Asia/Almaty":"KZ","Europe/Berlin":"DE","Europe/Warsaw":"PL","Europe/Chisinau":"MD","Europe/Riga":"LV","Europe/Vilnius":"LT","Europe/Tallinn":"EE","Asia/Tbilisi":"GE","Europe/London":"GB","Europe/Prague":"CZ","Europe/Helsinki":"FI"}[tz]||""}
function send(v,cc){var body={v:v};if(cc)body.cc=cc;
 return fetch("/opros/api/"+D.slug+"/golos",{method:"POST",headers:{"X-Init-Data":auth(),"Content-Type":"application/json"},body:JSON.stringify(body)}).then(function(r){if(!r.ok)throw r;return r.json()}).then(put)}
function ask(h){$("#ask").innerHTML=h;$("#ask").hidden=false}
function askCc(v){var g=guess(),o=Object.keys(D.names).map(function(k){return[k,D.names[k]]}).sort(function(a,b){return a[1].localeCompare(b[1],"ru")});
 ask('<p><b>Голос учтён ✓</b> Из какой ты страны? Тогда твой ответ появится на карте. Спросим один раз, номер телефона не нужен.</p><select id="cc"><option value="">— выбери страну —</option>'+o.map(function(x){return'<option value="'+x[0]+'"'+(x[0]==g?" selected":"")+'>'+esc(x[1])+'</option>'}).join("")+'</select><div class="acts"><button class="pb" id="ccok">Готово</button><button class="pb g" id="ccno">Не указывать</button></div>');
 $("#ccok").onclick=function(){var c=$("#cc").value;if(c)send(v,c).then(function(){ask("<p>Спасибо! Твоя страна на карте 🌍 Теперь спроси друзей 👇</p>")})};
 $("#ccno").onclick=function(){send(v,"-").then(function(){ask("<p>Голос учтён ✓</p>")})}}
document.querySelectorAll(".btns button").forEach(function(b){b.onclick=function(){var v=+b.dataset.v;
 if(!auth())return ask('<p>Отвечают через Telegram: так один человек — один голос. Бот запомнит твой ответ «'+ANS[v-1]+'» и спросит страну.</p><div class="acts"><a class="pb" href="'+tgLink+'_'+v+'">Ответить в Telegram</a></div><p class="mut">Уже входил на сайт через Telegram? Нажми «Войти» вверху и отвечай прямо здесь.</p>');
 send(v).then(function(d){d.me&&d.me.cc===null?askCc(v):ask("<p>Голос учтён ✓ Спроси друзей 👇</p>")}).catch(function(){ask('<p>Не получилось. <a href="'+tgLink+'_'+v+'">Ответь в Telegram</a></p>')})}});
var u=encodeURIComponent(D.url),t=encodeURIComponent(D.q+" Ответь и посмотри карту доверия:");
$("#share").innerHTML='<a target="_blank" rel="noopener" href="https://t.me/share/url?url='+u+'&text='+t+'">✈️ Telegram</a><a target="_blank" rel="noopener" href="https://wa.me/?text='+t+'%20'+u+'">WhatsApp</a><a target="_blank" rel="noopener" href="https://vk.com/share.php?url='+u+'">ВКонтакте</a><a target="_blank" rel="noopener" href="https://www.facebook.com/sharer/sharer.php?u='+u+'">Facebook</a><a target="_blank" rel="noopener" href="https://x.com/intent/post?url='+u+'&text='+t+'">X</a><button type="button" id="cp">🔗 Скопировать ссылку</button>';
$("#cp").onclick=function(){(navigator.share?navigator.share({title:D.q,url:D.url}):navigator.clipboard.writeText(D.url)).then(function(){$("#cp").textContent="Готово ✓"}).catch(function(){})};
sum();if(auth())load();setInterval(function(){if(!document.hidden)load()},20000)})()"""


# ---------- бот ----------
bot = Router()
WAIT: dict[int, int] = {}  # кто пишет название страны → опрос, к которому вернуться (ponytail: в памяти, перезапуск забывает)
GUESS = {"ru": ("UA", "RU", "BY", "KZ"), "uk": ("UA", "PL", "DE", "CZ"), "be": ("BY",), "kk": ("KZ",), "en": ("US", "GB", "CA", "AU"),
         "de": ("DE", "AT", "CH"), "pl": ("PL",), "fr": ("FR", "BE", "CA"), "es": ("ES", "MX", "AR"), "it": ("IT",), "pt": ("BR", "PT"),
         "tr": ("TR",), "uz": ("UZ",), "ro": ("RO", "MD"), "he": ("IL",), "lv": ("LV",), "lt": ("LT",), "et": ("EE",), "ka": ("GE",),
         "hy": ("AM",), "az": ("AZ",), "cs": ("CZ",), "sk": ("SK",), "bg": ("BG",), "sr": ("RS",), "hu": ("HU",), "nl": ("NL", "BE")}
LINK = re.compile(r"^/start op-([a-z0-9-]{2,40})(?:_([1-4]))?$")


def _kb(rows) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _ask(p: dict, now: int = 0) -> tuple[str, InlineKeyboardMarkup]:
    t = f"🌉 <b>Мост доверия</b>\n\n<b>{html.escape(p['q'])}</b>\n\n" + (
        f"Твой ответ: {OTVETY[now - 1]}. Передумаешь — нажми другой." if now else "Один аккаунт — один голос.")
    b = [B(text=f"{ICONS[i]} {o}", callback_data=f"op:{p['id']}:{i + 1}") for i, o in enumerate(OTVETY)]
    return t, _kb([b[:2], b[2:], [B(text="📊 Результаты и карта", web_app=WebAppInfo(url=f"{landing.SITE}/opros/{p['slug']}"))]])


def _cc_kb(pid: int, lang: str | None) -> InlineKeyboardMarkup:
    lc, _, reg = (lang or "ru").partition("-")
    ccs = list(dict.fromkeys(([reg.upper()] if reg.upper() in STRANY else []) + list(GUESS.get(lc.lower(), GUESS["en"]))))
    b = [B(text=name(cc), callback_data=f"oc:{pid}:{cc}") for cc in ccs]
    return _kb([b[i:i + 2] for i in range(0, len(b), 2)] + [[B(text="🌍 Другая — напишу название", callback_data=f"oc:{pid}:?")],
                                                          [B(text="Не указывать", callback_data=f"oc:{pid}:-")]])


def _done(c, p: dict, uid: int) -> tuple[str, InlineKeyboardMarkup]:
    r, cc = results(c, p["id"]), my_cc(c, uid)
    v = c.execute("SELECT v FROM opros_golos WHERE opros=? AND uid=?", (p["id"], uid)).fetchone()
    strany = len([k for k in r["cc"] if k])
    lv = lvl(r["v"])
    t = (f"✅ Голос учтён: {OTVETY[v['v'] - 1]}.\n\n<b>{html.escape(p['q'])}</b>\n"
         f"Уровень доверия: {zone(lv)[0]} <b>{sg(lv)}</b> из ±100 ({zone(lv)[1]}), доверяют {pct(r['v'])}% · ответов: {r['n']}, стран: {strany}.")
    if cc and cc in r["cc"]:
        lc = lvl(r["cc"][cc])
        t += f"\n{name(cc)}: {zone(lc)[0]} {sg(lc)} (ответов: {sum(r['cc'][cc])})."
    url = f"{landing.SITE}/opros/{p['slug']}"
    rows = [[B(text="📊 Результаты и карта", web_app=WebAppInfo(url=url))],
            [B(text="📤 Позвать друзей", url=f"https://t.me/share/url?url={quote(url)}&text={quote(p['q'] + ' Проголосуй и посмотри карту доверия')}")]]
    nxt = c.execute("SELECT id FROM opros WHERE vkl=1 AND id NOT IN (SELECT opros FROM opros_golos WHERE uid=?) ORDER BY id LIMIT 1", (uid,)).fetchone()
    if nxt:
        rows.append([B(text="➡️ Следующий опрос", callback_data=f"on:{nxt['id']}")])
    rows.append([B(text=f"🌍 Страна: {name(cc) if cc else 'не указана'} — сменить", callback_data=f"oc:{p['id']}:!")])
    return t, _kb(rows)


def _by_id(c, pid: int) -> dict | None:
    r = c.execute("SELECT * FROM opros WHERE id=? AND vkl=1", (pid,)).fetchone()
    return dict(r) if r else None


@bot.message(F.chat.type == "private", F.text.regexp(LINK.pattern))
async def start_link(msg: Message):
    slug, v = LINK.match(msg.text).groups()
    uid = msg.from_user.id
    with closing(_db()) as c:
        nunu.mark_src(c, uid, f"op-{slug}"[:32] + ":bot")  # «Откуда приходят» в админке
        r = c.execute("SELECT * FROM opros WHERE slug=? AND vkl=1", (slug,)).fetchone()
        if not r:
            return await msg.answer("Этот опрос закрыт. Все опросы: " + landing.SITE + "/opros")
        p = dict(r)
        if v:
            vote(c, p["id"], uid, int(v))
            return await _after(msg, c, p, uid, msg.from_user.language_code)
        now = c.execute("SELECT v FROM opros_golos WHERE opros=? AND uid=?", (p["id"], uid)).fetchone()
    t, kb = _ask(p, now["v"] if now else 0)
    await msg.answer(t, parse_mode="HTML", reply_markup=kb)


async def _after(m: Message, c, p: dict, uid: int, lang: str | None):
    """После голоса: страну спросить один раз, потом итог."""
    if my_cc(c, uid) is None:
        return await m.answer("Голос учтён ✓\n\nИз какой ты страны? Так на карте будет видно, где доверяют больше. "
                              "Спрошу один раз, номер телефона не нужен.", reply_markup=_cc_kb(p["id"], lang))
    t, kb = _done(c, p, uid)
    await m.answer(t, parse_mode="HTML", reply_markup=kb)


@bot.callback_query(F.data.regexp(r"^(op|oc|on):"))
async def buttons(cb: CallbackQuery):
    k, pid, x = (cb.data.split(":") + [""])[:3]
    uid = cb.from_user.id
    await cb.answer()
    with closing(_db()) as c:
        p = _by_id(c, int(pid))
        if not p:
            return await cb.message.answer("Этот опрос закрыт. Все опросы: " + landing.SITE + "/opros")
        if k == "on":
            t, kb = _ask(p)
            return await cb.message.answer(t, parse_mode="HTML", reply_markup=kb)
        if k == "op":
            vote(c, p["id"], uid, int(x))
            return await _after(cb.message, c, p, uid, cb.from_user.language_code)
        if x == "!":
            return await cb.message.answer("Выбери свою страну:", reply_markup=_cc_kb(p["id"], cb.from_user.language_code))
        if x == "?":
            WAIT[uid] = p["id"]
            return await cb.message.answer("Напиши название своей страны, например: Германия")
        set_cc(c, uid, x)
        WAIT.pop(uid, None)  # выбрал кнопкой после «Какая из них?» — больше не ждём названия
        t, kb = _done(c, p, uid)
    await cb.message.answer(t, parse_mode="HTML", reply_markup=kb)


@bot.message(F.chat.type == "private", F.text, F.func(lambda m: m.from_user and m.from_user.id in WAIT and not m.text.startswith("/")))
async def typed_country(msg: Message):
    uid, found = msg.from_user.id, find(msg.text)
    if not found:
        return await msg.answer("Такую страну не нашёл. Напиши ещё раз, например: Германия, Казахстан, США")
    if len(found) > 1:
        return await msg.answer("Какая из них?", reply_markup=_kb([[B(text=name(cc), callback_data=f"oc:{WAIT[uid]}:{cc}")] for cc in found]))
    pid = WAIT.pop(uid)
    with closing(_db()) as c:
        set_cc(c, uid, found[0])
        p = _by_id(c, pid)
        if p:
            t, kb = _done(c, p, uid)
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
    """{slug, q, vkl}: новый опрос или правка вопроса/видимости по адресу."""
    from . import admin_more
    admin_more._a(req, x_admin_key)
    b = await req.json()
    slug, q = str(b.get("slug", "")).strip().lower(), str(b.get("q", "")).strip()[:200]
    if not SLUG.match(slug) or not q:
        raise HTTPException(422, "Адрес — латиницей, цифрами и дефисом (2–40 знаков), вопрос — не пустой")
    with closing(_db()) as c, c:
        c.execute("INSERT INTO opros(slug, q, vkl) VALUES(?,?,?) ON CONFLICT(slug) DO UPDATE SET q=excluded.q, vkl=excluded.vkl",
                  (slug, q, 1 if b.get("vkl", True) else 0))
    return {"ok": True}
