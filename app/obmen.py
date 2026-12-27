"""Делимся достатком: «Отдам», «Ищу», «Умею» — вещи и услуги между участниками JoyDAO.

Вход тот же, что в игре (Telegram initData). Кто видит предложение, решает автор:
мостам (друзья), друзьям друзей или всем. Как отдаёт, решает он же: «Меняю на…», «Деньгами»
(любая валюта или криптовалюта, пишет сам, 27.12), «Часами» (банк времени) или «Дарю». Деньги через JoyDAO не проходят.
Отклик — сообщение автору от бота со ссылкой на откликнувшегося; дальше договариваются в Telegram.
"""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import html
import re
import secrets
import json
from datetime import date
from contextlib import closing
from pathlib import Path

from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, Field

from . import admin_more, config, doverie, landing, nunu

router = APIRouter()
PAGE = Path(__file__).resolve().parent.parent / "static" / "obmen.html"
KINDS, TYPES, HOWS, CIRCLES = ("give", "seek", "skill"), ("food", "thing", "service"), ("gift", "swap", "hours", "money"), ("bridge", "fof", "all")

SCHEMA = """
CREATE TABLE IF NOT EXISTS offers (id INTEGER PRIMARY KEY AUTOINCREMENT, owner INTEGER NOT NULL,
    kind TEXT NOT NULL, type TEXT NOT NULL, title TEXT NOT NULL, text TEXT NOT NULL DEFAULT '',
    place TEXT NOT NULL DEFAULT '', how TEXT NOT NULL, how_note TEXT NOT NULL DEFAULT '',
    circle TEXT NOT NULL, username TEXT NOT NULL DEFAULT '', closed INTEGER NOT NULL DEFAULT 0,
    created_at TEXT DEFAULT (datetime('now')));
CREATE TABLE IF NOT EXISTS offer_replies (offer INTEGER NOT NULL, by INTEGER NOT NULL, text TEXT NOT NULL DEFAULT '',
    created_at TEXT DEFAULT (datetime('now')), PRIMARY KEY (offer, by));
CREATE TABLE IF NOT EXISTS offer_seen (uid INTEGER NOT NULL, owner INTEGER NOT NULL, last INTEGER NOT NULL, PRIMARY KEY (uid, owner));
CREATE TABLE IF NOT EXISTS offer_who (offer INTEGER NOT NULL, uid INTEGER NOT NULL, see INTEGER NOT NULL, PRIMARY KEY (offer, uid));
CREATE TABLE IF NOT EXISTS offer_photos (id TEXT PRIMARY KEY, owner INTEGER NOT NULL, created_at TEXT DEFAULT (datetime('now')));
"""
MIGRATE = ("ALTER TABLE offers ADD COLUMN cat TEXT NOT NULL DEFAULT ''",     # раздел каталога (29.11, «Библиотека»)
           "ALTER TABLE offers ADD COLUMN photos TEXT NOT NULL DEFAULT ''",  # id фото через запятую
           "ALTER TABLE offers ADD COLUMN to_id INTEGER NOT NULL DEFAULT 0")  # паспорт друга (23.12): предложение только ему
# каталог: раздел → вид. Подписи и значки — в static/obmen.html (CAT), здесь только проверка
CATS = {"veg": "food", "fruit": "food", "honey": "food", "bake": "food", "dairy": "food", "seeds": "food",
        "tools": "thing", "garden": "thing", "home": "thing", "kids": "thing", "clothes": "thing", "books": "thing",
        "tech": "thing", "sport": "thing",
        "repair": "service", "gardenwork": "service", "teach": "service", "help": "service", "move": "service",
        "art": "service", "digital": "service", "care": "service"}
MEDIA = Path(__file__).resolve().parent.parent / "media" / "obmen"
PHOTO_ID = re.compile(r"^[0-9a-f]{16}$")
MAX_PHOTOS, PHOTOS_DAY, PHOTO_BYTES = 4, 40, 8_000_000


