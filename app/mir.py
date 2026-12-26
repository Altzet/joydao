"""3D-мир поселений JoyDAO (10.12.2026): карта мира /mir, поселения и заселение.

- Поселение основывает любой, кто вошёл: точка на карте, название, местность (равнина/холмы/река → вид плана).
  Основатель сразу занимает поместье №1. На карте поселение видно бледной заявкой, ярким — с 3 занятых поместий.
- Поместье 1 га = 7–12 человек, родные или друзья — выбор хозяина: занимает свободное, зовёт своих ссылкой (подпись k), все — жители поместья.
- Название и слово («поселение», «община», «деревня», своё) меняет любой житель, видно, чья правка (26.12); слово не склоняем.
- Один человек живёт в одном поместье (ponytail: решение по умолчанию, открытый вопрос в ТЗ).
- Мосты между жителями поселения — из мостов JoyDAO (friends), крепость — число общих дел (deeds.n).
Вход — тот же, что у игры: X-Init-Data (Telegram) или «tglogin:» виджета сайта (nunu._user).
"""
import hashlib
import hmac
import html
import json
import secrets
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
SLOVO = "Поселение"  # как называется место, пока жители не выбрали своё слово
MAX_OWN = 3  # заявок на поселение от одного человека

SCHEMA = """
CREATE TABLE IF NOT EXISTS posel (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, vid TEXT NOT NULL,
    lon REAL NOT NULL, lat REAL NOT NULL, founder INTEGER NOT NULL, at TEXT DEFAULT (datetime('now')));
CREATE TABLE IF NOT EXISTS zhiteli (uid INTEGER PRIMARY KEY, posel INTEGER NOT NULL, n INTEGER NOT NULL,
    owner INTEGER NOT NULL DEFAULT 0, at TEXT DEFAULT (datetime('now')));
CREATE TABLE IF NOT EXISTS nuzhdy (id INTEGER PRIMARY KEY AUTOINCREMENT, posel INTEGER NOT NULL, by INTEGER NOT NULL,
    res TEXT NOT NULL, text TEXT NOT NULL, qty REAL NOT NULL DEFAULT 0, until TEXT, closed INTEGER NOT NULL DEFAULT 0,
    at TEXT DEFAULT (datetime('now')));
CREATE TABLE IF NOT EXISTS otkliki (nid INTEGER NOT NULL, uid INTEGER NOT NULL, kind TEXT NOT NULL, pid TEXT NOT NULL,
    at TEXT DEFAULT (datetime('now')), PRIMARY KEY (nid, uid));
CREATE TABLE IF NOT EXISTS otmetki (posel INTEGER NOT NULL, uid INTEGER NOT NULL, res TEXT NOT NULL, week TEXT NOT NULL,
    val REAL NOT NULL DEFAULT 0, note TEXT NOT NULL DEFAULT '', PRIMARY KEY (posel, uid, res, week));
CREATE TABLE IF NOT EXISTS imena (id INTEGER PRIMARY KEY AUTOINCREMENT, posel INTEGER NOT NULL, by INTEGER NOT NULL,
    name TEXT NOT NULL, slovo TEXT NOT NULL, at TEXT DEFAULT (datetime('now')));
CREATE INDEX IF NOT EXISTS imena_posel ON imena(posel, id);
"""
# табло РОЭ (10.12, решение пользователя): энергия и вода — расчёт модели по числу жителей, остальное — отметки жителей.
# ponytail: нормы модели — грубые; подставить данные счётчиков, когда поселение станет настоящим
RES = {"energy": ("⚡", "Энергия", "кВт·ч в день"), "water": ("💧", "Вода", "м³ в день"), "food": ("🥬", "Еда", "кг за неделю"),
       "sklad": ("📦", "Склад изобилия", "вещей"), "ruki": ("🤲", "Руки", "часов на неделе"), "umeniya": ("🎓", "Умения", "человек")}
MODEL = {"energy": (1200, 4.0), "water": (90, .15)}  # есть у поселения по плану; нужно на человека
FOOD_PP = 10  # кг еды на человека в неделю
OPEN_MAX = 10  # открытых нужд от одного человека"""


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


def _imya(name: str, slovo: str) -> tuple[str, str]:
    """Название и слово места — любые, лишь бы название было."""
    name, slovo = " ".join(name.split())[:40], " ".join(slovo.split())[:24]
    if not name:
        raise HTTPException(400, "Впиши название")
    return name, slovo[:1].upper() + slovo[1:] or SLOVO


