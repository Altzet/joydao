"""«Нужна помощь» (24.12): попросить своих друзей одной фразой. Экраны — static/nunu.html, кнопки бота — app/pause.py.

Просьбу видят только те, кого выбрал автор. Дальше она идёт лишь с разрешения автора (fof): друг спрашивает тех,
кому доверяет сам, и имя автора называет, только если автор разрешил. Причину отказа не спрашиваем и автору не передаём.
Помогли — +3 доски мосту, как за общее дело; отметка автора идёт и в доверие (doverie.outcomes).
"""
import html
import secrets
import sqlite3
from contextlib import closing

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel

from . import nunu

router = APIRouter(prefix="/nunu/api/help")
WHEN = {"now": ("Сейчас", "+12 hours"), "today": ("Сегодня", "+1 day"), "week": ("На этой неделе", "+7 days")}
OPEN_MAX, DAY_MAX, TO_MAX = 3, 10, 12  # ponytail: просьб открыто сразу, новых за сутки, людей за раз
SAY_MAX = 30  # сообщений через бота за сутки
KEEP = "-7 days"  # столько автор ещё видит на карте просьбу, время которой прошло

SCHEMA = """
CREATE TABLE IF NOT EXISTS help_asks (id TEXT PRIMARY KEY, by INTEGER NOT NULL, text TEXT NOT NULL, whn TEXT NOT NULL,
    username TEXT NOT NULL DEFAULT '', fof INTEGER NOT NULL DEFAULT 0, status TEXT NOT NULL DEFAULT 'open',
    until TEXT NOT NULL, created_at TEXT DEFAULT (datetime('now')));
CREATE TABLE IF NOT EXISTS help_calls (id TEXT NOT NULL, to_id INTEGER NOT NULL, via INTEGER, ans TEXT,
    username TEXT NOT NULL DEFAULT '', note TEXT NOT NULL DEFAULT '', reply TEXT NOT NULL DEFAULT '',
    told INTEGER NOT NULL DEFAULT 0, helped INTEGER NOT NULL DEFAULT 0, thanks TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (id, to_id));
"""
# fof: 0 — дальше не передавать, 1 — друзья могут спросить своих без имени автора, 2 — имя назвать можно
# ans: y — поможет, k — знает, кто поможет, n — сейчас не может; via — кто из друзей автора спросил этого человека


def _db() -> sqlite3.Connection:
    c = nunu._db()
    c.executescript(SCHEMA)
    return c


class AskIn(BaseModel):
    text: str
    when: str
    to: list[int]


class ToIn(BaseModel):
    to: list[int]


class FofIn(BaseModel):
    name: bool = False


class AnsIn(BaseModel):
    ans: str


class SayIn(BaseModel):
    text: str
    to: int | None = None  # автор пишет помощнику; помощник пишет автору — без to


class DoneIn(BaseModel):
    who: list[int] = []


def _name(c, uid: int) -> str:
    r = c.execute("SELECT name FROM users WHERE tg_id=?", (uid,)).fetchone()
    return r["name"] if r else "Друг"


def _text(s: str, n: int, err: str) -> str:
    s = " ".join(s.split())[:n]
    if not s:
        raise HTTPException(422, err)
    return s


def _who(uid: int, name: str, username: str) -> str:
    """Имя-ссылка на чат: ник есть не у всех, tg://user открывает и без ника."""
    return f'<a href="tg://user?id={uid}">{html.escape(name)}</a>' + (f" (@{html.escape(username)})" if username else "")


def _get(c, hid: str):
    r = c.execute("SELECT *, until > datetime('now') AS live FROM help_asks WHERE id=?", (hid,)).fetchone()
    if not r:
        raise HTTPException(404, "Просьба не найдена")
    return r


def _mine(c, hid: str, uid: int, is_open: bool = True):
    a = _get(c, hid)
    if a["by"] != uid:
        raise HTTPException(404, "Просьба не найдена")
    if is_open and a["status"] != "open":
        raise HTTPException(409, "Просьба уже закрыта")
    return a