def _who(init_data: str | None, tg_login: str | None):
    """В Telegram — initData, на сайте — виджет «Войти через Telegram»: проверка та же, что в игре (nunu._user)."""
    return nunu._user(init_data or (nunu.SITE + tg_login if tg_login else None))


def _db():
    c = nunu._db()
    c.executescript(SCHEMA)
    for m in MIGRATE:
        try:
            c.execute(m)
        except Exception:
            pass  # колонка уже есть
    return c


def drop_photos(c, uid: int) -> None:
    """Удаление данных (nunu.forget): файлы фото человека тоже стираются."""
    for (pid,) in c.execute("SELECT id FROM offer_photos WHERE owner=?", (uid,)).fetchall():
        (MEDIA / f"{pid}.jpg").unlink(missing_ok=True)
    c.execute("DELETE FROM offer_photos WHERE owner=?", (uid,))


def _circles(c, me: int) -> tuple[set, set]:
    """Мои друзья по мостам и друзья друзей (без меня и без прямых друзей)."""
    pair = lambda r, x: r["b"] if r["a"] == x else r["a"]  # noqa: E731
    fr = {pair(r, me) for r in c.execute("SELECT a, b FROM friends WHERE a=? OR b=?", (me, me))}
    fof = set()
    for f in fr:
        fof |= {pair(r, f) for r in c.execute("SELECT a, b FROM friends WHERE a=? OR b=?", (f, f))}
    return fr, fof - fr - {me}


def _rel(owner: int, me: int, fr: set, fof: set) -> str:
    return "me" if owner == me else "bridge" if owner in fr else "fof" if owner in fof else "all"


def _see(c, uid: int) -> dict[int, int]:
    """«Базар» (27.12): кому автор открыл или скрыл предложение поимённо — для этого человека: предложение → 1/0."""
    return {r["offer"]: r["see"] for r in c.execute("SELECT offer, see FROM offer_who WHERE uid=?", (uid,))}


def _visible(o, rel: str, me: int, see: dict[int, int]) -> bool:
    """Автор выбрал круг: bridge — только мосты, fof — ещё их друзья, all — все. to_id — только этот друг.
    Выбор по именам (see, из _see того же me) главнее круга."""
    if rel != "me" and o["id"] in see:
        return bool(see[o["id"]])
    if o["to_id"]:
        return rel == "me" or o["to_id"] == me
    return rel == "me" or CIRCLES.index(rel) <= CIRCLES.index(o["circle"])


def _page_cfg(c: dict | None = None) -> str:
    c = c or admin_more.get("obmen")
    return json.dumps({k: c[k] for k in ("hows", "types", "h1", "lead")}, ensure_ascii=False).replace("</", "<\\/")


@router.get("/obmen")
def page(cfg: dict | None = None):
    """Вне Telegram — вход виджетом Telegram (домен сайта задан боту в @BotFather → /setdomain).
    cfg — черновик настроек для превью в админке."""
    return HTMLResponse(PAGE.read_text(encoding="utf-8").replace("{{PLAY}}", nunu.link("obmen"))
                        .replace("{{BOT}}", config.BOT_USERNAME)
                        .replace("{{CFG}}", _page_cfg(cfg))
                        .replace("{{HEADER}}", landing.header("/obmen")).replace("{{HEADER_CSS}}", landing.HEADER_CSS)
                        .replace("{{TG_JS}}", landing.tg_js()).replace("{{SITE}}", landing.SITE),
                        headers={"Cache-Control": "no-cache"})


def _sig(oid: int) -> str:
    """Подпись ссылки «Поделиться»: номер виден, но без подписи чужое предложение по номеру не открыть."""
    return hmac.new(config.BOT_TOKEN.encode(), f"obmen-share:{oid}".encode(), hashlib.sha256).hexdigest()[:10]