def _nazvat(c: sqlite3.Connection, pid: int, uid: int, name: str, slovo: str) -> None:
    c.execute("INSERT INTO imena(posel, by, name, slovo) VALUES(?,?,?,?)", (pid, uid, name, slovo))


@router.get("/list")
def all_posel():
    """Все поселения для карты — без входа: карта открыта всем."""
    with closing(_db()) as c:
        rows = c.execute("""SELECT p.id, p.name, p.vid, p.lon, p.lat,
            COALESCE((SELECT slovo FROM imena i WHERE i.posel=p.id ORDER BY i.id DESC LIMIT 1), ?) slovo,
            (SELECT COUNT(DISTINCT n) FROM zhiteli z WHERE z.posel=p.id) taken,
            (SELECT COUNT(*) FROM zhiteli z WHERE z.posel=p.id) people FROM posel p""", (SLOVO,)).fetchall()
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
        im = c.execute("""SELECT i.slovo, i.at, COALESCE(u.name, 'Житель') by FROM imena i
            LEFT JOIN users u ON u.tg_id=i.by WHERE i.posel=? ORDER BY i.id DESC LIMIT 1""", (pid,)).fetchone()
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
    out = {"id": p["id"], "name": p["name"], "slovo": im["slovo"] if im else SLOVO, "vid": p["vid"], "lon": p["lon"], "lat": p["lat"], "plots": list(plots.values()),
           "total": PLOTS[p["vid"]], "mosty": mosty, "login": bool(me), "rod": ROD}
    if me and im:
        out["edit"] = {"by": im["by"], "at": im["at"][:10]}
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
    slovo: str = ""


@router.post("/new")
def new(body: NewIn, x_init_data: str | None = Header(default=None)):
    """Основать поселение: основатель сразу занимает поместье №1."""
    u = nunu._user(x_init_data)
    name, slovo = _imya(body.name, body.slovo)
    if body.vid not in VIDY or not (-180 <= body.lon <= 180 and -60 <= body.lat <= 85):
        raise HTTPException(400, "Нужны местность и точка на карте")
    with closing(_db()) as c, c:
        nunu._seen(c, u)
        if c.execute("SELECT COUNT(*) FROM posel WHERE founder=?", (u.id,)).fetchone()[0] >= MAX_OWN:
            raise HTTPException(400, f"У тебя уже {MAX_OWN} заявки на поселение — позови в них людей")
        if c.execute("SELECT 1 FROM zhiteli WHERE uid=?", (u.id,)).fetchone():
            raise HTTPException(400, "Ты уже живёшь в поместье. Сначала выйди из него — и основывай новое")
        pid = c.execute("INSERT INTO posel(name, vid, lon, lat, founder) VALUES(?,?,?,?,?)",
                        (name, body.vid, round(body.lon, 3), round(body.lat, 3), u.id)).lastrowid
        c.execute("INSERT INTO zhiteli(uid, posel, n, owner) VALUES(?,?,1,1)", (u.id, pid))
        _nazvat(c, pid, u.id, name, slovo)
    return {"id": pid}


class ImyaIn(BaseModel):
    name: str
    slovo: str = ""


@router.post("/p/{pid}/imya")
def rename(pid: int, body: ImyaIn, x_init_data: str | None = Header(default=None)):
    """Сменить название и слово места: любой житель, сколько угодно раз. Все прежние названия остаются в imena."""
    u = nunu._user(x_init_data)
    name, slovo = _imya(body.name, body.slovo)
    with closing(_db()) as c, c:
        _posel(c, pid)
        nunu._muted(c, u.id)
        if not c.execute("SELECT 1 FROM zhiteli WHERE uid=? AND posel=?", (u.id, pid)).fetchone():
            raise HTTPException(403, "Название меняют жители. Займи поместье — и сможешь")
        nunu._seen(c, u)
        c.execute("UPDATE posel SET name=? WHERE id=?", (name, pid))
        _nazvat(c, pid, u.id, name, slovo)
    return {"name": name, "slovo": slovo}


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


def _me(x_init_data: str | None):
    try:
        return nunu._user(x_init_data) if x_init_data else None
    except HTTPException:
        return None


def _week(c: sqlite3.Connection) -> str:
    return c.execute("SELECT strftime('%Y-%W', 'now')").fetchone()[0]


