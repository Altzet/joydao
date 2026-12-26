"""Предложения сообщества (26.12.2026): страница /predlozheniya, список предложений и ответы на них.

- Предложить и ответить может участник JoyDAO (вход — как у обмена и мира, app/vhod.py закрывает POST новичкам).
- Ответ один на человека: «Поддержу», «Дополню» или «Есть сомнение» (два последних — со словами), его можно поменять.
- Путь: идея → обсуждаем → консилиум → проба → работает / отложено. Голоса не считаем: дальше по пути предложение ведёт
  хозяин площадки (uid из админки «Рассылка» → «мой id» или ADMIN_CHAT_ID), и к решению пишет причину.
- Тексты видят все, имена — только те, кто вошёл.
"""
import sqlite3
from contextlib import closing
from pathlib import Path

from fastapi import APIRouter, Header, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from . import admin_more, config, landing, nunu, vhod

router = APIRouter()
PATH = "/predlozheniya"
STATUS = ("idea", "talk", "council", "trial", "works", "later")
OPEN = ("idea", "talk", "council", "trial")
KINDS = ("yes", "add", "doubt")
MAX_OPEN = 3  # открытых предложений от одного человека

SCHEMA = """
CREATE TABLE IF NOT EXISTS predl (id INTEGER PRIMARY KEY AUTOINCREMENT, by INTEGER NOT NULL, title TEXT NOT NULL, who TEXT NOT NULL,
    first TEXT NOT NULL DEFAULT '', sign TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'idea', note TEXT NOT NULL DEFAULT '',
    at TEXT DEFAULT (datetime('now')));
CREATE TABLE IF NOT EXISTS predl_ans (pid INTEGER NOT NULL, uid INTEGER NOT NULL, kind TEXT NOT NULL, text TEXT NOT NULL DEFAULT '',
    at TEXT DEFAULT (datetime('now')), PRIMARY KEY (pid, uid));
"""
# первые предложения — автора площадки (by=0); записываются один раз, когда таблица пуста
SEED = (
    ("Кнопка «Нужна помощь»", "Тому, кому нужны руки или совет: попросил один раз, и просьбу увидели друзья на карте.", "", "", "works"),
    ("Свой участок в общем мире", "Жителям поселений: нарисовал дом и сад в редакторе, и они выросли на твоём поместье в 3D.",
     "Показать план одного участка в одном поселении.", "Соседи по поселению заходят друг к другу в гости.", "idea"),
    ("Дом для сообщества в Telegram", "Друзьям, которые хотят жить дружнее: комнаты для общих дел и бот-администратор. План дома выше на этой странице.",
     "Один дом для 5–7 друзей на месяц.", "За месяц прошло хотя бы три общих дела, и люди хотят остаться.", "talk"))


def _db() -> sqlite3.Connection:
    c = nunu._db()
    c.executescript(SCHEMA)
    with c:
        if not c.execute("SELECT 1 FROM sqlite_sequence WHERE name='predl'").fetchone():
            c.executemany("INSERT INTO predl(by, title, who, first, sign, status) VALUES(0,?,?,?,?,?)", SEED)
    return c


def _boss(uid: int | None) -> bool:
    return bool(uid) and str(uid) in (str(admin_more.get("me")["uid"]), str(config.ADMIN_CHAT_ID))


def _one(s: str, n: int) -> str:
    return " ".join(s.split())[:n]


def _get(c: sqlite3.Connection, pid: int) -> sqlite3.Row:
    r = c.execute("SELECT * FROM predl WHERE id=?", (pid,)).fetchone()
    if not r:
        raise HTTPException(404, "Такого предложения нет")
    return r


@router.get(PATH + "/api/list")
def all_(x_init_data: str | None = Header(default=None)):
    me = None
    if x_init_data:
        try:
            me = nunu._user(x_init_data).id
        except HTTPException:
            pass
    with closing(_db()) as c:
        rows = c.execute("SELECT p.*, u.name FROM predl p LEFT JOIN users u ON u.tg_id=p.by ORDER BY p.id DESC").fetchall()
        ans = c.execute("SELECT a.*, u.name FROM predl_ans a LEFT JOIN users u ON u.tg_id=a.uid ORDER BY a.at, a.rowid").fetchall()
        own = bool(me) and (not vhod.on() or vhod.member(c, me))  # имена — только принятым в JoyDAO
    out = []
    for r in rows:
        mine = [a for a in ans if a["pid"] == r["id"]]
        out.append({**{k: r[k] for k in ("id", "title", "who", "first", "sign", "status", "note")}, "at": r["at"][:10],
                    "seed": not r["by"], "name": (r["name"] or "Участник") if own and r["by"] else "", "own": bool(me) and r["by"] == me,
                    "n": {k: sum(a["kind"] == k for a in mine) for k in KINDS},
                    "me": next((a["kind"] for a in mine if a["uid"] == me), ""),
                    # номер автора ответа нужен только жалобе — и только участнику
                    "words": [{"kind": a["kind"], "text": a["text"], "name": (a["name"] or "Участник") if own else "", "own": a["uid"] == me}
                              | ({"uid": a["uid"]} if own else {}) for a in mine if a["text"]]})
    return {"login": bool(me), "boss": _boss(me), "list": out}