def _share(o, rel: str) -> str:
    """Своим делится автор (любой круг); предложением «Всем» — любой, кто его видит."""
    return f"{o['id']}-{_sig(o['id'])}" if rel == "me" or o["circle"] == "all" else ""


def _by_link(c, ref: str):
    oid, _, sig = ref.partition("-")
    if not oid.isdigit() or not hmac.compare_digest(sig, _sig(int(oid))):
        return None
    return c.execute("""SELECT * FROM offers WHERE id=? AND closed=0 AND to_id=0
        AND owner NOT IN (SELECT uid FROM sanctions WHERE level >= 3)""", (int(oid),)).fetchone()


def _guest(o) -> dict:
    """Что видно без входа (и чужому по ссылке): без имени, ника и места."""
    return {k: o[k] for k in ("id", "kind", "type", "cat", "title", "text", "how", "how_note", "circle", "created_at")} \
        | {"photos": [p for p in o["photos"].split(",") if p], "name": "Участник", "username": "", "place": "",
           "rel": "all", "replied": False, "replies": None, "share": _share(o, "all")}


@router.get("/obmen/o/{ref}")
def shared(ref: str):
    """Ссылка «Поделиться» (05.12): открывает страницу обмена сразу с этим предложением; превью в мессенджере —
    его название, фото и способ. По решению пользователя ссылка автора открывает предложение любому, у кого она есть."""
    with closing(_db()) as c:
        o = _by_link(c, ref)
    if not o:
        return page()
    g, e = _guest(o), html.escape
    how = {"gift": "Дарю", "swap": "Меняю" + (f" на {o['how_note']}" if o["how_note"] else ""),
           "hours": "Часами" + (f" · {o['how_note']}" if o["how_note"] else ""),
           "money": "Деньгами" + (f" · {o['how_note']}" if o["how_note"] else "")}[o["how"]]
    desc = f"{how}. {o['text']}".strip(". ")[:200]
    img = f"{landing.SITE}/obmen/img/{g['photos'][0]}.jpg" if g["photos"] else f"{landing.SITE}/img/obmen-og.png"
    body = page().body.decode()
    body = re.sub(r"<title>.*?</title>", f"<title>{e(o['title'])} — обмен в JoyDAO</title>", body, count=1)
    body = re.sub(r'<meta property="og:title" content="[^"]*">', f'<meta property="og:title" content="{e(o["title"])}">', body, count=1)
    body = re.sub(r'<meta property="og:description" content="[^"]*">', f'<meta property="og:description" content="{e(desc)}">', body, count=1)
    body = re.sub(r'<meta property="og:image" content="[^"]*">', f'<meta property="og:image" content="{img}">', body, count=1)
    body = body.replace(f'<meta property="og:url" content="{landing.SITE}/obmen">',
                        f'<meta property="og:url" content="{landing.SITE}/obmen/o/{e(ref)}">')
    body = body.replace("const OPEN=null;", "const OPEN=" + json.dumps(g | {"share": ref}, ensure_ascii=False).replace("</", "<\\/") + ";")
    return HTMLResponse(body, headers={"Cache-Control": "no-cache"})


