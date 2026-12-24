"""Море на главной (24.12): гость без входа вылавливает настоящую бутылку, понимает её автора, пишет свою записку,
а в Telegram всё это становится его первой партией, бутылкой и островом. Страница — static/more/."""
from __future__ import annotations

import gzip
import json
import secrets
import sqlite3
from contextlib import closing
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel

from . import admin_more, config, landing, nunu, nunu_admin

DIR = Path(__file__).resolve().parent.parent / "static" / "more"
FILES = {"three.js": "text/javascript", "sea.js": "text/javascript", "dusk.jpg": "image/jpeg", "dawn.jpg": "image/jpeg"}
CATCH = 5  # столько бутылок плавает сразу
OWN_N = 3  # вопросов в записке гостя
KEEP_DAYS = 30  # столько записка гостя ждёт входа в Telegram
SAVE_HOUR = 600  # ponytail: общий предел записок гостей в час, защита базы; по людям не считаем — адресов не храним
V0, TV = 1679616, 1000  # те же числа, что в static/nunu.html (pick)
router = APIRouter()


def on() -> bool:
    return bool(admin_more.get("more")["on"])


def _c() -> sqlite3.Connection:
    c = nunu._db()
    # кто такой гость, не знаем и не записываем; после входа в Telegram ответы из этой таблицы стираются
    c.execute("""CREATE TABLE IF NOT EXISTS guest_notes (token TEXT PRIMARY KEY, data TEXT NOT NULL,
                 created_at TEXT DEFAULT (datetime('now')))""")
    return c


# ---------- вопросы бутылки: тот же выбор, что делает pick(seed, 9, n) в static/nunu.html ----------
def _shuffle(seed: int, n: int) -> list[int]:
    """sh(n) из nunu.html: mulberry32 и тасование Фишера — Йетса, число в число."""
    a = seed & 0xFFFFFFFF or 1

    def rnd() -> float:
        nonlocal a
        a = (a + 0x6D2B79F5) & 0xFFFFFFFF
        t = ((a ^ a >> 15) * (1 | a)) & 0xFFFFFFFF
        t = ((t + ((t ^ t >> 7) * (61 | t) & 0xFFFFFFFF)) & 0xFFFFFFFF) ^ t
        return (t ^ t >> 14) / 4294967296
    ix = list(range(n))
    for k in range(n - 1, 0, -1):
        j = int(rnd() * (k + 1))
        ix[k], ix[j] = ix[j], ix[k]
    return ix