def _call(c, hid: str, uid: int):
    r = c.execute("SELECT * FROM help_calls WHERE id=? AND to_id=?", (hid, uid)).fetchone()
    if not r:
        raise HTTPException(404, "Просьба не найдена")
    return r


def _send(notes: list) -> None:
    for to, text, kw in notes:
        nunu._bg(nunu._notify(to, text, kw.pop("url"), **({"pic": "joint"} | kw)))


def _invite(c, a, to: int, via: int | None) -> tuple:
    """Сообщение другу с тремя кнопками; другу друга — без имени автора (если он не разрешил) и без «Знаю, кто поможет»."""
    by, hid = _name(c, a["by"]), a["id"]
    if via is None:
        head = f"{by} просит помочь"
    else:
        head = f"{_name(c, via)} спрашивает: {by} просит помочь. Сможешь?" if a["fof"] == 2 else \
            f"{_name(c, via)} спрашивает: другу нужна помощь. Сможешь?"
    btns = [("Помогу", f"hp:y:{hid}")] + ([("Знаю, кто поможет", f"hp:k:{hid}")] if via is None else []) \
        + [("Сейчас не могу", f"hp:n:{hid}")]
    return to, f"{head}\n\n«{a['text']}»\n\n{WHEN[a['whn']][0]}", {"url": nunu.link(hid), "btns": btns, "rows": True}


def _enough(a, r, name: str) -> tuple:
    """«Помощь уже не нужна» тому, кто согласился; имя автора — только если его можно назвать."""
    head = f"{name}: помощь уже не нужна." if r["via"] is None or a["fof"] == 2 else "Помощь уже не нужна."
    return r["to_id"], f"{head} Спасибо, что отзываешься 🙏\n\n«{a['text']}»", {"url": nunu.link()}


def _add(c, a, uid: int, to: list[int], via: int | None = None) -> list:
    """Спросить ещё людей: только своих друзей (uid — чьих), каждого один раз."""
    notes = []
    for f in list(dict.fromkeys(to))[:TO_MAX]:
        if f in (uid, a["by"]) or not nunu._related(c, uid, f):
            if via is None:
                raise HTTPException(404, "Друг не найден")
            continue
        if c.execute("INSERT OR IGNORE INTO help_calls(id, to_id, via) VALUES(?,?,?)", (a["id"], f, via)).rowcount:
            notes.append(_invite(c, a, f, via))
    return notes


def _permit(c, a) -> list:
    """Автор разрешил спросить дальше — друзьям, которые сами не едут помогать, приходит кнопка «кого спросить» (один раз)."""
    notes = []
    for r in c.execute("SELECT to_id FROM help_calls WHERE id=? AND via IS NULL AND told=0 AND ans IS NOT 'y'", (a["id"],)).fetchall():
        c.execute("UPDATE help_calls SET told=1 WHERE id=? AND to_id=?", (a["id"], r["to_id"]))
        notes.append((r["to_id"], f"{_name(c, a['by'])} разрешает рассказать о просьбе тем, кому ты доверяешь:\n\n«{a['text']}»\n\n"
                      + ("Имя можно назвать." if a["fof"] == 2 else "Имя пока не называем."),
                      {"url": nunu.link(a["id"]), "open": "Выбрать, кого спросить"}))
    return notes


def view(c, hid: str, uid: int) -> dict:
    """Просьба глазами автора или того, кого спросили. Остальным — 404."""
    a = _get(c, hid)
    out = {"id": hid, "text": a["text"], "when": a["whn"], "status": a["status"], "live": bool(a["live"]), "fof": a["fof"]}
    calls = c.execute("SELECT * FROM help_calls WHERE id=? ORDER BY rowid", (hid,)).fetchall()
    if a["by"] == uid:
        # кого спросили друзья, автор видит только после «Помогу»: до того это чужие знакомства
        return out | {"role": "me", "far": sum(1 for r in calls if r["via"] is not None and r["ans"] != "y"), "calls": [
            {"id": r["to_id"], "name": _name(c, r["to_id"]), "ans": r["ans"], "username": r["username"], "note": r["note"],
             "reply": r["reply"], "via": _name(c, r["via"]) if r["via"] is not None else None, "helped": bool(r["helped"]),
             "thanks": r["thanks"], "friend": nunu._related(c, uid, r["to_id"])} for r in calls if r["via"] is None or r["ans"] == "y"]}
    me = _call(c, hid, uid)
    known = me["via"] is None or a["fof"] == 2
    return out | {"role": "friend", "by": a["by"] if me["via"] is None else None, "name": _name(c, a["by"]) if known else None,
                  "via": _name(c, me["via"]) if me["via"] is not None else None, "ans": me["ans"], "note": me["note"],
                  "reply": me["reply"], "thanks": me["thanks"], "helped": bool(me["helped"]), "username": a["username"] if known and me["ans"] == "y" else "",
                  "asked": [{"id": r["to_id"], "name": _name(c, r["to_id"]), "ans": r["ans"]} for r in calls if r["via"] == uid]}