@router.get("/obmen/api/list")
def offers(x_init_data: str | None = Header(default=None),
           x_tg_login: str | None = Header(default=None), x_src: str | None = Header(default=None)):
    if not x_init_data and not x_tg_login:
        return _guest_list()
    u = _who(x_init_data, x_tg_login)
    with closing(_db()) as c:
        nunu._seen(c, u)
        nunu.mark_src(c, u.id, x_src)
        fr, fof = _circles(c, u.id)
        see = _see(c, u.id)
        rows = c.execute("""SELECT o.*, COALESCE(n.name, 'Участник') AS name,
                EXISTS (SELECT 1 FROM offer_replies r WHERE r.offer = o.id AND r.by = ?) AS replied,
                (SELECT COUNT(*) FROM offer_replies r WHERE r.offer = o.id) AS replies
            FROM offers o LEFT JOIN users n ON n.tg_id = o.owner
            WHERE o.closed = 0 AND o.to_id = 0 AND o.owner NOT IN (SELECT uid FROM sanctions WHERE level >= 3)
            ORDER BY o.id DESC LIMIT 500""", (u.id,)).fetchall()
        out, tk, tr = [], doverie.cfg(), {}
        for o in rows:
            rel = _rel(o["owner"], u.id, fr, fof)
            if _visible(o, rel, u.id, see):
                if o["owner"] not in tr:
                    tr[o["owner"]] = doverie.public(doverie.trust(c, o["owner"], tk))
                out.append({k: o[k] for k in ("id", "kind", "type", "cat", "title", "text", "place", "how", "how_note",
                                              "circle", "username", "name", "created_at")}
                           | {"share": _share(o, rel)}
                           | {"photos": [p for p in o["photos"].split(",") if p]}
                           | {"rel": rel, "replied": bool(o["replied"]),
                              "replies": o["replies"] if rel == "me" else None, "trust": tr[o["owner"]]})
        st = c.execute("SELECT data FROM state WHERE tg_id=?", (u.id,)).fetchone()
        prefs = (json.loads(st["data"]) if st else {}).get("nunu-prefs") or {}  # тема из настроек игры, с любого устройства
        return {"me": {"id": u.id, "name": u.first_name, "bridges": len(fr)}, "offers": out,
                "prefs": {k: prefs.get(k) for k in ("theme", "acc", "fs")}}


def _guest_list() -> dict:
    """Гость (01.12, «сначала польза»): видит предложения, открытые всем, но без имени, ника и места —
    это для участников. Откликнуться и предложить своё — после входа через Telegram."""
    with closing(_db()) as c:
        rows = c.execute("""SELECT * FROM offers WHERE closed = 0 AND circle = 'all' AND to_id = 0
            AND owner NOT IN (SELECT uid FROM sanctions WHERE level >= 3) ORDER BY id DESC LIMIT 500""").fetchall()
    return {"me": None, "prefs": {}, "offers": [_guest(o) for o in rows]}


def _ours(c, me: int, fid: int) -> tuple[list, list]:
    """Паспорт друга: открытые предложения друга, которые вижу я, и мои, которые видит он."""
    rows = c.execute("""SELECT o.*, EXISTS (SELECT 1 FROM offer_replies r WHERE r.offer=o.id AND r.by=?) AS replied
        FROM offers o WHERE o.closed=0 AND o.owner IN (?, ?)
        AND o.owner NOT IN (SELECT uid FROM sanctions WHERE level >= 3) ORDER BY o.id DESC""",
                     (me, me, fid)).fetchall()
    his, my = _see(c, me), _see(c, fid)
    return ([o for o in rows if o["owner"] == fid and _visible(o, "bridge", me, his)],
            [o for o in rows if o["owner"] == me and _visible(o, "bridge", fid, my)])


def _row(o) -> dict:
    return {k: o[k] for k in ("id", "kind", "type", "cat", "title", "text", "place", "how", "how_note", "circle", "username")} \
        | {"to": o["to_id"], "photos": [p for p in o["photos"].split(",") if p]}


def _who_map(c, uid: int) -> dict[int, dict[int, int]]:
    """Мои открытые предложения: кому поимённо открыто (1) или скрыто (0)."""
    out: dict[int, dict[int, int]] = {}
    for r in c.execute("SELECT w.offer, w.uid, w.see FROM offer_who w JOIN offers o ON o.id=w.offer "
                       "WHERE o.owner=? AND o.closed=0", (uid,)):
        out.setdefault(r["offer"], {})[r["uid"]] = r["see"]
    return out