@router.get("/p/{pid}/tablo")
def tablo(pid: int, x_init_data: str | None = Header(default=None)):
    """Табло РОЭ поселения и открытые нужды. Смотреть может любой; имена — тем, кто вошёл."""
    u = _me(x_init_data)
    with closing(_db()) as c:
        _posel(c, pid)
        ids = [r[0] for r in c.execute("SELECT uid FROM zhiteli WHERE posel=?", (pid,))]
        people, wk = max(1, len(ids)), _week(c)
        mk = {r["res"]: r for r in c.execute("""SELECT res, SUM(val) v, COUNT(*) n, GROUP_CONCAT(note, ', ') notes FROM otmetki
            WHERE posel=? AND (week=? OR res='umeniya') GROUP BY res""", (pid, wk))}
        open_ = c.execute("""SELECT n.*, COALESCE(u.name, 'Житель') name,
            (SELECT COUNT(*) FROM otkliki o WHERE o.nid=n.id) otk FROM nuzhdy n LEFT JOIN users u ON u.tg_id=n.by
            WHERE n.posel=? AND n.closed=0 ORDER BY n.at DESC""", (pid,)).fetchall()
        try:
            q = ",".join("?" * len(ids)) or "NULL"
            sklad = c.execute(f"SELECT COUNT(*) FROM offers WHERE closed=0 AND owner IN ({q})", ids).fetchone()[0]
        except sqlite3.OperationalError:
            sklad = 0  # обмен ещё ни разу не открывали — таблицы нет
        mine = {r["nid"]: r["kind"] for r in c.execute("SELECT nid, kind FROM otkliki WHERE uid=?", (u.id,))} if u else {}
    need_of = lambda r: sum(n["qty"] or 1 for n in open_ if n["res"] == r)  # noqa: E731
    have = {"energy": MODEL["energy"][0], "water": MODEL["water"][0], "food": (mk.get("food") or {"v": 0})["v"] or 0,
            "sklad": sklad, "ruki": (mk.get("ruki") or {"v": 0})["v"] or 0, "umeniya": (mk.get("umeniya") or {"n": 0})["n"]}
    need = {"energy": round(people * MODEL["energy"][1]), "water": round(people * MODEL["water"][1], 1), "food": people * FOOD_PP,
            "sklad": need_of("sklad"), "ruki": need_of("ruki"), "umeniya": need_of("umeniya")}
    bars = [{"res": k, "ic": ic, "t": t, "unit": un, "have": round(have[k], 1), "need": need[k],
             "model": k in MODEL, "open": sum(1 for n in open_ if n["res"] == k)} for k, (ic, t, un) in RES.items()]
    skills = (mk.get("umeniya") or {"notes": ""})["notes"] or ""
    return {"bars": bars, "people": len(ids), "login": bool(u), "resident": bool(u and u.id in ids),
            "skills": skills if u else "",
            "needs": [{"id": n["id"], "res": n["res"], "text": n["text"], "qty": n["qty"], "until": n["until"], "otk": n["otk"],
                       "by": n["name"] if u else "", "mine": bool(u and n["by"] == u.id), "me": mine.get(n["id"])} for n in open_]}


class NeedIn(BaseModel):
    res: str
    text: str
    qty: float = 0
    until: str = ""


@router.post("/p/{pid}/need")
def new_need(pid: int, body: NeedIn, x_init_data: str | None = Header(default=None)):
    """Нужду ставит житель поселения: что нужно, сколько, к какому сроку."""
    u = nunu._user(x_init_data)
    text = " ".join(body.text.split())[:200]
    if body.res not in RES or not text or not 0 <= body.qty <= 100000:
        raise HTTPException(400, "Нужны ресурс и что именно нужно")
    with closing(_db()) as c, c:
        nunu._muted(c, u.id)
        if not c.execute("SELECT 1 FROM zhiteli WHERE uid=? AND posel=?", (u.id, pid)).fetchone():
            raise HTTPException(403, "Нужды ставят жители поселения. Займи поместье — и сможешь")
        if c.execute("SELECT COUNT(*) FROM nuzhdy WHERE by=? AND closed=0", (u.id,)).fetchone()[0] >= OPEN_MAX:
            raise HTTPException(400, f"У тебя уже {OPEN_MAX} открытых нужд — закрой сделанные")
        nid = c.execute("INSERT INTO nuzhdy(posel, by, res, text, qty, until) VALUES(?,?,?,?,?,?)",
                        (pid, u.id, body.res, text, body.qty, body.until[:10] or None)).lastrowid
    return {"id": nid}


class OtklikIn(BaseModel):
    kind: str  # do — «Возьмусь», give — «Могу дать»