class NewIn(BaseModel):
    title: str
    who: str
    first: str = ""
    sign: str = ""


@router.post(PATH + "/api/new")
async def new(body: NewIn, x_init_data: str | None = Header(default=None)):
    u = nunu._user(x_init_data)
    v = (_one(body.title, 80), _one(body.who, 300), _one(body.first, 300), _one(body.sign, 200))
    if not v[0] or not v[1]:
        raise HTTPException(400, "Впиши название и кому станет лучше")
    with closing(_db()) as c, c:
        nunu._muted(c, u.id)
        nunu._seen(c, u)
        n = c.execute("SELECT COUNT(*) FROM predl WHERE by=? AND status IN (?,?,?,?)", (u.id, *OPEN)).fetchone()[0]
        if n >= MAX_OPEN:
            raise HTTPException(400, f"У тебя уже {MAX_OPEN} открытых предложения. Убери одно, и сможешь добавить новое")
        pid = c.execute("INSERT INTO predl(by, title, who, first, sign) VALUES(?,?,?,?,?)", (u.id, *v)).lastrowid
    if config.ADMIN_CHAT_ID and str(config.ADMIN_CHAT_ID) != str(u.id):
        nunu._bg(nunu._notify(int(config.ADMIN_CHAT_ID), f"Новое предложение: «{v[0]}», предлагает {u.first_name}", landing.SITE + f"{PATH}#p{pid}"))
    return {"id": pid}


class AnsIn(BaseModel):
    kind: str
    text: str = ""


@router.post(PATH + "/api/{pid}/answer")
async def answer(pid: int, body: AnsIn, x_init_data: str | None = Header(default=None)):
    """Ответить или поменять ответ; kind="" — забрать."""
    u, text = nunu._user(x_init_data), _one(body.text, 500)
    if body.kind and body.kind not in KINDS:
        raise HTTPException(400, "Такого ответа нет")
    if body.kind in ("add", "doubt") and not text:
        raise HTTPException(400, "Напиши пару слов")
    with closing(_db()) as c, c:
        p = _get(c, pid)
        if not body.kind:
            c.execute("DELETE FROM predl_ans WHERE pid=? AND uid=?", (pid, u.id))
            return {"ok": True}
        nunu._muted(c, u.id)
        if p["status"] not in OPEN:
            raise HTTPException(409, "По этому предложению уже есть решение")
        if p["by"] == u.id:
            raise HTTPException(400, "Это твоё предложение, ответы на него пишут другие")
        nunu._seen(c, u)
        first = not c.execute("SELECT 1 FROM predl_ans WHERE pid=? AND uid=?", (pid, u.id)).fetchone()
        c.execute("INSERT OR REPLACE INTO predl_ans(pid, uid, kind, text) VALUES(?,?,?,?)", (pid, u.id, body.kind, text if body.kind != "yes" else ""))
    if first and p["by"]:  # автору — один раз на человека: правка ответа тихая
        nunu._bg(nunu._notify(p["by"], f"На твоё предложение «{p['title']}» ответили", landing.SITE + f"{PATH}#p{pid}"))
    return {"ok": True}


@router.post(PATH + "/api/{pid}/delete")
def delete(pid: int, x_init_data: str | None = Header(default=None)):
    """Убрать может автор, хозяин площадки — любое."""
    u = nunu._user(x_init_data)
    with closing(_db()) as c, c:
        if _get(c, pid)["by"] != u.id and not _boss(u.id):
            raise HTTPException(403, "Убрать предложение может его автор")
        c.execute("DELETE FROM predl_ans WHERE pid=?", (pid,))
        c.execute("DELETE FROM predl WHERE id=?", (pid,))
    return {"ok": True}


class StatusIn(BaseModel):
    status: str
    note: str = ""


@router.post(PATH + "/api/{pid}/status")
async def status(pid: int, body: StatusIn, x_init_data: str | None = Header(default=None)):
    u = nunu._user(x_init_data)
    if not _boss(u.id):
        raise HTTPException(403, "Шаг предложения отмечает хозяин площадки")
    if body.status not in STATUS:
        raise HTTPException(400, "Такого шага нет")
    with closing(_db()) as c, c:
        p = _get(c, pid)
        c.execute("UPDATE predl SET status=?, note=? WHERE id=?", (body.status, _one(body.note, 300), pid))
    if p["by"] and p["by"] != u.id and p["status"] != body.status:
        nunu._bg(nunu._notify(p["by"], f"Твоё предложение «{p['title']}» перешло на новый шаг", landing.SITE + f"{PATH}#p{pid}"))
    return {"ok": True}


@router.get(PATH)
def page():
    f = Path(__file__).resolve().parent.parent / "static" / "predlozheniya.html"
    s = f.read_text(encoding="utf-8")
    for k, v in (("%I18N%", landing.I18N), ("%ICON%", landing.ICON), ("%HEADER_CSS%", landing.HEADER_CSS), ("%HEADER%", landing.header(PATH)),
                 ("%SITE%", landing.SITE), ("%BOT%", config.BOT_TOKEN.split(":")[0]), ("%TG_JS%", landing.tg_js())):
        s = s.replace(k, v)
    return HTMLResponse(s)