def fresh(me: int, ids) -> dict[int, dict]:
    """Для карты (nunu.world): сколько предложений друга открыто мне (n) и сколько из них я ещё не видел (new)."""
    out = {}
    with closing(_db()) as c:
        seen = {r["owner"]: r["last"] for r in c.execute("SELECT owner, last FROM offer_seen WHERE uid=?", (me,))}
        for f in ids:
            th = [o for o in _ours(c, me, f)[0] if not o["replied"]]
            out[f] = {"n": len(th), "new": sum(o["id"] > seen.get(f, 0) for o in th)}
    return out


@router.get("/obmen/api/with/{fid}")
def with_friend(fid: int, x_init_data: str | None = Header(default=None),
                x_tg_login: str | None = Header(default=None)):
    """«Обмен: ты и друг» в паспорте друга: его предложения и мои. Открыл — новые считаются увиденными."""
    u = _who(x_init_data, x_tg_login)
    with closing(_db()) as c:
        if not nunu._related(c, u.id, fid):
            raise HTTPException(404, "Друг не найден")
        theirs, mine = _ours(c, u.id, fid)
        if theirs:
            with c:
                c.execute("INSERT INTO offer_seen(uid, owner, last) VALUES(?,?,?) "
                          "ON CONFLICT(uid, owner) DO UPDATE SET last=excluded.last", (u.id, fid, theirs[0]["id"]))
        who = _who_map(c, u.id)
    cfg = admin_more.get("obmen")
    return {"theirs": [_row(o) | {"replied": bool(o["replied"])} for o in theirs],
            "mine": [_row(o) | {"who": who.get(o["id"], {})} for o in mine], "hows": cfg["hows"], "types": cfg["types"]}


@router.get("/obmen/api/mine")
def mine(x_init_data: str | None = Header(default=None), x_tg_login: str | None = Header(default=None)):
    """«Базар» на карте: все мои открытые предложения и кому из друзей каждое открыто."""
    u = _who(x_init_data, x_tg_login)
    with closing(_db()) as c:
        rows = c.execute("SELECT * FROM offers WHERE owner=? AND closed=0 ORDER BY id DESC", (u.id,)).fetchall()
        who = _who_map(c, u.id)
    cfg = admin_more.get("obmen")
    return {"mine": [_row(o) | {"who": who.get(o["id"], {})} for o in rows], "hows": cfg["hows"], "types": cfg["types"]}


class WhoIn(BaseModel):
    fid: int
    see: bool


@router.post("/obmen/api/offer/{oid}/who")
def who_sees(oid: int, body: WhoIn, x_init_data: str | None = Header(default=None),
             x_tg_login: str | None = Header(default=None)):
    """Открыть или скрыть своё предложение одному другу. Бот об этом не пишет: друг увидит его в паспорте."""
    u = _who(x_init_data, x_tg_login)
    with closing(_db()) as c:
        if not c.execute("SELECT 1 FROM offers WHERE id=? AND owner=? AND closed=0", (oid, u.id)).fetchone():
            raise HTTPException(404, "Нет такого предложения")
        if not nunu._related(c, u.id, body.fid):
            raise HTTPException(404, "Друг не найден")
        with c:
            c.execute("INSERT INTO offer_who(offer, uid, see) VALUES(?,?,?) "
                      "ON CONFLICT(offer, uid) DO UPDATE SET see=excluded.see", (oid, body.fid, int(body.see)))
    return {"ok": True}


class OfferIn(BaseModel):
    kind: str
    type: str
    title: str = Field(min_length=2, max_length=80)
    text: str = Field(default="", max_length=500)
    place: str = Field(default="", max_length=80)
    how: str
    how_note: str = Field(default="", max_length=80)
    circle: str
    cat: str = ""
    photos: list[str] = Field(default_factory=list, max_length=MAX_PHOTOS)
    to: int = 0  # только этому другу (паспорт друга); 0 — всему кругу
    hide: list[int] = Field(default_factory=list, max_length=500)  # «Базар»: новое предложение сразу скрыто от этих друзей


