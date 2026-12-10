"""3D-мир поселений JoyDAO (10.12.2026): карта мира /mir, поселения и заселение.

- Поселение основывает любой, кто вошёл: точка на карте, название, местность (равнина/холмы/река → вид плана).
  Основатель сразу занимает поместье №1. На карте поселение видно бледной заявкой, ярким — с 3 занятых поместий.
- Поместье 1 га = 7–12 человек, родные или друзья — выбор хозяина: занимает свободное, зовёт своих ссылкой (подпись k), все — жители поместья.
- Один человек живёт в одном поместье (ponytail: решение по умолчанию, открытый вопрос в ТЗ).
- Мосты между жителями поселения — из мостов JoyDAO (friends), крепость — число общих дел (deeds.n).
Вход — тот же, что у игры: X-Init-Data (Telegram) или «tglogin:» виджета сайта (nunu._user).
"""
import hashlib
import hmac
import sqlite3
from contextlib import closing

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel

from . import config, nunu

router = APIRouter(prefix="/mir/api")
VIDY = ("ravnina", "holmy", "reka")
PLOTS = {"ravnina": 24, "holmy": 25, "reka": 24}  # столько поместий в плане вида (static/poselenie.html, L.plots)
BRIGHT = 3  # с стольких занятых поместий поселение на карте яркое
ROD = 12  # людей в одном поместье
MAX_OWN = 3  # заявок на поселение от одного человека

SCHEMA = """
CREATE TABLE IF NOT EXISTS posel (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, vid TEXT NOT NULL,
    lon REAL NOT NULL, lat REAL NOT NULL, founder INTEGER NOT NULL, at TEXT DEFAULT (datetime('now')));
CREATE TABLE IF NOT EXISTS zhiteli (uid INTEGER PRIMARY KEY, posel INTEGER NOT NULL, n INTEGER NOT NULL,
    owner INTEGER NOT NULL DEFAULT 0, at TEXT DEFAULT (datetime('now')));
"""


def _db() -> sqlite3.Connection:
    c = nunu._db()
    c.executescript(SCHEMA)
    return c


def key(p: int, n: int, owner: int) -> str:
    """Подпись ссылки «позвать в род»: без неё в чужое поместье не войти."""
    return hmac.new(config.BOT_TOKEN.encode(), f"rod:{p}:{n}:{owner}".encode(), hashlib.sha256).hexdigest()[:12]


def _posel(c: sqlite3.Connection, pid: int) -> sqlite3.Row:
    r = c.execute("SELECT * FROM posel WHERE id=?", (pid,)).fetchone()
    if not r:
        raise HTTPException(404, "Такого поселения нет")
    return r


@router.get("/list")
def all_posel():
    """Все поселения для карты — без входа: карта открыта всем."""
    with closing(_db()) as c:
        rows = c.execute("""SELECT p.id, p.name, p.vid, p.lon, p.lat,
            (SELECT COUNT(DISTINCT n) FROM zhiteli z WHERE z.posel=p.id) taken,
            (SELECT COUNT(*) FROM zhiteli z WHERE z.posel=p.id) people FROM posel p""").fetchall()
    return [{**dict(r), "plots": PLOTS[r["vid"]], "bright": r["taken"] >= BRIGHT} for r in rows]


@router.get("/p/{pid}")
def one(pid: int, x_init_data: str | None = Header(default=None)):
    """Поселение: поместья с жителями и мосты между ними. Имена видны только тем, кто вошёл."""
    me = None
    if x_init_data:
        try:
            me = nunu._user(x_init_data).id
        except HTTPException:
            pass
    with closing(_db()) as c:
        p = _posel(c, pid)
        z = c.execute("""SELECT z.uid, z.n, z.owner, COALESCE(u.name, 'Житель') name FROM zhiteli z
            LEFT JOIN users u ON u.tg_id=z.uid WHERE z.posel=? ORDER BY z.owner DESC, z.at""", (pid,)).fetchall()
        home = {r["uid"]: r["n"] for r in z}
        mosty = []
        if me and home:
            q = ",".join("?" * len(home))
            for f in c.execute(f"""SELECT f.a, f.b, COALESCE(d.n, 0) n FROM friends f LEFT JOIN deeds d ON d.a=f.a AND d.b=f.b
                    WHERE f.a IN ({q}) AND f.b IN ({q})""", [*home, *home]).fetchall():
                if home[f["a"]] != home[f["b"]]:
                    mosty.append({"a": home[f["a"]], "b": home[f["b"]], "n": f["n"]})
        mine = c.execute("SELECT posel, n, owner FROM zhiteli WHERE uid=?", (me,)).fetchone() if me else None
    plots: dict[int, dict] = {}
    for r in z:
        d = plots.setdefault(r["n"], {"n": r["n"], "people": 0, "names": []})
        d["people"] += 1
        if me:
            d["names"].append(r["name"])
            if r["owner"]:
                d["owner"] = r["name"]
    out = {"id": p["id"], "name": p["name"], "vid": p["vid"], "lon": p["lon"], "lat": p["lat"], "plots": list(plots.values()),
           "total": PLOTS[p["vid"]], "mosty": mosty, "login": bool(me), "rod": ROD}
    if mine:
        out["mine"] = dict(mine)
        if mine["posel"] == pid and mine["owner"]:
            out["mine"]["k"] = key(pid, mine["n"], me)
    return out