def for_map(c, uid: int) -> dict:
    """Для карты: мои открытые просьбы и просьбы ко мне, на которые я ещё могу ответить."""
    c.executescript(SCHEMA)
    mine = []
    for a in c.execute("SELECT * FROM help_asks WHERE by=? AND status='open' AND until > datetime('now', ?) ORDER BY created_at DESC",
                       (uid, KEEP)).fetchall():
        r = c.execute("SELECT to_id, ans FROM help_calls WHERE id=?", (a["id"],)).fetchall()
        mine.append({"id": a["id"], "text": a["text"], "when": a["whn"], "yes": [_name(c, x["to_id"]) for x in r if x["ans"] == "y"],
                     "none": bool(r) and all(x["ans"] == "n" for x in r)})
    asks = []
    for a in c.execute("""SELECT a.*, k.ans, k.via FROM help_calls k JOIN help_asks a ON a.id=k.id WHERE k.to_id=? AND a.status='open'
            AND a.until > datetime('now') AND k.ans IS NOT 'n' ORDER BY a.created_at DESC""", (uid,)).fetchall():
        known = a["via"] is None or a["fof"] == 2
        asks.append({"id": a["id"], "by": a["by"] if a["via"] is None else None, "name": _name(c, a["by"]) if known else None,
                     "via": _name(c, a["via"]) if a["via"] is not None else None, "text": a["text"], "when": a["whn"], "ans": a["ans"]})
    return {"mine": mine, "asks": asks}


@router.post("")
async def ask(body: AskIn, x_init_data: str | None = Header(default=None)):
    u = nunu._user(x_init_data)
    text = _text(body.text, 300, "Напиши, что нужно")
    if body.when not in WHEN or not body.to:
        raise HTTPException(422, "Выбери, когда и кого попросить")
    with closing(_db()) as c, c:
        nunu._muted(c, u.id)
        if c.execute("SELECT COUNT(*) FROM help_asks WHERE by=? AND status='open' AND until > datetime('now')", (u.id,)).fetchone()[0] >= OPEN_MAX:
            raise HTTPException(409, "Открыто уже три просьбы. Закрой одну из них — и можно просить дальше.")
        nunu._seen(c, u)
        hid = "h" + secrets.token_hex(4)
        c.execute("INSERT INTO help_asks(id, by, text, whn, username, until) VALUES(?,?,?,?,?,datetime('now', ?))",
                  (hid, u.id, text, body.when, u.username or "", WHEN[body.when][1]))
        notes = _add(c, _get(c, hid), u.id, body.to)
        if not notes:
            raise HTTPException(422, "Выбери, кого попросить")
        nunu._per_day("help", u.id, DAY_MAX)
        out = view(c, hid, u.id)
    _send(notes)
    return out


@router.get("/{hid}")
def get(hid: str, x_init_data: str | None = Header(default=None)):
    u = nunu._user(x_init_data)
    with closing(_db()) as c:
        return view(c, hid, u.id)