@router.post("/obmen/api/photo")
async def photo(req: Request, x_init_data: str | None = Header(default=None),
                x_tg_login: str | None = Header(default=None)):
    """Фото к предложению: тело запроса — картинка. Пересохраняем сами (JPEG до 1280 px):
    так пропадают метаданные (место съёмки) и в папку не попадает ничего, кроме картинки."""
    u = _who(x_init_data, x_tg_login)
    raw = await req.body()
    if not raw or len(raw) > PHOTO_BYTES:
        raise HTTPException(413, "Фото слишком большое")
    with closing(_db()) as c:
        nunu._muted(c, u.id)
        if c.execute("SELECT COUNT(*) FROM offer_photos WHERE owner=? AND created_at >= datetime('now','-1 day')",
                     (u.id,)).fetchone()[0] >= PHOTOS_DAY:
            raise HTTPException(429, "На сегодня фото достаточно, продолжим завтра")
        try:
            im = nunu.clean_jpeg(raw, 1280)
        except ValueError:
            raise HTTPException(415, "Это не похоже на фото")
        pid = secrets.token_hex(8)
        MEDIA.mkdir(parents=True, exist_ok=True)
        im.save(MEDIA / f"{pid}.jpg", "JPEG", quality=82, optimize=True)
        with c:
            c.execute("INSERT INTO offer_photos(id, owner) VALUES(?, ?)", (pid, u.id))
    return {"id": pid}