class NewIn(BaseModel):
    name: str
    vid: str
    lon: float
    lat: float


@router.post("/new")
def new(body: NewIn, x_init_data: str | None = Header(default=None)):
    """Основать поселение: основатель сразу занимает поместье №1."""
    u = nunu._user(x_init_data)
    name = " ".join(body.name.split())[:40]
    if not name or body.vid not in VIDY or not (-180 <= body.lon <= 180 and -60 <= body.lat <= 85):
        raise HTTPException(400, "Нужны название, местность и точка на карте")
    with closing(_db()) as c, c:
        nunu._seen(c, u)
        if c.execute("SELECT COUNT(*) FROM posel WHERE founder=?", (u.id,)).fetchone()[0] >= MAX_OWN:
            raise HTTPException(400, f"У тебя уже {MAX_OWN} заявки на поселение — позови в них людей")
        if c.execute("SELECT 1 FROM zhiteli WHERE uid=?", (u.id,)).fetchone():
            raise HTTPException(400, "Ты уже живёшь в поместье. Сначала выйди из него — и основывай новое")
        pid = c.execute("INSERT INTO posel(name, vid, lon, lat, founder) VALUES(?,?,?,?,?)",
                        (name, body.vid, round(body.lon, 3), round(body.lat, 3), u.id)).lastrowid
        c.execute("INSERT INTO zhiteli(uid, posel, n, owner) VALUES(?,?,1,1)", (u.id, pid))
    return {"id": pid}


class TakeIn(BaseModel):
    n: int
    k: str = ""  # подпись приглашения в род; без неё — занять свободное поместье


@router.post("/p/{pid}/take")
def take(pid: int, body: TakeIn, x_init_data: str | None = Header(default=None)):
    """Занять свободное поместье или войти в род по ссылке хозяина."""
    u = nunu._user(x_init_data)
    with closing(_db()) as c, c:
        p = _posel(c, pid)
        if not 1 <= body.n <= PLOTS[p["vid"]]:
            raise HTTPException(400, "Такого поместья нет")
        nunu._seen(c, u)
        if c.execute("SELECT 1 FROM zhiteli WHERE uid=?", (u.id,)).fetchone():
            raise HTTPException(400, "Ты уже живёшь в поместье. Сначала выйди из него")
        owner = c.execute("SELECT uid FROM zhiteli WHERE posel=? AND n=? AND owner=1", (pid, body.n)).fetchone()
        if owner:
            if not hmac.compare_digest(body.k, key(pid, body.n, owner["uid"])):
                raise HTTPException(403, "Это поместье занято. Войти в него можно по приглашению хозяина")
            if c.execute("SELECT COUNT(*) FROM zhiteli WHERE posel=? AND n=?", (pid, body.n)).fetchone()[0] >= ROD:
                raise HTTPException(400, f"В поместье уже {ROD} человек")
        c.execute("INSERT INTO zhiteli(uid, posel, n, owner) VALUES(?,?,?,?)", (u.id, pid, body.n, 0 if owner else 1))
    return {"ok": True}


@router.post("/leave")
def leave(x_init_data: str | None = Header(default=None)):
    """Выйти из поместья. Ушёл хозяин — хозяином становится тот из рода, кто пришёл раньше."""
    u = nunu._user(x_init_data)
    with closing(_db()) as c, c:
        r = c.execute("SELECT posel, n, owner FROM zhiteli WHERE uid=?", (u.id,)).fetchone()
        if not r:
            return {"ok": True}
        c.execute("DELETE FROM zhiteli WHERE uid=?", (u.id,))
        if r["owner"]:
            c.execute("""UPDATE zhiteli SET owner=1 WHERE uid=(SELECT uid FROM zhiteli WHERE posel=? AND n=? ORDER BY at LIMIT 1)""",
                      (r["posel"], r["n"]))
    return {"ok": True}
