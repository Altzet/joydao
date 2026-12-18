"""Уровень доверия к человеку (10.12.2026): ступень + «сделано 12 из 13 дел».

Исход общего дела (и обмена — он тоже общее дело) отмечают оба: «Получилось» или «Сорвалось».
- Оба «Получилось» — дело подтверждено. Отметил один, второй молчит wait_ok дней (дело было принято) — тоже.
- Рост по разным людям: первое дело с человеком +new, каждое следующее с ним же +again (в счёт до again_max).
  Партнёр, у которого дела только со мной (замкнутая пара), весит ×0,5.
- «Сорвалось»: обстоятельства — 0; «из-за меня» — −me; «из-за партнёра» — партнёру приходит «Так и было / Было иначе»:
  согласился или молчит wait_blame дней — ему −you; «Было иначе» — спор, баллы никому.
- Ступени по баллам: steps. Жалобы ступени 2+ (nunu_reports) прячут уровень до проверки.
Числа — в админке «Доверие» (admin_kv x:trust).
"""
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel

from . import nunu

router = APIRouter(prefix="/nunu/api")
NAMES = ("🌱 Новый", "👣 Тропинка", "🪵 Мостик", "🌉 Мост", "🏗 Крепкий мост", "⛰ Опора")
WHY = ("", "life", "me", "you", "agree", "dispute")  # agree/dispute — ответ того, на кого указали


def schema(c: sqlite3.Connection) -> None:
    try:  # первое создание: прошлые отмеченные дела засчитываем подтверждёнными, чтобы никто не начинал с нуля
        c.execute("""CREATE TABLE outcomes (pid TEXT NOT NULL, uid INTEGER NOT NULL, partner INTEGER NOT NULL,
            res TEXT NOT NULL, why TEXT NOT NULL DEFAULT '', at TEXT DEFAULT (datetime('now')), PRIMARY KEY (pid, uid))""")
    except sqlite3.OperationalError:
        return
    with c:
        for d in c.execute("SELECT a, b, n FROM deeds").fetchall():
            for i in range(d["n"]):
                pid = f"old:{d['a']}:{d['b']}:{i}"
                c.executemany("INSERT OR IGNORE INTO outcomes(pid, uid, partner, res) VALUES(?,?,?,'ok')",
                              [(pid, d["a"], d["b"]), (pid, d["b"], d["a"])])


def cfg() -> dict:
    from . import admin_more
    return admin_more.get("trust")


def _old(at: str | None, days: int) -> bool:
    try:
        return datetime.utcnow() - datetime.fromisoformat(at or "") >= timedelta(days=days)
    except ValueError:
        return False


def trust(c: sqlite3.Connection, uid: int, k: dict | None = None) -> dict:
    """{lv, name, done, total, people, pts, next} — или {hold: True}, пока жалобы на проверке.
    ponytail: считается на лету из outcomes; кэш, когда дел станут тысячи."""
    if nunu._level(c, uid) >= 2:
        return {"hold": True, "name": "На проверке"}
    k = k or cfg()
    rows = c.execute("""SELECT o.pid, o.uid, o.partner, o.res, o.why, o.at, d.ans FROM outcomes o
        LEFT JOIN deed_calls d ON d.pid = o.pid WHERE o.uid = :u OR o.partner = :u""", {"u": uid}).fetchall()
    by: dict[str, dict] = {}
    for r in rows:
        by.setdefault(r["pid"], {})["me" if r["uid"] == uid else "them"] = r
    n_with: dict[int, int] = {}
    pen = fails = 0.0
    last = ""
    for p in by.values():
        me, th = p.get("me"), p.get("them")
        x = me or th
        partner = x["partner"] if x is me else x["uid"]
        ok_me, ok_th = me is not None and me["res"] == "ok", th is not None and th["res"] == "ok"
        one = (ok_me and th is None) or (ok_th and me is None)
        if (ok_me and ok_th) or (one and x["ans"] == "y" and _old(x["at"], k["wait_ok"])):
            n_with[partner] = n_with.get(partner, 0) + 1
            last = max(last, max((r["at"] or "")[:10] for r in (me, th) if r is not None))
            continue
        if me is not None and me["why"] == "me":
            pen, fails = pen + k["me"], fails + 1
        elif th is not None and th["why"] == "you" and (
                (me is not None and me["why"] == "agree") or (me is None and _old(th["at"], k["wait_blame"]))):
            pen, fails = pen + k["you"], fails + 1
    pts = 0.0
    for p, n in n_with.items():
        alone = not c.execute("SELECT 1 FROM outcomes WHERE uid=? AND partner NOT IN (?, ?) AND res='ok' LIMIT 1",
                              (p, uid, p)).fetchone()
        pts += (k["new"] + k["again"] * min(n - 1, k["again_max"])) * (0.5 if alone else 1)
    pts -= pen
    steps = k["steps"]
    lv = sum(1 for s in steps if pts >= s)
    done = sum(n_with.values())
    return {"lv": lv, "name": NAMES[lv], "done": done, "total": done + int(fails), "people": len(n_with),
            "pts": round(pts, 3), "joy": round(pts, 2), "last": last, "next": steps[lv] if lv < len(steps) else None}