@router.post("/{hid}/more")
async def more(hid: str, body: ToIn, x_init_data: str | None = Header(default=None)):
    """Попросить ещё кого-то: друзей автора, которых ещё не спрашивали."""
    u = nunu._user(x_init_data)
    with closing(_db()) as c, c:
        nunu._muted(c, u.id)
        a = _mine(c, hid, u.id)
        # просит снова — просьба снова свежая: иначе новым людям нечего было бы открыть
        c.execute("UPDATE help_asks SET until=max(until, datetime('now', ?)) WHERE id=?", (WHEN[a["whn"]][1], hid))
        notes = _add(c, a, u.id, body.to)
        out = view(c, hid, u.id)
    _send(notes)
    return out


@router.post("/{hid}/fof")
async def fof(hid: str, body: FofIn, x_init_data: str | None = Header(default=None)):
    """Друзья друзей: автор разрешает своим друзьям спросить тех, кому доверяют они."""
    u = nunu._user(x_init_data)
    with closing(_db()) as c, c:
        nunu._muted(c, u.id)
        _mine(c, hid, u.id)
        c.execute("UPDATE help_asks SET fof=? WHERE id=?", (2 if body.name else 1, hid))
        notes = _permit(c, _get(c, hid))
        out = view(c, hid, u.id)
    _send(notes)
    return out


@router.post("/{hid}/pass")
async def pass_on(hid: str, body: ToIn, x_init_data: str | None = Header(default=None)):
    """Друг автора спрашивает своих друзей. Уже спрошенных молча пропускаем: кого спросил автор, друг не узнаёт."""
    u = nunu._user(x_init_data)
    with closing(_db()) as c, c:
        nunu._muted(c, u.id)
        a, me = _get(c, hid), _call(c, hid, u.id)
        if me["via"] is not None or not a["fof"]:
            raise HTTPException(403, "Сначала нужно разрешение того, кто просит")
        if a["status"] != "open" or not a["live"]:
            raise HTTPException(409, "Просьба уже закрыта")
        notes = _add(c, a, u.id, body.to, via=u.id)
        if me["ans"] is None:
            c.execute("UPDATE help_calls SET ans='k' WHERE id=? AND to_id=?", (hid, u.id))
        out = view(c, hid, u.id)
    _send(notes)
    return out


def answer(hid: str, uid: int, username: str, ans: str) -> tuple[str, list]:
    """Ответ на просьбу из бота или из игры: (строчка ответившему — HTML, вести для _send). Передумать можно."""
    with closing(_db()) as c, c:
        a = c.execute("SELECT *, until > datetime('now') AS live FROM help_asks WHERE id=?", (hid,)).fetchone()
        me = c.execute("SELECT * FROM help_calls WHERE id=? AND to_id=?", (hid, uid)).fetchone()
        if not a or not me:
            return "Эту просьбу уже не найти.", []
        if a["status"] != "open" or not a["live"]:
            return "Просьба уже закрыта. Спасибо, что отзываешься 🙏", []
        if ans == "k" and me["via"] is not None:
            return "Эту просьбу уже не найти.", []
        c.execute("UPDATE help_calls SET ans=?, username=? WHERE id=? AND to_id=?", (ans, username, hid, uid))
        again, by, me_name = me["ans"] == ans, _name(c, a["by"]), _name(c, uid)
        q, url = f"«{html.escape(a['text'])}»", nunu.link(hid)
        known = me["via"] is None or a["fof"] == 2
        notes: list = []
        if ans == "y":
            who = f"{html.escape(me_name)} поможет 🤝\n\n{q}\n\n" + (
                f"Вас связывает {html.escape(_name(c, me['via']))}.\n" if me["via"] is not None else "") + f"Написать: {_who(uid, me_name, username)}"
            notes = [(a["by"], who, {"url": url, "html": True, "open": "Открыть просьбу"})]
            reply = (f"{html.escape(by)} уже знает, что ты поможешь. Можно сразу написать.\nНаписать: {_who(a['by'], by, a['username'])}"
                     if known else "Спасибо 🤝 Тебе напишут, чтобы договориться.")
        elif ans == "k":
            if a["fof"]:
                reply = "Хорошо. Открой просьбу и выбери, кого спросить."
            else:
                reply = f"Хорошо. Сначала спросим разрешения: {html.escape(by)} решает, рассказывать ли о просьбе дальше. Я напишу."
                notes = [(a["by"], f"{me_name} знает, кто может помочь.\n\n«{a['text']}»\n\nПросьбу увидит кто-то ещё, только если ты разрешишь.",
                          {"url": url, "open": "Открыть просьбу", "rows": True, "btns": [
                              ("Пусть спросит", f"hp:a:{hid}"), ("Пусть спросит и назовёт моё имя", f"hp:w:{hid}"), ("Не надо", f"hp:x:{hid}")]})]
        else:
            reply = (f"{html.escape(by)} увидит только «сейчас не может». " if me["via"] is None else "Хорошо, так и передам. ") \
                + "Причину объяснять не нужно, и на мост это не влияет."
            rest = [r["ans"] for r in c.execute("SELECT ans FROM help_calls WHERE id=?", (hid,))]
            if me["ans"] == "y":  # обещал и передумал — автору важно узнать сразу
                notes = [(a["by"], f"{me_name} всё-таки не сможет помочь.\n\n«{a['text']}»\n\nМожно попросить ещё кого-то.", {"url": url, "open": "Открыть просьбу"})]
            elif all(x == "n" for x in rest):
                notes = [(a["by"], f"Пока никто не смог помочь.\n\n«{a['text']}»\n\nТак бывает: у всех свой день. Можно пойти дальше по мостам.",
                          {"url": url, "open": "Открыть просьбу"})]
    return reply, [] if again else notes


