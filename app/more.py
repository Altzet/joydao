"""Море на главной (24.12): гость вылавливает бутылку, проходит тест входа (app/vhod.py) и бросает свою записку,
а после входа через Telegram она становится его бутылкой и островом. Страница — static/more/."""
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

from . import admin_more, config, landing, nunu, nunu_admin, vhod

DIR = Path(__file__).resolve().parent.parent / "static" / "more"
FILES = {"three.js": "text/javascript", "sea.js": "text/javascript", "dusk.jpg": "image/jpeg", "dawn.jpg": "image/jpeg"}
OWN_N = 3  # вопросов в записке гостя
KEEP_DAYS = 30  # столько записка гостя ждёт входа в Telegram
SAVE_HOUR = 600  # ponytail: общий предел записок гостей в час, защита базы; по людям не считаем — адресов не храним
router = APIRouter()


def on() -> bool:
    return bool(admin_more.get("more")["on"])


def _c() -> sqlite3.Connection:
    c = nunu._db()
    # кто такой гость, не знаем и не записываем; после входа в Telegram ответы из этой таблицы стираются
    c.execute("""CREATE TABLE IF NOT EXISTS guest_notes (token TEXT PRIMARY KEY, data TEXT NOT NULL,
                 created_at TEXT DEFAULT (datetime('now')))""")
    return c


class NoteIn(BaseModel):
    t: str  # пропуск: выдаётся тому, кто прошёл тест (app/vhod.py)
    s: list[int]  # ответы о себе
    src: str = ""  # метка источника, откуда пришёл на сайт


@router.post("/more/note")
def save(body: NoteIn):
    """Гость прошёл тест и бросил бутылку. Поплывёт она, когда человек войдёт: до этого не знаем, кому писать ответ."""
    if len(body.s) != OWN_N or any(x not in (0, 1) for x in body.s):
        raise HTTPException(422, "Записка не читается")
    src = body.src.lower()
    d = {"seed": vhod.note_seed(body.t, body.s), "s": body.s, "src": src if nunu.SRC_RE.match(src) else ""}
    token = "sea" + secrets.token_hex(8)
    with closing(_c()) as c, c:
        c.execute("DELETE FROM guest_notes WHERE created_at < datetime('now', ?)", (f"-{KEEP_DAYS} day",))
        if c.execute("SELECT COUNT(*) FROM guest_notes WHERE created_at > datetime('now', '-1 hour')").fetchone()[0] >= SAVE_HOUR:
            raise HTTPException(429, "Сейчас в море тесно, попробуй чуть позже")
        c.execute("INSERT INTO guest_notes(token, data) VALUES(?, ?)", (token, json.dumps(d)))
    return {"link": nunu.link(token), "token": token}


@router.post("/nunu/api/sea/{token}")
async def claim(token: str, x_init_data: str | None = Header(default=None)):
    """Вошёл с запиской: теперь он участник, своя бутылка — в море. Второй раз по той же ссылке — ничего.
    gid и g бывают только в записках до 25.12: тогда гость ещё понимал чужую бутылку, а теста не было."""
    u = nunu._user(x_init_data)
    with closing(_c()) as c, c:
        r = c.execute("SELECT data FROM guest_notes WHERE token = ? AND data != ''", (token,)).fetchone()
        if not r or not c.execute("UPDATE guest_notes SET data = '' WHERE token = ? AND data != ''", (token,)).rowcount:
            return {"new": False}
        d = json.loads(r["data"])
        if d["src"]:  # приложение уже записало «direct»: человек пришёл с сайта, его метка — там
            c.execute("UPDATE sources SET src = ?, door = 'more' WHERE tg_id = ? AND src = 'direct'", (d["src"], u.id))
        vhod.admit(c, u.id, "note" if "gid" in d else "test")
        g = d.get("gid") and c.execute("""SELECT id, name, owner FROM games WHERE id = ? AND bottle = 1 AND reported IS NULL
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
                    for u, t in (*landing.menu(), ("/rules", "Правила"), ("/predlozheniya", "Предложения"), ("/kak-sprosit", "Как спросить"), ("/obmen", "Обмен"), ("/o-joydao", "Подробно о JoyDAO")) if u not in ("/", "/ot-avtora")) \
        + '<li><a data-ru href="/kak-sozdat-soobshchestvo">Как создать сообщество</a></li><li><a data-ru href="/kak-naiti-ekoposelenie">Как найти экопоселение</a></li>' \
        + '<li><a data-ru href="/kak-naiti-druzei">Как найти друзей</a></li><li><a data-ru href="/komu-mozhno-doveryat">Кому можно доверять</a></li>'  # статьи только на русском: на /uk/ и /en/ ссылки убирает i18n_web
    for k, v in (("%BOTID%", config.BOT_TOKEN.split(":")[0]), ("<!--HEAD-->", landing.seo_head(nunu_admin.live_lp() | {"off": ["faq"]})), ("<!--LINKS-->", links),
                 ("<!--TG-->", landing.tg_js()), ("%FILES%", json.dumps(files)),
                 ("%BOT%", f"https://t.me/{config.BOT_USERNAME}/{config.NUNU_APP}")):
        s = s.replace(k, v)
    return HTMLResponse(s, headers={"Cache-Control": "no-cache"})