def public(t: dict) -> dict:
    """18.12: ступень видна всем, число JOY — только себе и тому, с кем идёт дело (друг по мосту, партнёр по делу)."""
    return {k: v for k, v in t.items() if k not in ("pts", "joy", "next")}


def joy(x: float) -> str:
    return f"{x:g}".replace(".", ",")


def line(t: dict) -> str:
    """Строчка для бота — её получает партнёр по делу, поэтому с JOY: «🌉 Мост · 9 JOY · 12 из 13 дел · с 8 людьми»."""
    if t.get("hold"):
        return "доверие на проверке"
    if not t["total"]:
        return t["name"]
    n, p = t["total"], t["people"]
    return (f"{t['name']} · {joy(t['joy'])} JOY · {t['done']} из {n} {'дела' if n % 10 == 1 and n % 100 != 11 else 'дел'}"
            f" · с {p} {'человеком' if p % 10 == 1 and p % 100 != 11 else 'людьми'}")


def of(uid: int) -> str:
    with closing(nunu._db()) as c:
        return line(trust(c, uid))


def _call(c: sqlite3.Connection, pid: str, a: int, b: int):
    """Дело этой пары: только по нему и можно отметить исход (защита от отметок «с кем угодно»)."""
    return c.execute("SELECT * FROM deed_calls WHERE pid=? AND ((by=? AND to_id=?) OR (by=? AND to_id=?))",
                     (pid, a, b, b, a)).fetchone()