@router.post("/need/{nid}/otklik")
async def otklik(nid: int, body: OtklikIn, x_init_data: str | None = Header(default=None)):
    """Откликнуться может любой, кто вошёл: житель или гость (решение пользователя 10.12).
    Отклик — это общее дело, как в обмене: у откликнувшегося оно в саду, автору — «Принимаю / Не сейчас»; сделали — мост +3."""
    u = nunu._user(x_init_data)
    if body.kind not in ("do", "give"):
        raise HTTPException(400, "Возьмусь или могу дать?")
    with closing(_db()) as c:
        nunu._muted(c, u.id)
        n = c.execute("SELECT n.*, p.name pname FROM nuzhdy n JOIN posel p ON p.id=n.posel WHERE n.id=? AND n.closed=0", (nid,)).fetchone()
        if not n or n["by"] == u.id:
            raise HTTPException(404, "Нет такой нужды")
        pid, deed = "m" + secrets.token_hex(5), f"{'Возьмусь' if body.kind == 'do' else 'Могу дать'}: «{n['text']}» — {n['pname']}"
        with c:
            if not c.execute("INSERT OR IGNORE INTO otkliki(nid, uid, kind, pid) VALUES(?,?,?,?)", (nid, u.id, body.kind, pid)).rowcount:
                return {"ok": True, "again": True}
            nunu._seen(c, u)
            author = (c.execute("SELECT name FROM users WHERE tg_id=?", (n["by"],)).fetchone() or {"name": "Житель"})["name"]
            c.execute("INSERT INTO inbox(tg_id, seed) VALUES(?, ?)",
                      (u.id, json.dumps(nunu.deed_seed(deed, pid, u.id, n["by"], author), ensure_ascii=False)))
            c.execute("INSERT INTO deed_calls(pid, by, to_id, text, seed) VALUES(?,?,?,?,?)",
                      (pid, u.id, n["by"], deed, json.dumps(nunu.deed_seed(deed, pid, u.id, u.id, u.first_name), ensure_ascii=False)))
    from . import doverie
    who = f'<a href="tg://user?id={u.id}">{html.escape(u.first_name)}</a>' + (f" (@{u.username})" if getattr(u, "username", None) else "")
    nunu._bg(nunu._notify(n["by"], f"🌱 {who} — {'возьмётся' if body.kind == 'do' else 'может дать'}: «{html.escape(n['text'])}»\n"
                                   f"Доверие: {html.escape(doverie.of(u.id))}\n\n"
                                   "Это общее дело 🤝 Примешь — оно появится в саду, когда сделаете, отметьте — ваш мост получит +3 доски.",
                          nunu.link("garden"), html=True, pic="joint", btns=[("🤝 Принимаю", f"jd:y:{pid}"), ("Не сейчас", f"jd:n:{pid}")]))
    return {"ok": True}


@router.post("/need/{nid}/close")
def close_need(nid: int, x_init_data: str | None = Header(default=None)):
    """Автор закрывает нужду: она закрыта — уходит с табло. Дела откликнувшихся остаются в саду."""
    u = nunu._user(x_init_data)
    with closing(_db()) as c, c:
        if not c.execute("UPDATE nuzhdy SET closed=1 WHERE id=? AND by=?", (nid, u.id)).rowcount:
            raise HTTPException(404, "Нет такой нужды")
    return {"ok": True}


class MarkIn(BaseModel):
    res: str  # food — собрали кг, ruki — могу часов на неделе, umeniya — что умею (note)
    val: float = 0
    note: str = ""


@router.post("/p/{pid}/mark")
def mark(pid: int, body: MarkIn, x_init_data: str | None = Header(default=None)):
    """Отметка жителя на табло: одна на ресурс в неделю (умения — одна навсегда), новая заменяет прежнюю."""
    u = nunu._user(x_init_data)
    if body.res not in ("food", "ruki", "umeniya") or not 0 <= body.val <= 10000:
        raise HTTPException(400, "Отмечаются еда, руки и умения")
    with closing(_db()) as c, c:
        if not c.execute("SELECT 1 FROM zhiteli WHERE uid=? AND posel=?", (u.id, pid)).fetchone():
            raise HTTPException(403, "Отмечают жители поселения")
        wk = "-" if body.res == "umeniya" else _week(c)
        c.execute("INSERT OR REPLACE INTO otmetki(posel, uid, res, week, val, note) VALUES(?,?,?,?,?,?)",
                  (pid, u.id, body.res, wk, body.val, " ".join(body.note.split())[:120]))
    return {"ok": True}