@router.get("/obmen/img/{pid}.jpg")
def photo_file(pid: str):
    """ponytail: фото открыто по ссылке — id из 16 случайных знаков не угадать; круг видимости решает список, а не файл."""
    f = MEDIA / f"{pid}.jpg"
    if not PHOTO_ID.match(pid) or not f.is_file():
        raise HTTPException(404)
    return FileResponse(f, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=2592000, immutable"})


def _check(c, u, body: "OfferIn") -> list[str]:
    """Общая проверка для нового и правки: включённые в админке виды и способы, раздел, свои фото."""
    cfg = admin_more.get("obmen")
    if body.kind not in KINDS or body.type not in cfg["types"] or body.how not in cfg["hows"] or body.circle not in CIRCLES \
            or (body.cat and CATS.get(body.cat) != body.type):
        raise HTTPException(422, "Неверный выбор")
    nunu._muted(c, u.id)
    if body.to and not nunu._related(c, u.id, body.to):
        raise HTTPException(404, "Друг не найден")
    ph = [p for p in dict.fromkeys(body.photos) if PHOTO_ID.match(p)]
    if ph and c.execute(f"SELECT COUNT(*) FROM offer_photos WHERE owner=? AND id IN ({','.join('?' * len(ph))})",
                        (u.id, *ph)).fetchone()[0] != len(ph):
        raise HTTPException(422, "Фото не найдено, добавь его ещё раз")
    return ph


def _fields(body: "OfferIn", ph: list[str]) -> tuple:
    return (body.kind, body.type, body.cat, body.title.strip(), body.text.strip(), body.place.strip(),
            body.how, body.how_note.strip() if body.how != "gift" else "",
            "bridge" if body.to else body.circle, ",".join(ph), body.to)


@router.post("/obmen/api/offer")
async def create(body: OfferIn, x_init_data: str | None = Header(default=None),
           x_tg_login: str | None = Header(default=None)):
    u = _who(x_init_data, x_tg_login)
    cfg = admin_more.get("obmen")  # лимит открытых — из админки
    with closing(_db()) as c:
        ph = _check(c, u, body)
        nunu._seen(c, u)
        if c.execute("SELECT COUNT(*) FROM offers WHERE owner=? AND closed=0", (u.id,)).fetchone()[0] >= cfg["max_open"]:
            raise HTTPException(429, f"Открыто уже {cfg['max_open']} предложений — закрой старые")
        with c:
            cur = c.execute("INSERT INTO offers(kind, type, cat, title, text, place, how, how_note, circle, photos, to_id, owner, username) "
                            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)", (*_fields(body, ph), u.id, u.username or ""))
            c.executemany("INSERT OR IGNORE INTO offer_who(offer, uid, see) VALUES(?,?,0)",
                          [(cur.lastrowid, f) for f in set(body.hide) if f != body.to and nunu._related(c, u.id, f)])
        to = _tell_bridges(c, u, body.kind, body.how, body.title.strip(), body.to, set(body.hide))
    if to:
        nunu._bg(_send_all(to, nunu.link(f"ob{u.id}")))
    return {"id": cur.lastrowid}


@router.post("/obmen/api/offer/{oid}/edit")
def edit(oid: int, body: OfferIn, x_init_data: str | None = Header(default=None),
         x_tg_login: str | None = Header(default=None)):
    """Правка своего открытого предложения: та же запись, отклики остаются при ней. Друзьям повторно не пишем."""
    u = _who(x_init_data, x_tg_login)
    with closing(_db()) as c:
        ph = _check(c, u, body)
        with c:
            # сменил «кто увидит» целиком — прежний выбор по именам больше не действует
            c.execute("DELETE FROM offer_who WHERE offer IN (SELECT id FROM offers WHERE id=? AND owner=? AND closed=0 AND to_id<>?)",
                      (oid, u.id, body.to))
            n = c.execute("UPDATE offers SET kind=?, type=?, cat=?, title=?, text=?, place=?, how=?, how_note=?, circle=?, photos=?, to_id=? "
                          "WHERE id=? AND owner=? AND closed=0", (*_fields(body, ph), oid, u.id)).rowcount
    if not n:
        raise HTTPException(404, "Нет такого предложения")
    return {"ok": True}


async def _send_all(to: list[tuple[int, str]], url: str) -> None:
    """url — обмен с автором в его паспорте (startapp=ob<id>). По одному, с паузой: лимит Telegram ~30 сообщений/с (как анонс в pause.py)."""
    for uid, text in to:
        await nunu._notify(uid, text, url, pic="exchange")
        await asyncio.sleep(0.05)


VERB = {"give": "отдаёт", "seek": "ищет", "skill": "предлагает помочь:"}
VERB_GIVE = {"swap": "меняет", "hours": "предлагает за часы", "money": "предлагает за деньги"}  # «Отдам» с обменом — это обмен, а не подарок


def _tell_bridges(c, u, kind: str, how: str, title: str, only: int = 0, hide: set = frozenset()) -> list[tuple[int, str]]:
    """Новое предложение — друзьям по мостам: обмен начинается с тех, кого знаешь.
    Не чаще раза в день от одного человека одному другу — иначе это спам, а не повод.
    only — предложение одному другу: пишем только ему и своим счётом, чтобы весть «всем» его не заглушила."""
    today, out = date.today().isoformat(), []
    fr = {only} if only else _circles(c, u.id)[0] - hide
    with c:
        for f in sorted(fr):
            if c.execute("INSERT INTO reminders VALUES(?, ?, ?) ON CONFLICT(tg_id, kind) DO UPDATE SET at=excluded.at "
                         "WHERE at < excluded.at", (f, f"{'ob1' if only else 'ob'}:{u.id}", today)).rowcount:
                out.append((f, f"🌱 {u.first_name} в «Обмене» {VERB_GIVE.get(how, VERB[kind]) if kind == 'give' else VERB[kind]} «{title}»\n\n"
                               "Вы на одном мосту. Пригодится — откликнись, договоритесь напрямую."))
    return out


class RepIn(BaseModel):
    why: str = Field(default="", max_length=40)


@router.post("/obmen/api/offer/{oid}/report")
async def report(oid: int, body: RepIn, x_init_data: str | None = Header(default=None),
                 x_tg_login: str | None = Header(default=None)):
    """⚑ на предложение: те же жалобы и ступени, что в игре (app/nunu_reports.py)."""
    from . import nunu_reports
    u = _who(x_init_data, x_tg_login)
    return await nunu_reports.submit(u.id, nunu_reports.RepIn(kind="offer", ref=str(oid), why=body.why))


@router.post("/obmen/api/offer/{oid}/close")
def close(oid: int, x_init_data: str | None = Header(default=None),
           x_tg_login: str | None = Header(default=None)):
    u = _who(x_init_data, x_tg_login)
    with closing(_db()) as c, c:
        n = c.execute("UPDATE offers SET closed=1 WHERE id=? AND owner=?", (oid, u.id)).rowcount
    if not n:
        raise HTTPException(404, "Нет такого предложения")
    return {"ok": True}


class ReplyIn(BaseModel):
    text: str = Field(default="", max_length=300)
    link: str = Field(default="", max_length=40)  # пришёл по ссылке «Поделиться» — она открывает предложение и вне круга


@router.post("/obmen/api/offer/{oid}/reply")
async def reply(oid: int, body: ReplyIn, x_init_data: str | None = Header(default=None),
           x_tg_login: str | None = Header(default=None)):
    """Отклик: один на человека и предложение. Обмен — это общее дело: у откликнувшегося оно сразу в саду,
    автору приходит приглашение с «Принимаю / Не сейчас» (как в nunu.plan_deed); приняли и отметили — мост +3 доски."""
    u = _who(x_init_data, x_tg_login)
    with closing(_db()) as c:
        nunu._muted(c, u.id)
        o = c.execute("SELECT * FROM offers WHERE id=? AND closed=0", (oid,)).fetchone()
        fr, fof = _circles(c, u.id)
        if o and nunu._related(c, u.id, o["owner"]):
            fr = fr | {o["owner"]}  # играли вместе — тоже друг на карте, даже без записи о мосте
        if not o or o["owner"] == u.id or not (_visible(o, _rel(o["owner"], u.id, fr, fof), u.id, _see(c, u.id))
                                                 or body.link.startswith(f"{oid}-") and _by_link(c, body.link)):
            raise HTTPException(404, "Нет такого предложения")
        with c:
            if not c.execute("INSERT OR IGNORE INTO offer_replies(offer, by, text) VALUES(?,?,?)",
                             (oid, u.id, body.text.strip())).rowcount:
                return {"ok": True, "again": True}
            owner = (c.execute("SELECT name FROM users WHERE tg_id=?", (o["owner"],)).fetchone() or {"name": "Участник"})["name"]
            pid, deed = "o" + secrets.token_hex(5), f"Обмен: «{o['title']}»"
            c.execute("INSERT INTO inbox(tg_id, seed) VALUES(?, ?)",
                      (u.id, json.dumps(nunu.deed_seed(deed, pid, u.id, o["owner"], owner), ensure_ascii=False)))
            c.execute("INSERT INTO deed_calls(pid, by, to_id, text, seed) VALUES(?,?,?,?,?)",
                      (pid, u.id, o["owner"], deed,
                       json.dumps(nunu.deed_seed(deed, pid, u.id, u.id, u.first_name), ensure_ascii=False)))
    who = f'<a href="tg://user?id={u.id}">{html.escape(u.first_name)}</a>' + (f" (@{u.username})" if u.username else "")
    note = f"\n«{html.escape(body.text.strip())}»" if body.text.strip() else ""
    nunu._bg(nunu._notify(o["owner"], f"🌱 {who} откликается на твоё «{html.escape(o['title'])}»{note}\n"
                                      f"Доверие: {html.escape(doverie.of(u.id))}\n\n"
                                      "Это общее дело 🤝 Примешь — оно появится в саду, когда сделаете, отметьте — "
                                      "ваш мост получит +3 доски. Договоритесь напрямую: напиши в ответ.",
                          nunu.link(f"ob{u.id}"), html=True, pic="exchange",
                          btns=[("🤝 Принимаю", f"jd:y:{pid}"), ("Не сейчас", f"jd:n:{pid}")]))
    return {"ok": True}