def mark(uid: int, fid: int, pid: str, res: str, why: str = "") -> tuple[str, list[tuple[int, str, list]]]:
    """Отметка исхода. Возвращает (ответ отметившему, [(кому, текст, кнопки)])."""
    if res not in ("ok", "fail") or why not in WHY or (res == "ok") != (why == ""):
        raise HTTPException(422, "Неверная отметка")
    with closing(nunu._db()) as c, c:
        d = _call(c, pid, uid, fid)
        if not d:
            return "Это дело уже не найти — загляни в сад 🌱", []
        prev = c.execute("SELECT res, why FROM outcomes WHERE pid=? AND uid=?", (pid, uid)).fetchone()
        th = c.execute("SELECT res, why FROM outcomes WHERE pid=? AND uid=?", (pid, fid)).fetchone()
        if why in ("agree", "dispute"):  # ответ на «сорвалось из-за тебя» — заменяет прежнюю отметку
            if not th or th["why"] != "you":
                return "Отметка уже учтена 🙏", []
            c.execute("INSERT OR REPLACE INTO outcomes(pid, uid, partner, res, why) VALUES(?,?,?,'fail',?)",
                      (pid, uid, fid, why))
        elif prev:
            return "Отметка уже учтена 🙏", []
        else:
            c.execute("INSERT INTO outcomes(pid, uid, partner, res, why) VALUES(?,?,?,?,?)", (pid, uid, fid, res, why))
        me = (c.execute("SELECT name FROM users WHERE tg_id=?", (uid,)).fetchone() or {"name": "Друг"})["name"]
        g = nunu._gn(c, uid)
    t = f"«{d['text']}»"
    out: list[tuple[int, str, list]] = []
    if why == "agree":
        return "Спасибо за честность 🙏 Следующее дело получится.", []
    if why == "dispute":
        return "Понял: у вас разный взгляд. Баллы доверия остаются прежними у обоих.", []
    if res == "ok":
        if th is None:
            out.append((fid, f"{me} {nunu.gw(g, 'отметил', 'отметила', 'отмечает')}: {t} — получилось 🤝\nА у тебя как?",
                        [("🤝 Получилось", f"tr:ok:{pid}"), ("Сорвалось", f"tr:fl:{pid}")]))
        return "Отмечено 🤝 Когда отметите оба, дело добавит доверия вам обоим.", out
    if why == "you":
        out.append((fid, f"{me}: {t} сорвалось, и причина — с твоей стороны. Так и было?",
                    [("Да, так и было", f"tr:ag:{pid}"), ("Было иначе", f"tr:di:{pid}")]))
        return "Отмечено. Спросим и второго участника.", out
    out.append((fid, f"{me}: {t} сорвалось" + (" — так сложились обстоятельства." if why == "life"
                                                 else f" — {nunu.gw(g, 'взял', 'взяла', 'берёт')} это на себя 🙏"), []))
    return ("Отмечено. Обстоятельства бывают у всех — доверие прежнее." if why == "life"
            else "Спасибо за честность 🙏 Это стоит меньше, чем срыв без слов."), out


def bot_button(data: str, uid: int) -> tuple[str, list | None, list]:
    """Кнопки бота tr:…: (ответ, кнопки к ответу или None, [(кому, текст, кнопки)])."""
    act, pid = data[3:5], data[6:]
    with closing(nunu._db()) as c:
        d = c.execute("SELECT by, to_id FROM deed_calls WHERE pid=? AND (by=? OR to_id=?)", (pid, uid, uid)).fetchone()
        name = d and (c.execute("SELECT name FROM users WHERE tg_id=?", (d["to_id"] if d["by"] == uid else d["by"],))
                      .fetchone() or {"name": "партнёра"})["name"]
    if not d:
        return "Это дело уже не найти — загляни в сад 🌱", None, []
    fid = d["to_id"] if d["by"] == uid else d["by"]
    if act == "fl":
        return "Что помешало?", [("Обстоятельства", f"tr:lf:{pid}"), ("Из-за меня", f"tr:me:{pid}"),
                                  (f"Из-за {name[:20]}", f"tr:yo:{pid}")], []
    res, why = {"ok": ("ok", ""), "lf": ("fail", "life"), "me": ("fail", "me"), "yo": ("fail", "you"),
                "ag": ("fail", "agree"), "di": ("fail", "dispute")}.get(act, ("", "?"))
    if not res:
        return "", None, []
    text, out = mark(uid, fid, pid, res, why)
    return text, None, out


class OutIn(BaseModel):
    pid: str
    res: str
    why: str = ""


@router.post("/friend/{fid}/outcome")
async def outcome(fid: int, body: OutIn, x_init_data: str | None = Header(default=None)):
    """«Сорвалось» из сада (причина в why). «Получилось» идёт через /friend/{fid}/deed — там и доски моста."""
    u = nunu._user(x_init_data)
    text, out = mark(u.id, fid, body.pid[:16], body.res, body.why)
    for to, t, btns in out:
        nunu._bg(nunu._notify(to, t, nunu.link("garden"), pic="joint", btns=btns or None))
    return {"ok": True, "text": text}


@router.get("/trust/{uid}")
def trust_of(uid: int, x_init_data: str | None = Header(default=None)):
    """Доверие человека — любому, кто вошёл: оно для того и светится. Число JOY — только своё."""
    u = nunu._user(x_init_data)
    with closing(nunu._db()) as c:
        t = trust(c, uid or u.id)
    return t if uid in (0, u.id) else public(t)