def questions(seed: int, n: int) -> list[list]:
    """[[вопрос, [ответы]], …] — карточки разминки этой бутылки."""
    cfg = nunu_admin.cfg() or {}
    base = nunu_admin.base()["C0"]
    bank = cfg["C0"] if len(cfg.get("C0") or []) >= len(base) else base
    decks = cfg.get("decks") or {}
    deck = (decks.get(str(seed // V0 % TV)) or {}).get("C0") or list(range(len(base)))
    return [[bank[deck[j]][0], bank[deck[j]][1]] for j in _shuffle(seed, len(deck))[:n]]


def _seed() -> int:
    decks = (nunu_admin.cfg() or {}).get("decks") or {}
    return max([1, *map(int, decks)]) * V0 + secrets.randbelow(V0)


@router.get("/more/bottles")
def bottles():
    """Что плавает в море: настоящие бутылки людей из JoyDAO — имя, вопросы и ответы, без номера человека.
    Короткие и редко выловленные — раньше. blank — вопросы для своей записки, когда чужих бутылок не хватило."""
    with closing(_c()) as c:
        rows = c.execute("""SELECT g.id, g.name, g.seed, g.s FROM games g
            LEFT JOIN sanctions x ON x.uid = g.owner
            WHERE g.bottle = 1 AND g.reported IS NULL AND g.lv = 9 AND COALESCE(x.level, 0) < 2
              AND (SELECT COUNT(*) FROM plays p WHERE p.game_id = g.id) < ?
            ORDER BY json_array_length(g.s) > 5, RANDOM() LIMIT 40""", (nunu.BOTTLE_CATCHES,)).fetchall()
    out = []
    for r in rows:
        s = [a if a in (0, 1) else None for a in json.loads(r["s"])]  # «Проехали» — вопрос не задаём
        q = questions(r["seed"], len(s))
        if len(q) == len(s) and any(a is not None for a in s) and r["name"] not in {b["name"] for b in out}:
            out.append({"id": r["id"], "name": r["name"], "seed": r["seed"], "q": [[*x, a] for x, a in zip(q, s)]})
        if len(out) == CATCH:
            break
    seed = _seed()
    return {"bottles": out, "blank": {"seed": seed, "q": questions(seed, OWN_N)}}


class NoteIn(BaseModel):
    gid: str | None = None  # чью бутылку понимал
    g: list[int] = []  # что ответил за автора; 6 — «Проехали»
    seed: int  # вопросы своей записки
    s: list[int]  # свои ответы
    src: str = ""  # метка источника, откуда пришёл на сайт


@router.post("/more/note")
def save(body: NoteIn):
    """Гость бросил бутылку. Поплывёт она, когда человек откроет ссылку в Telegram: до этого не знаем, кому писать ответ."""
    if len(body.s) != OWN_N or any(x not in (0, 1) for x in body.s) or not 0 <= body.seed < V0 * TV \
            or len(body.g) > nunu.N or any(x not in (0, 1, nunu.PASS) for x in body.g) \
            or body.gid and not (len(body.gid) == 8 and body.gid.isalnum()):
        raise HTTPException(422, "Записка не читается")
    src = body.src.lower()
    d = {"gid": body.gid, "g": body.g, "seed": body.seed, "s": body.s, "src": src if nunu.SRC_RE.match(src) else ""}
    token = "sea" + secrets.token_hex(8)
    with closing(_c()) as c, c:
        c.execute("DELETE FROM guest_notes WHERE created_at < datetime('now', ?)", (f"-{KEEP_DAYS} day",))
        if c.execute("SELECT COUNT(*) FROM guest_notes WHERE created_at > datetime('now', '-1 hour')").fetchone()[0] >= SAVE_HOUR:
            raise HTTPException(429, "Сейчас в море тесно, попробуй чуть позже")
        c.execute("INSERT INTO guest_notes(token, data) VALUES(?, ?)", (token, json.dumps(d)))
    return {"link": nunu.link(token), "token": token}


@router.post("/nunu/api/sea/{token}")
async def claim(token: str, x_init_data: str | None = Header(default=None)):
    """Открыл ссылку в Telegram: ответ уходит автору бутылки, своя бутылка — в море. Второй раз по той же ссылке — ничего."""
    u = nunu._user(x_init_data)
    with closing(_c()) as c, c:
        r = c.execute("SELECT data FROM guest_notes WHERE token = ? AND data != ''", (token,)).fetchone()
        if not r or not c.execute("UPDATE guest_notes SET data = '' WHERE token = ? AND data != ''", (token,)).rowcount:
            return {"new": False}
        d = json.loads(r["data"])
        if d["src"]:  # приложение уже записало «direct»: человек пришёл с сайта, его метка — там
            c.execute("UPDATE sources SET src = ?, door = 'more' WHERE tg_id = ? AND src = 'direct'", (d["src"], u.id))
        g = d["gid"] and c.execute("""SELECT id, name, owner FROM games WHERE id = ? AND bottle = 1 AND reported IS NULL
            AND NOT EXISTS (SELECT 1 FROM plays p WHERE p.game_id = games.id AND p.player = ?)""", (d["gid"], u.id)).fetchone()
    out = {"new": True, "gid": None, "name": None, "own": False}
    if g and g["owner"] != u.id:
        try:
            await nunu.play(g["id"], nunu.PlayIn(name=u.first_name, g=d["g"]), x_init_data)
            out |= {"gid": g["id"], "name": g["name"]}
        except HTTPException:
            pass  # бутылку успели убрать — своя записка всё равно плывёт
    try:
        await nunu.new_game(nunu.GameIn(name=u.first_name, seed=d["seed"], mode="hero", s=d["s"], bottle=True, lv=9), x_init_data)
        out["own"] = True
    except HTTPException:
        pass  # сегодня партий уже много
    return out


# ---------- страница и её файлы ----------
def _v(name: str) -> str:
    return str(int((DIR / name).stat().st_mtime))


@lru_cache(maxsize=8)
def _gz(name: str, v: str) -> bytes:
    return gzip.compress((DIR / name).read_bytes(), 9, mtime=0)


@router.get("/more/{name}")
def file(name: str, request: Request):
    """Файлы моря. Скрипты отдаём сжатыми: на слабом интернете это в четыре раза быстрее. Адрес с версией — кэш на месяц."""
    if name not in FILES:
        raise HTTPException(404)
    h = {"Cache-Control": "public, max-age=2592000", "Vary": "Accept-Encoding"}
    if name.endswith(".js"):
        if name == "sea.js":  # внутри — адрес three.js, ему тоже нужна версия
            body = (DIR / name).read_text(encoding="utf-8").replace("'./three.js'", f"'./three.js?v={_v('three.js')}'", 1).encode()
            return Response(body, media_type=FILES[name], headers=h)
        if "gzip" in request.headers.get("accept-encoding", ""):
            return Response(_gz(name, _v(name)), media_type=FILES[name], headers=h | {"Content-Encoding": "gzip"})
    return Response((DIR / name).read_bytes(), media_type=FILES[name], headers=h)


def page() -> HTMLResponse:
    s = (DIR / "index.html").read_text(encoding="utf-8")
    files = [[f"/more/{n}?v={_v(n)}", (DIR / n).stat().st_size] for n in FILES]
    links = "".join(f'<li><a href="{u}">{t}</a></li>'
                    for u, t in (*landing.menu(), ("/rules", "Правила"), ("/obmen", "Обмен"), ("/o-joydao", "Подробно о JoyDAO")) if u not in ("/", "/ot-avtora"))
    for k, v in (("%BOTID%", config.BOT_TOKEN.split(":")[0]), ("<!--HEAD-->", landing.seo_head(nunu_admin.live_lp() | {"off": ["faq"]})), ("<!--LINKS-->", links),
                 ("<!--TG-->", landing.tg_js()), ("%FILES%", json.dumps(files)),
                 ("%BOT%", f"https://t.me/{config.BOT_USERNAME}/{config.NUNU_APP}")):
        s = s.replace(k, v)
    return HTMLResponse(s, headers={"Cache-Control": "no-cache"})