def button(data: str, uid: int, username: str) -> tuple[str, list]:
    """Кнопки бота hp:<что>:<просьба>: y/k/n — ответ друга, a/w/x — автор решает, можно ли спросить дальше."""
    _, k, hid = data.split(":", 2)
    if k in ("y", "k", "n"):
        return answer(hid, uid, username, k)
    with closing(_db()) as c, c:
        a = c.execute("SELECT * FROM help_asks WHERE id=? AND by=?", (hid, uid)).fetchone()
        if not a or a["status"] != "open":
            return "Просьба уже закрыта.", []
        if k == "x":
            return "Хорошо, просьба останется между вами.", []
        c.execute("UPDATE help_asks SET fof=? WHERE id=?", (2 if k == "w" else 1, hid))
        return ("Хорошо, друзья спросят тех, кому доверяют." + ("" if k == "w" else " Твоё имя пока не назовут."), _permit(c, _get(c, hid)))


@router.post("/{hid}/answer")
async def answer_api(hid: str, body: AnsIn, x_init_data: str | None = Header(default=None)):
    u = nunu._user(x_init_data)
    if body.ans not in ("y", "k", "n"):
        raise HTTPException(422, "Неверный ответ")
    with closing(_db()) as c, c:
        _call(c, hid, u.id)
        nunu._seen(c, u)
    _, notes = answer(hid, u.id, u.username or "", body.ans)
    _send(notes)
    with closing(_db()) as c:
        return view(c, hid, u.id)


@router.post("/{hid}/say")
async def say(hid: str, body: SayIn, x_init_data: str | None = Header(default=None)):
    """Пара слов через бота — между автором и тем, кто помогает: у кого нет ника, иначе не написать."""
    u = nunu._user(x_init_data)
    text = _text(body.text, 300, "Напиши пару слов")
    with closing(_db()) as c, c:
        nunu._muted(c, u.id)
        a = _get(c, hid)
        if a["status"] == "off":
            raise HTTPException(409, "Просьба уже закрыта")
        mine = a["by"] == u.id
        k = _call(c, hid, body.to if mine and body.to else u.id)
        if k["ans"] != "y":
            raise HTTPException(403, "Написать можно тому, кто помогает")
        nunu._per_day("help-say", u.id, SAY_MAX)
        c.execute(f"UPDATE help_calls SET {'reply' if mine else 'note'}=? WHERE id=? AND to_id=?", (text, hid, k["to_id"]))
        to = k["to_id"] if mine else a["by"]
        out = view(c, hid, u.id)
    _send([(to, f"{html.escape(u.first_name)} пишет о помощи:\n\n«{html.escape(text)}»\n\nНаписать: {_who(u.id, u.first_name, u.username or '')}",
            {"url": nunu.link(hid), "html": True, "open": "Открыть просьбу"})])
    return out


@router.post("/{hid}/done")
async def done(hid: str, body: DoneIn, x_init_data: str | None = Header(default=None)):
    """Помогли. who — кто именно (пусто — кто-то другой): каждому +3 доски мосту с автором, один раз."""
    u = nunu._user(x_init_data)
    notes: list = []
    with closing(_db()) as c, c:
        a = _mine(c, hid, u.id)
        yes = [r for r in c.execute("SELECT * FROM help_calls WHERE id=? AND ans='y' ORDER BY rowid", (hid,))]
        if set(body.who) - {r["to_id"] for r in yes}:
            raise HTTPException(422, "Отметить можно того, кто откликнулся")
        if not c.execute("UPDATE help_asks SET status='done' WHERE id=? AND status='open'", (hid,)).rowcount:
            raise HTTPException(409, "Просьба уже закрыта")
        for i, r in enumerate(yes):
            f = r["to_id"]
            if f not in body.who:
                notes.append(_enough(a, r, u.first_name))
                continue
            pid, (x, y) = f"{hid}-{i}", sorted((u.id, f))
            c.execute("UPDATE help_calls SET helped=1 WHERE id=? AND to_id=?", (hid, f))
            c.execute("INSERT OR IGNORE INTO deed_ids(pid) VALUES(?)", (pid,))
            c.execute("INSERT INTO deeds(a, b, n) VALUES(?,?,1) ON CONFLICT(a, b) DO UPDATE SET n=n+1", (x, y))
            # для доверия: «Помогу» — дело принято, отметка автора — получилось; дальше правила doverie.trust
            c.execute("INSERT OR IGNORE INTO deed_calls(pid, by, to_id, text, ans) VALUES(?,?,?,?,'y')", (pid, u.id, f, a["text"]))
            c.execute("INSERT OR IGNORE INTO outcomes(pid, uid, partner, res) VALUES(?,?,?,'ok')", (pid, u.id, f))
            near = nunu._related(c, u.id, f)
            notes.append((f, f"{u.first_name} отмечает: помощь пришла 🤝\n\n«{a['text']}»" + ("\n\nВаш мост стал крепче на 3 доски." if near else ""),
                          {"url": nunu.link(hid)}))
            if not near and r["via"] is not None:  # помог друг друга: предлагаем мост обоим, решают сами
                notes += [(to, t, kw) for to, t, kw in nunu.meet_call(c, r["via"], _name(c, r["via"]), x, y)]
        out = view(c, hid, u.id)
    _send(notes)
    return out


@router.post("/{hid}/off")
async def off(hid: str, x_init_data: str | None = Header(default=None)):
    """Больше не нужно: тем, кто согласился помочь, говорим сразу."""
    u = nunu._user(x_init_data)
    with closing(_db()) as c, c:
        a = _mine(c, hid, u.id)
        c.execute("UPDATE help_asks SET status='off' WHERE id=?", (hid,))
        notes = [_enough(a, r, u.first_name) for r in c.execute("SELECT to_id, via FROM help_calls WHERE id=? AND ans='y'", (hid,))]
    _send(notes)
    return {"ok": True}


@router.post("/{hid}/thanks")
async def thanks(hid: str, body: SayIn, x_init_data: str | None = Header(default=None)):
    """Спасибо своими словами — каждому, кто помог, один раз."""
    u = nunu._user(x_init_data)
    text = _text(body.text, 300, "Напиши пару слов")
    with closing(_db()) as c, c:
        nunu._muted(c, u.id)
        _mine(c, hid, u.id, is_open=False)
        notes = [(r["to_id"], f"{u.first_name} говорит тебе спасибо:\n\n«{text}»", {"url": nunu.link(hid)}) for r in c.execute(
            "SELECT to_id FROM help_calls WHERE id=? AND helped=1 AND thanks=''", (hid,))]
        c.execute("UPDATE help_calls SET thanks=? WHERE id=? AND helped=1 AND thanks=''", (text, hid))
    _send(notes)
    return {"ok": True}
