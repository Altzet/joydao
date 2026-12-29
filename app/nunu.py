"""JoyDAO на сервере: вход через Telegram (initData), игра по одной ссылке, история игрока.

Игрок ничего не вводит: Telegram сам говорит, кто он. Ссылка t.me/<бот>/<app>?startapp=<id игры>
открывает ту же партию у друга, его ответы ложатся на сервер, хозяину приходит сообщение.
Сад, мосты и текущая партия хранятся одним JSON на игрока: на другом телефоне или ПК всё на месте.
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import html
import json
import logging
import math
import os
import re
import secrets
import time
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
import sqlite3
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace

from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import config

log = logging.getLogger("nunu")
DB = Path(__file__).parent.parent / "nunu.db"
N, PASS = 10, 6  # до 10 карточек; ответ 0–5, 6 = «Проехали» (как в static/nunu.html)
MIN_N = 3  # короткие партии (25.11): с другом — 3, бутылка — 3–9
router = APIRouter(prefix="/nunu/api")
_tasks: set = set()  # фоновые уведомления (держим ссылку, чтобы задачу не собрал GC)

SCHEMA = """
CREATE TABLE IF NOT EXISTS state (tg_id INTEGER PRIMARY KEY, data TEXT NOT NULL,
    updated_at TEXT DEFAULT (datetime('now')));
CREATE TABLE IF NOT EXISTS games (id TEXT PRIMARY KEY, owner INTEGER NOT NULL, name TEXT NOT NULL,
    seed INTEGER NOT NULL, mode TEXT NOT NULL, s TEXT NOT NULL, g TEXT NOT NULL,
    created_at TEXT DEFAULT (datetime('now')));
CREATE TABLE IF NOT EXISTS plays (game_id TEXT NOT NULL, player INTEGER NOT NULL, name TEXT NOT NULL,
    s TEXT NOT NULL, g TEXT NOT NULL, created_at TEXT DEFAULT (datetime('now')),
    PRIMARY KEY (game_id, player));
CREATE TABLE IF NOT EXISTS users (tg_id INTEGER PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sources (tg_id INTEGER PRIMARY KEY, src TEXT NOT NULL, door TEXT NOT NULL,
    at TEXT DEFAULT (datetime('now')));
CREATE TABLE IF NOT EXISTS visit_days (tg_id INTEGER NOT NULL, day TEXT NOT NULL, PRIMARY KEY (tg_id, day));
CREATE TABLE IF NOT EXISTS hits (day TEXT NOT NULL, src TEXT NOT NULL, door TEXT NOT NULL, n INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (day, src, door));
CREATE TABLE IF NOT EXISTS invites (id TEXT PRIMARY KEY, owner INTEGER NOT NULL,
    created_at TEXT DEFAULT (datetime('now')));
CREATE TABLE IF NOT EXISTS friends (a INTEGER NOT NULL, b INTEGER NOT NULL, created_at TEXT DEFAULT (datetime('now')),
    PRIMARY KEY (a, b));
CREATE TABLE IF NOT EXISTS wishes (a INTEGER NOT NULL, b INTEGER NOT NULL, PRIMARY KEY (a, b));
CREATE TABLE IF NOT EXISTS deeds (a INTEGER NOT NULL, b INTEGER NOT NULL, n INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (a, b));
CREATE TABLE IF NOT EXISTS deed_ids (pid TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS deed_calls (pid TEXT NOT NULL, by INTEGER NOT NULL, to_id INTEGER NOT NULL, text TEXT NOT NULL,
    ans TEXT, seed TEXT, PRIMARY KEY (pid, to_id));
CREATE TABLE IF NOT EXISTS plot_comments (id INTEGER PRIMARY KEY AUTOINCREMENT, owner INTEGER NOT NULL, author INTEGER NOT NULL,
    obj TEXT NOT NULL, text TEXT NOT NULL, created_at TEXT DEFAULT (datetime('now')));
CREATE TABLE IF NOT EXISTS plot_visits (owner INTEGER NOT NULL, guest INTEGER NOT NULL, at TEXT NOT NULL, PRIMARY KEY (owner, guest));
CREATE TABLE IF NOT EXISTS inbox (id INTEGER PRIMARY KEY AUTOINCREMENT, tg_id INTEGER NOT NULL, seed TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS meets (id TEXT PRIMARY KEY, by INTEGER NOT NULL, a INTEGER NOT NULL, b INTEGER NOT NULL,
    ok_a INTEGER NOT NULL DEFAULT 0, ok_b INTEGER NOT NULL DEFAULT 0, UNIQUE (by, a, b));
CREATE TABLE IF NOT EXISTS reminders (tg_id INTEGER NOT NULL, kind TEXT NOT NULL, at TEXT NOT NULL,
    PRIMARY KEY (tg_id, kind));
CREATE TABLE IF NOT EXISTS reports (id INTEGER PRIMARY KEY AUTOINCREMENT, by INTEGER NOT NULL, uid INTEGER NOT NULL,
    kind TEXT NOT NULL, ref TEXT NOT NULL, why TEXT NOT NULL DEFAULT '', text TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'open', created_at TEXT DEFAULT (datetime('now')), UNIQUE (by, kind, ref));
CREATE TABLE IF NOT EXISTS sanctions (uid INTEGER PRIMARY KEY, level INTEGER NOT NULL, at TEXT);
"""
MIGRATE = ("ALTER TABLE games ADD COLUMN to_id INTEGER",  # партия конкретному другу с карты
           "ALTER TABLE plays ADD COLUMN boards REAL",    # доски моста за эту партию
           "ALTER TABLE games ADD COLUMN story TEXT",     # своя ситуация автора: {q, a, real}
           "ALTER TABLE plays ADD COLUMN guess TEXT",     # догадка друга своими словами
           "ALTER TABLE plays ADD COLUMN mark INTEGER",   # автор отметил: 2 понял, 1 почти, 0 по-своему
           "ALTER TABLE games ADD COLUMN bottle INTEGER",  # бутылка в море: угадывают незнакомцы
           "ALTER TABLE games ADD COLUMN reported INTEGER",  # бутылка больше не ловится: 1 — жалоба, 2 — убрана 25.12, 3 — хозяин вернул на берег
           "ALTER TABLE games ADD COLUMN lv INTEGER",  # короткие партии (25.11): ступень лесенки, 9 — бутылка
           "ALTER TABLE games ADD COLUMN swaps TEXT",  # свои ситуации вместо карточек (23.12): {номер: {q, o, e}}
           "ALTER TABLE games ADD COLUMN adds TEXT",  # свои ответы автора: {номер карточки: {t, e}}
           "ALTER TABLE plays ADD COLUMN adds TEXT",  # свои ответы того, кто играет
           "ALTER TABLE plays ADD COLUMN omark TEXT",  # pair: автор партии открыл ответы друга о себе — {номер: {m, r, t}}
           "ALTER TABLE plays ADD COLUMN pmark TEXT",  # pair: друг открыл ответы автора о себе
           "ALTER TABLE state ADD COLUMN rev INTEGER NOT NULL DEFAULT 0")  # версия состояния: устройства не затирают друг друга
BOTTLE_CATCHES = 5  # ponytail: столько незнакомцев могут выловить одну бутылку; подстроить по данным
BOTTLES_SEA = 3  # 26.12: столько своих бутылок плавает одновременно; место освобождают пять уловов или «Вернуть на берег»
STORY_BOARDS = {2: 1.0, 1: 0.5}  # своя ситуация: понял — доска, почти — верёвочка


def _db() -> sqlite3.Connection:
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    c.executescript(SCHEMA)  # ponytail: схема на каждом подключении, IF NOT EXISTS дешёвый
    for m in MIGRATE:
        try:
            c.execute(m)
        except sqlite3.OperationalError:
            pass  # колонка уже есть
    try:  # кто кого позвал в игру: первый, по чьему приглашению человек пришёл
        c.execute("CREATE TABLE invited (guest INTEGER PRIMARY KEY, inviter INTEGER NOT NULL)")
        # ponytail: старые мосты не помнят, кто позвал; угадываем раз при создании таблицы —
        # мост не из «познакомить» и не из бутылки, и до моста ссылку-приглашение делал только один из двоих
        with c:
            c.execute("""INSERT OR IGNORE INTO invited(guest, inviter)
                SELECT CASE WHEN ia THEN b ELSE a END, CASE WHEN ia THEN a ELSE b END FROM (
                  SELECT f.a, f.b, EXISTS(SELECT 1 FROM invites i WHERE i.owner=f.a AND i.created_at<f.created_at) ia,
                    EXISTS(SELECT 1 FROM invites i WHERE i.owner=f.b AND i.created_at<f.created_at) ib
                  FROM friends f
                  WHERE NOT EXISTS(SELECT 1 FROM meets m WHERE m.a=f.a AND m.b=f.b)
                    AND NOT EXISTS(SELECT 1 FROM wishes w WHERE (w.a=f.a AND w.b=f.b) OR (w.a=f.b AND w.b=f.a)))
                WHERE ia != ib""")
    except sqlite3.OperationalError:
        pass  # таблица уже есть
    from . import doverie, vhod
    doverie.schema(c)  # исходы дел для уровня доверия
    vhod.schema(c)  # кто уже в сообществе
    return c


def _seen(c: sqlite3.Connection, u) -> None:
    """Имя из Telegram — для подписи острова у друзей."""
    with c:
        c.execute("INSERT OR REPLACE INTO users(tg_id, name) VALUES(?, ?)", (u.id, u.first_name[:30]))


# 01.12 метки источника: ссылка joydao.org/<дверь>?src=<метка> (в Telegram — startapp=src_<метка>, /start src_<метка>).
# 15.12 выкладываем только ссылки в Telegram: t.me/<бот>/<app>?startapp=d-<дверь>-<метка> (static/nunu.html, DL).
# Первая метка человека запоминается на его устройстве и записывается при входе; «вернулся» — заходил в 2 разных дня.
# ponytail: открытия без входа — просто счётчик по дням без людей; накрутить можно, для своих посевов хватит
DOORS = {"more", "ugadai", "blizhe", "sad", "obmen", "nunu", "site", "bot", "plot", "map", "week", "invite", "mir", "poselenie", "manifest", "predlozheniya", "opros", "trust"}
SRC_RE = re.compile(r"^[a-z0-9_-]{1,32}$")


def src_of(v: str | None) -> tuple[str, str] | None:
    """«метка:дверь» из заголовка X-Src → (метка, дверь) или None."""
    src, _, door = (v or "").lower().partition(":")
    return (src, door) if SRC_RE.match(src) and door in DOORS else None


def mark_src(c: sqlite3.Connection, uid: int, x_src: str | None) -> None:
    """Вошедший человек: первая метка (один раз) и день визита."""
    with c:
        if sv := src_of(x_src):
            c.execute("INSERT OR IGNORE INTO sources(tg_id, src, door) VALUES(?,?,?)", (uid, *sv))
        c.execute("INSERT OR IGNORE INTO visit_days(tg_id, day) VALUES(?, date('now'))", (uid,))


LOGIN_DAYS = 30  # ponytail: вход на сайте через Telegram живёт месяц, потом нажать «Войти» ещё раз
SITE = "tglogin:"  # так игра на сайте помечает данные виджета в том же заголовке X-Init-Data


def _site_login(tg_login: str):
    """Сайт: данные виджета «Войти через Telegram»
    (подпись: HMAC-SHA256 ключом sha256(токена бота), core.telegram.org/widgets/login). Не сошлось — None."""
    try:
        d = {k: str(v) for k, v in json.loads(urllib.parse.unquote(tg_login)).items()}
        h = d.pop("hash")
        check = "\n".join(f"{k}={d[k]}" for k in sorted(d))
        good = hmac.new(hashlib.sha256(config.BOT_TOKEN.encode()).digest(), check.encode(), hashlib.sha256).hexdigest()
        if hmac.compare_digest(h, good) and time.time() - int(d["auth_date"]) < LOGIN_DAYS * 86400:
            return SimpleNamespace(id=int(d["id"]), first_name=d.get("first_name", "")[:30] or "Участник", username=d.get("username"))
    except Exception:
        pass
    return None


INIT_DAYS = 7


def _user(init_data: str | None):
    """Кто играет: в Telegram — подпись initData, на сайте — подпись виджета входа. Без них — 401."""
    from aiogram.utils.web_app import safe_parse_webapp_init_data
    site = (init_data or "").startswith(SITE)
    try:
        if site:
            u = _site_login(init_data[len(SITE):])
        else:  # подпись Telegram не стареет сама: старше недели — не принимаем (мини-приложение держат открытым днями)
            w = safe_parse_webapp_init_data(config.BOT_TOKEN, init_data or "")
            u = w.user if time.time() - w.auth_date.timestamp() < INIT_DAYS * 86400 else None
    except Exception:
        u = None
    if not u:
        raise HTTPException(401, "Войди через Telegram ещё раз" if site else "Открой JoyDAO в Telegram")
    with closing(_db()) as c:
        if _level(c, u.id) >= 3:
            raise HTTPException(403, "Доступ к JoyDAO закрыт по жалобам участников. Если это ошибка — напиши автору JoyDAO.")
    return u


def _level(c: sqlite3.Connection, uid: int) -> int:
    """Ступень по жалобам (nunu_reports): 2 — нельзя писать другим, 3 — доступ закрыт."""
    r = c.execute("SELECT level FROM sanctions WHERE uid=?", (uid,)).fetchone()
    return r["level"] if r else 0


def _muted(c: sqlite3.Connection, uid: int) -> None:
    if _level(c, uid) >= 2:
        raise HTTPException(403, "Пока нельзя: ограничение по жалобам участников")


OWN, OWN2 = 7, 8  # «Свой ответ» (23.12): 7 — дописал автор партии, 8 — тот, кто отвечает


def _one(x) -> bool:
    """Ответ: индекс 0–6, свой ответ 7–8 или 1–2 разных образа [i, j] (карточки «Кто я, по-твоему?»)."""
    if isinstance(x, list):
        return 1 <= len(x) <= 2 and len(set(x)) == len(x) and all(isinstance(y, int) and 0 <= y <= OWN2 and y != PASS for y in x)
    return isinstance(x, int) and 0 <= x <= OWN2


def _answers(a: list, empty_ok: bool = False, n: int | None = None) -> str:
    """Ответы партии: старые партии — 10, короткие (с 25.11) — 3–9; n — сколько должно быть (как у хозяина)."""
    if (empty_ok and not a) or (MIN_N <= len(a) <= N and (n is None or len(a) == n) and all(_one(x) for x in a)):
        return json.dumps(a)
    raise HTTPException(422, "Неверное число ответов")


def link(gid: str = "") -> str:
    base = f"https://t.me/{config.BOT_USERNAME}/{config.NUNU_APP}"
    return f"{base}?startapp={gid}" if gid else base


class StateIn(BaseModel):
    data: dict
    base: int | None = None  # версия, от которой шли правки; None — старый клиент (пишет как раньше)


class Story(BaseModel):
    q: str     # что случилось
    a: str     # как поступил или поступил бы
    real: bool  # так было на самом деле
    o: list[str] = []  # другие варианты для угадывания (до 3): выбрал вариант — отметка ставится сама
    only: bool = False  # партия только из своей ситуации, без 10 карточек


class Swap(BaseModel):
    q: str        # своя ситуация вместо карточки игры
    o: list[str]  # 2–4 ответа
    e: list[str]  # картинка (эмодзи) к каждому ответу


class Add(BaseModel):
    t: str  # свой ответ к карточке игры
    e: str  # картинка (эмодзи)


class GameIn(BaseModel):
    name: str
    seed: int
    mode: str  # pair — каждый отвечает только за друга (23.12); duo — старые партии «за себя и за друга»; hero — все понимают хозяина
    s: list[int | list[int]]
    g: list[int | list[int]] = []
    to: int | None = None  # tg id друга: партия с карты, ему сразу сообщение от бота
    story: Story | None = None  # своя ситуация: друг угадывает своими словами
    bottle: bool = False  # бутылка в море (только hero): ловят незнакомцы
    lv: int | None = None  # ступень лесенки (0–3) или 9 — бутылка; None — старая партия из 10
    swaps: dict[int, Swap] | None = None  # «Не про меня»: карточка номер k заменена своей ситуацией
    adds: dict[int, Add] | None = None  # «Свой ответ» к карточке номер k




class PlayIn(BaseModel):
    name: str
    s: list[int | list[int]] = []  # в hero друг только угадывает
    g: list[int | list[int]]
    adds: dict[int, Add] | None = None  # свои ответы за себя (только duo)
    guess: str | None = None  # как, по-твоему, поступил автор своей ситуации


class MarkIn(BaseModel):
    player: int
    mark: int


class Real(BaseModel):
    m: int                # 2 — друг понял, 0 — не совсем
    r: int | None = None  # как на самом деле: номер ответа карточки
    t: str | None = None  # или своими словами


class OpenIn(BaseModel):
    player: int  # с кем партия: чьи ответы обо мне я открываю
    marks: dict[int, Real]


@router.get("/state")
def get_state(since: int | None = None, x_init_data: str | None = Header(default=None),
              x_src: str | None = Header(default=None)):
    """Состояние игрока + версия + входящие семена (общие дела от друзей). Входящие отдаются один раз:
    ponytail: если клиент не успел сохранить сад, семя потеряется — друг всё равно получил сообщение от бота.
    since=версия у клиента: если не менялось, данные не шлём (опрос раз в 15 с с телефона)."""
    from . import vhod
    u = _user(x_init_data)
    with closing(_db()) as c:
        if since is None:  # первая загрузка, а не опрос раз в 15 с
            mark_src(c, u.id, x_src)
        r = c.execute("SELECT data, rev FROM state WHERE tg_id=?", (u.id,)).fetchone()
        inbox = [json.loads(x["seed"]) for x in c.execute("SELECT seed FROM inbox WHERE tg_id=? ORDER BY id", (u.id,))]
        meets = [{"id": m["id"], "by": m["byn"] or "Друг", "other": m["oname"] or "Друг"} for m in c.execute(
            """SELECT m.id, ub.name AS byn, uo.name AS oname FROM meets m LEFT JOIN users ub ON ub.tg_id = m.by
               LEFT JOIN users uo ON uo.tg_id = CASE WHEN m.a = :me THEN m.b ELSE m.a END
               WHERE ((m.a = :me AND m.ok_a = 0) OR (m.b = :me AND m.ok_b = 0))
                 AND NOT EXISTS (SELECT 1 FROM friends f WHERE f.a = m.a AND f.b = m.b)""", {"me": u.id})]
        with c:
            c.execute("DELETE FROM inbox WHERE tg_id=?", (u.id,))
        _seen(c, u)
        new = {"vhod": True} if vhod.on() and not vhod.member(c, u.id) else {}  # ещё не вошёл в сообщество: приложение открывает только личное
    rev = r["rev"] if r else 0
    if since is not None and since == rev:
        return {"same": True, "rev": rev, "name": u.first_name, "inbox": inbox, **new, **({"meets": meets} if meets else {})}
    return {"data": json.loads(r["data"]) if r else None, "rev": rev, "name": u.first_name, "inbox": inbox, **new, **({"meets": meets} if meets else {})}


@router.put("/state")
def put_state(body: StateIn, x_init_data: str | None = Header(default=None)):
    """Сохранить всё состояние. Если base не совпал с версией на сервере — другое устройство успело раньше:
    409 с его данными, клиент сольёт правки и пришлёт снова. Так ни одно действие не затирается."""
    u = _user(x_init_data)
    data = json.dumps(body.data, ensure_ascii=False)
    if len(data) > 300_000:
        raise HTTPException(413, "Слишком большой сад")
    with closing(_db()) as c:
        c.execute("BEGIN IMMEDIATE")  # проверка версии и запись — одним шагом
        try:
            r = c.execute("SELECT data, rev FROM state WHERE tg_id=?", (u.id,)).fetchone()
            rev = r["rev"] if r else 0
            if body.base is not None and body.base != rev:
                raise HTTPException(409, {"rev": rev, "data": json.loads(r["data"]) if r else None})
            c.execute("INSERT INTO state(tg_id, data, rev) VALUES(?, ?, 1) ON CONFLICT(tg_id) DO UPDATE "
                      "SET data=excluded.data, rev=state.rev+1, updated_at=datetime('now')", (u.id, data))
            c.commit()
        except BaseException:
            c.rollback()
            raise
    return {"ok": True, "rev": rev + 1}


class ForgetIn(BaseModel):
    sure: str = ""


# ponytail: sanctions остаются — иначе «удалил и пришёл заново» снимало бы ограничение за нарушение правил
FORGET = ("DELETE FROM members WHERE uid=:u", "DELETE FROM vhod_wait WHERE uid=:u", "DELETE FROM state WHERE tg_id=:u", "DELETE FROM users WHERE tg_id=:u",
          "DELETE FROM plays WHERE player=:u OR game_id IN (SELECT id FROM games WHERE owner=:u)",
          "DELETE FROM games WHERE owner=:u", "DELETE FROM invites WHERE owner=:u",
          "DELETE FROM friends WHERE a=:u OR b=:u", "DELETE FROM wishes WHERE a=:u OR b=:u",
          "DELETE FROM deeds WHERE a=:u OR b=:u", "DELETE FROM deed_calls WHERE by=:u OR to_id=:u",
          "DELETE FROM plot_comments WHERE owner=:u OR author=:u", "DELETE FROM plot_visits WHERE owner=:u OR guest=:u",
          "DELETE FROM inbox WHERE tg_id=:u", "DELETE FROM meets WHERE by=:u OR a=:u OR b=:u",
          "DELETE FROM help_calls WHERE to_id=:u OR via=:u OR id IN (SELECT id FROM help_asks WHERE by=:u)", "DELETE FROM help_asks WHERE by=:u",
          "DELETE FROM reminders WHERE tg_id=:u", "DELETE FROM reports WHERE by=:u",
          "DELETE FROM invited WHERE guest=:u OR inviter=:u",
          "DELETE FROM offer_replies WHERE by=:u OR offer IN (SELECT id FROM offers WHERE owner=:u)",
          "DELETE FROM offer_who WHERE uid=:u OR offer IN (SELECT id FROM offers WHERE owner=:u)",
          "DELETE FROM offers WHERE owner=:u", "DELETE FROM offer_seen WHERE uid=:u OR owner=:u", "DELETE FROM mood_ask WHERE tg_id=:u", "DELETE FROM mood_no WHERE tg_id=:u",
          "DELETE FROM predl_ans WHERE uid=:u OR pid IN (SELECT id FROM predl WHERE by=:u)", "DELETE FROM predl WHERE by=:u",
          "DELETE FROM subs WHERE uid=:u", "DELETE FROM opros_golos WHERE uid=:u", "DELETE FROM opros_strana WHERE uid=:u",
          "DELETE FROM visit_days WHERE tg_id=:u", "DELETE FROM sources WHERE tg_id=:u")


async def forget(uid: int) -> None:
    """Стереть всё о человеке: сад, участок, мосты (у друзей они тоже исчезают), партии, обмен, ситуации.
    Посты ситуаций на голосовании удаляются из канала, подпись под принятыми снимается."""
    from . import db as old, nunu_admin, nunu_subs
    with closing(_db()) as c:
        subs = c.execute("SELECT * FROM subs WHERE uid=?", (uid,)).fetchall() if c.execute(
            "SELECT 1 FROM sqlite_master WHERE name='subs'").fetchone() else []
    posts = [m for r in subs if r["status"] in nunu_subs.OPEN for m in (r["poll"], r["post"]) if m]
    if posts and config.CHANNEL_ID:
        bot = nunu_subs._bot()
        try:
            for m in posts:
                try:
                    await bot.delete_message(config.CHANNEL_ID, m)
                except Exception:
                    pass
        finally:
            await bot.session.close()
    idxs = [r["idx"] for r in subs if r["idx"] is not None]
    if idxs:
        nunu_admin.unsign(idxs, "Автор удалил свои данные: подпись снята")
    with closing(_db()) as c, c:
        have = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "offer_photos" in have:
            from . import obmen
            obmen.drop_photos(c, uid)
        for q in FORGET:
            if q.split()[2] in have:  # таблицы обмена, настроения и ситуаций создают свои модули
                c.execute(q, {"u": uid})
    try:
        old.delete_user(uid)  # старая часть бота (анкета, лайки) в suisai.db
    except Exception as e:
        log.warning("forget: suisai.db: %s", e)


class HitIn(BaseModel):
    src: str
    door: str


@router.post("/hit")
def hit(body: HitIn):
    """Открыли дверь (можно без входа): +1 к счётчику метки за день. Людей не храним."""
    sv = src_of(f"{body.src}:{body.door}")
    if not sv:
        raise HTTPException(422, "Неизвестная метка")
    with closing(_db()) as c, c:
        c.execute("""INSERT INTO hits(day, src, door, n) VALUES(date('now'),?,?,1)
                     ON CONFLICT(day, src, door) DO UPDATE SET n = n + 1""", sv)
    return {"ok": True}


@router.post("/forget")
async def post_forget(body: ForgetIn, x_init_data: str | None = Header(default=None)):
    """Кнопка «Удалить мои данные» в Настройках. Защита от случайного нажатия — слово «удалить»."""
    u = _user(x_init_data)
    if body.sure.strip().lower() not in ("удалить", "видалити", "delete"):  # слово на языке игры
        raise HTTPException(400, "Напиши «удалить», чтобы подтвердить")
    await forget(u.id)
    return {"ok": True}


GAMES_DAY = 30  # новых партий в сутки на человека


def _emoji(t: str) -> bool:
    return 0 < len(t) <= 12 and not any(ch.isalnum() or ch in "<>&\"'" for ch in t)


def _swaps(w: dict[int, Swap] | None, n: int) -> dict:
    """Свои ситуации вместо карточек: чистим и проверяем, ключи — строки, как в JSON."""
    out = {}
    for k, x in (w or {}).items():
        q, o, e = x.q.strip()[:300], [t.strip()[:80] for t in x.o], [t.strip() for t in x.e]
        if not (0 <= k < n and q and 2 <= len(o) <= 4 and all(o) and len(set(o)) == len(o) == len(e)
                and all(map(_emoji, e))):
            raise HTTPException(422, "Своя ситуация: нужен вопрос и от двух до четырёх разных ответов с картинками")
        out[str(k)] = {"q": q, "o": o, "e": e}
    return out


def _adds(w: dict[int, Add] | None, n: int, swaps: dict) -> dict:
    """Свои ответы к карточкам игры; в своей ситуации ответы и так свои."""
    out = {}
    for k, x in (w or {}).items():
        t, e = x.t.strip()[:80], x.e.strip()
        if not (0 <= k < n and str(k) not in swaps and t and _emoji(e)):
            raise HTTPException(422, "Свой ответ: нужны слова и картинка")
        out[str(k)] = {"t": t, "e": e}
    return out


def _fit(answers: list, swaps: dict, adds: dict, adds2: dict) -> None:
    """Номер ответа должен существовать: в своей ситуации их меньше, 7 и 8 — только там, где свой ответ дописан."""
    for k, a in enumerate(answers):
        w = swaps.get(str(k))
        if w and (isinstance(a, list) or a != PASS and a >= len(w["o"])):
            raise HTTPException(422, "Такого ответа в своей ситуации нет")
        for x in a if isinstance(a, list) else [a]:
            if x == OWN and str(k) not in adds or x == OWN2 and str(k) not in adds2:
                raise HTTPException(422, "Такого ответа в карточке нет")


def _afloat(c: sqlite3.Connection, uid: int) -> int:
    """Сколько бутылок человека ещё можно выловить."""
    return c.execute("""SELECT COUNT(*) FROM games g WHERE g.owner = ? AND g.bottle = 1 AND g.reported IS NULL
        AND (SELECT COUNT(*) FROM plays p WHERE p.game_id = g.id) < ?""", (uid, BOTTLE_CATCHES)).fetchone()[0]


@router.post("/game")
async def new_game(body: GameIn, x_init_data: str | None = Header(default=None)):
    u = _user(x_init_data)
    if body.mode not in ("pair", "duo", "hero") or not 0 <= body.seed < 2000 * 36 ** 4 or (body.bottle and body.mode != "hero"):
        raise HTTPException(422, "Такой беседы нет")
    if body.lv is not None and body.lv not in (0, 1, 2, 3, 9):
        raise HTTPException(422, "Неизвестная ступень")
    if body.mode == "pair":  # за себя никто не отвечает; g из одних «Проехали» — ссылка для компании
        body.s, body.story = [PASS] * len(body.g), None
    s = _answers(body.s)
    g = _answers(body.g, empty_ok=body.mode == "hero", n=len(body.s))
    if (body.swaps or body.adds) and body.bottle:
        raise HTTPException(422, "В бутылке — только готовые карточки")  # незнакомцам свой текст не показываем
    swaps = _swaps(body.swaps, len(body.s))
    adds = _adds(body.adds, len(body.s), swaps)
    for a in (body.s, body.g):
        _fit(a, swaps, adds, {})
    gid = secrets.token_hex(4)
    name = body.name.strip()[:30] or u.first_name
    story = None
    if swaps or adds:
        with closing(_db()) as c:
            _muted(c, u.id)
    if body.story and body.story.q.strip() and body.story.a.strip():
        with closing(_db()) as c:
            _muted(c, u.id)
        a = body.story.a.strip()[:250]
        o = list(dict.fromkeys(x.strip()[:250] for x in body.story.o if x.strip() and x.strip() != a))[:3]
        story = json.dumps({"q": body.story.q.strip()[:400], "a": a, "real": body.story.real, "o": o,
                            "only": body.story.only}, ensure_ascii=False)
    with closing(_db()) as c, c:
        if c.execute("SELECT COUNT(*) FROM games WHERE owner=? AND created_at >= datetime('now','-1 day')",
                     (u.id,)).fetchone()[0] >= GAMES_DAY:
            raise HTTPException(429, "На сегодня бесед хватит — продолжим завтра")
        if body.bottle and _afloat(c, u.id) >= BOTTLES_SEA:
            raise HTTPException(409, "В море уже плавают три твои бутылки")
        if body.to and (body.to == u.id or not _related(c, u.id, body.to)):
            body.to = None  # партию «кому-то» — только другу с карты; ссылкой делиться можно с кем угодно
        c.execute("INSERT INTO games(id, owner, name, seed, mode, s, g, to_id, story, bottle, lv, swaps, adds) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                  (gid, u.id, name, body.seed, body.mode, s, g, body.to, story, 1 if body.bottle else None, body.lv,
                   json.dumps(swaps, ensure_ascii=False) if swaps else None,
                   json.dumps(adds, ensure_ascii=False) if adds else None))
        _seen(c, u)
        ga = _gn(c, u.id)
    if body.to:
        _bg(_notify(body.to, f"{name} {gw(ga, 'ответил', 'ответила', 'отвечает')} за тебя в JoyDAO. Ответь и ты — и откроешь, что о тебе думают 🏝"
                    if body.mode == "pair" else
                    f"{name} {gw(ga, 'прислал', 'прислала', 'шлёт')} тебе вопросы в JoyDAO. Твоя очередь 🏝", link(gid), pic="party"))
    return {"id": gid, "link": link(gid)}


def _todo(answers: str, marks: str | None) -> bool:
    """Остались ли закрытые карточки: ответы обо мне, которые я ещё не открыл."""
    m = json.loads(marks or "{}")
    return any(a != PASS and str(k) not in m for k, a in enumerate(json.loads(answers)))


def _taken(r, players: list[int], uid: int) -> bool:
    """В партии pair автор отвечал за одного человека: второй по той же ссылке не играет. Компании (одни «Проехали») можно всем."""
    return (r["mode"] == "pair" and r["owner"] != uid and uid not in players and any(a != PASS for a in json.loads(r["g"]))
            and (bool(players) or r["to_id"] not in (None, uid)))


def _view(c: sqlite3.Connection, gid: str, uid: int) -> dict:
    """Чужие ответы видит только тот, кто уже ответил сам: иначе угадывать нечестно."""
    r = c.execute("SELECT * FROM games WHERE id=?", (gid,)).fetchone()
    if not r:
        raise HTTPException(404, "Беседа не найдена")
    mine = r["owner"] == uid
    plays = c.execute("SELECT player, name, s, g, guess, mark, adds, omark, pmark FROM plays WHERE game_id=? ORDER BY created_at",
                      (gid,)).fetchall()
    played = any(p["player"] == uid for p in plays)
    out = {"id": gid, "link": link(gid), "mode": r["mode"], "seed": r["seed"], "name": r["name"], "owner": r["owner"], "gn": _gn(c, r["owner"]),
           "mine": mine, "played": played, "plays": [], "bottle": bool(r["bottle"]),
           "lv": r["lv"], "n": len(json.loads(r["s"]))}
    if r["swaps"]:
        out["swaps"] = json.loads(r["swaps"])
    pair = r["mode"] == "pair"
    if r["adds"] and (mine or played or not pair):  # в pair свой ответ автора — уже то, что он думает о друге
        out["adds"] = json.loads(r["adds"])
    if _taken(r, [p["player"] for p in plays], uid):
        out["taken"] = True
    M = lambda p: {"om": json.loads(p["omark"] or "{}"), "pm": json.loads(p["pmark"] or "{}")} if pair else {}  # noqa: E731
    if mine or played:
        out |= {"s": json.loads(r["s"]), "g": json.loads(r["g"])}
    if mine and r["bottle"] and r["reported"]:
        out["back"] = True  # своя бутылка больше не плавает
    if r["story"]:  # как поступил автор — только тем, кто уже угадал
        st = json.loads(r["story"])
        hidden = {"q": st["q"], "real": st["real"], "only": st.get("only", False)}
        if st.get("o"):  # варианты вперемешку: какой верный, не видно
            hidden["c"] = secrets.SystemRandom().sample([st["a"], *st["o"]], len(st["o"]) + 1)
        out["story"] = st if mine or played else hidden
    if played:
        me = next(p for p in plays if p["player"] == uid)
        out["my"] = {"name": me["name"], "s": json.loads(me["s"]), "g": json.loads(me["g"]),
                     "guess": me["guess"], "mark": me["mark"], **({"adds": json.loads(me["adds"])} if me["adds"] else {}), **M(me)}
        if r["bottle"]:
            out["my"]["wish"] = _wish(c, uid, r["owner"])
    if mine:
        out["plays"] = [{"id": p["player"], "name": p["name"], "gn": _gn(c, p["player"]), "s": json.loads(p["s"]), "g": json.loads(p["g"]),
                         "guess": p["guess"], "mark": p["mark"], **({"adds": json.loads(p["adds"])} if p["adds"] else {}), **M(p),
                         **({"wish": _wish(c, uid, p["player"])} if r["bottle"] else {})} for p in plays]
    return out


@router.get("/game/{gid}")
def get_game(gid: str, x_init_data: str | None = Header(default=None)):
    from . import vhod
    u = _user(x_init_data)
    with closing(_db()) as c:
        v = _view(c, gid, u.id)
        if v.get("taken") and not v["bottle"] and not vhod.member(c, u.id):
            vhod.admit(c, u.id, "friend")  # пришёл по ссылке друга, но место в беседе занято: вход всё равно открыт
        return v


@router.post("/game/{gid}/play")
async def play(gid: str, body: PlayIn, x_init_data: str | None = Header(default=None)):
    u = _user(x_init_data)
    with closing(_db()) as c:
        r = c.execute("SELECT owner, mode, story, bottle, s, g, to_id, swaps, adds FROM games WHERE id=?", (gid,)).fetchone()
        if not r:
            raise HTTPException(404, "Беседа не найдена")
        if r["owner"] == u.id:
            raise HTTPException(409, "Это твои вопросы")
        if _taken(r, [p[0] for p in c.execute("SELECT player FROM plays WHERE game_id=?", (gid,))], u.id):
            raise HTTPException(409, "Эта беседа — для другого друга")
        pair = r["mode"] == "pair"
        if pair:
            body.s = [PASS] * len(json.loads(r["s"]))
            if c.execute("SELECT 1 FROM plays WHERE game_id=? AND player=?", (gid, u.id)).fetchone():
                return _view(c, gid, u.id)  # ответы уже открыты — переписать их нельзя
        a_s = _answers(body.s, empty_ok=r["mode"] == "hero", n=len(json.loads(r["s"])))
        a_g = _answers(body.g, n=len(json.loads(r["s"])))
        swaps, own = json.loads(r["swaps"] or "{}"), json.loads(r["adds"] or "{}")
        adds = {} if r["mode"] == "hero" else _adds(body.adds, len(json.loads(r["s"])), swaps)
        if adds:
            _muted(c, u.id)
        _fit(body.s, swaps, own, adds)
        _fit(body.g, swaps, {} if pair else own, adds if pair else {})  # автор чужого своего ответа не видел — за него так не ответить
        guess = (body.guess or "").strip()[:250] if r["story"] and _level(c, u.id) < 2 else ""
        st = json.loads(r["story"]) if r["story"] else {}
        auto = 2 if guess and guess == st.get("a") else 0 if guess in (st.get("o") or []) else None
        name = body.name.strip()[:30] or u.first_name
        first = not c.execute("SELECT 1 FROM plays WHERE game_id=? AND player=?", (gid, u.id)).fetchone()
        with c:
            c.execute("INSERT OR REPLACE INTO plays(game_id, player, name, s, g, guess, mark, adds) VALUES(?,?,?,?,?,?,?,?)",
                      (gid, u.id, name, a_s, a_g, guess or None, auto,
                       json.dumps(adds, ensure_ascii=False) if adds else None))
        view = _view(c, gid, u.id)
        pic = "bottle" if r["bottle"] else "guess" if pair or guess else bridge_pic(c, u.id, r["owner"])
        _seen(c, u)
        ga = _gn(c, u.id)
    V = lambda m, f, n: gw(ga, m, f, n)  # noqa: E731 — слово в роде того, кто сыграл
    text = (V(f"Твою бутылку выловил {name} 🍾 Посмотри, как он тебя понял",
              f"Твою бутылку выловила {name} 🍾 Посмотри, как она тебя поняла",
              f"{name}: твою бутылку выловили 🍾 Посмотри, как тебя поняли") if r["bottle"]
            else V(f"{name} разобрал твою ситуацию и {'понял тебя' if auto else 'понял по-своему'} 🌉",
                   f"{name} разобрала твою ситуацию и {'поняла тебя' if auto else 'поняла по-своему'} 🌉",
                   f"{name}: ответ на твою ситуацию — {'понято' if auto else 'понято по-своему'} 🌉") if auto is not None
            else f"{name} {V('ответил', 'ответила', 'отвечает')} в JoyDAO на твою ситуацию. "
                 f"Отметь, {V('понял ли', 'поняла ли', 'понято ли')} ✍️" if guess
            else f"{name} {V('ответил', 'ответила', 'отвечает')} за тебя в JoyDAO. Открой карточки и посмотри, что о тебе думают 🌉" if pair
            else f"{name} {V('ответил', 'ответила', 'отвечает')} в JoyDAO. Посмотри ваш мост 🌉")
    if first:  # повторный ответ того же игрока — без нового сообщения
        _bg(_notify(r["owner"], text, link(f"{gid}_{u.id}"), pic=pic))  # сразу мост с ответившим
    return view


@router.post("/game/{gid}/mark")
async def mark(gid: str, body: MarkIn, x_init_data: str | None = Header(default=None)):
    """Автор своей ситуации отмечает догадку друга: понял — доска мосту, почти — верёвочка."""
    u = _user(x_init_data)
    if body.mark not in (0, 1, 2):
        raise HTTPException(422, "Отметка 0, 1 или 2")
    with closing(_db()) as c:
        r = c.execute("SELECT owner FROM games WHERE id=?", (gid,)).fetchone()
        if not r or r["owner"] != u.id:
            raise HTTPException(404, "Беседа не найдена")
        with c:
            n = c.execute("UPDATE plays SET mark=? WHERE game_id=? AND player=? AND guess IS NOT NULL AND mark IS NULL",
                          (body.mark, gid, body.player)).rowcount
        ga, gp = _gn(c, u.id), _gn(c, body.player)
    if n:
        m_, f_, n_ = [("понял по-своему", "поняла по-своему", "понято по-своему"), ("почти понял", "почти поняла", "почти понято"),
                      ("понял", "поняла", "понято")][body.mark]
        word = gw(gp, "ты " + m_, "ты " + f_, n_)
        _bg(_notify(body.player, f"{u.first_name} {gw(ga, 'отметил', 'отметила', 'отмечает')} твой ответ: {word} 🌉", link(gid), pic="guess"))
    return {"ok": bool(n)}


@router.post("/game/{gid}/open")
async def open_cards(gid: str, body: OpenIn, x_init_data: str | None = Header(default=None)):
    """Открыл карточки о себе: понял друг или не совсем, и как на самом деле. Когда открыто всё — считаем доски:
    поняли оба — доска, один — верёвочка (полдоски)."""
    u = _user(x_init_data)
    with closing(_db()) as c, c:
        c.execute("BEGIN IMMEDIATE")
        r = c.execute("SELECT owner, mode, s, g, swaps FROM games WHERE id=?", (gid,)).fetchone()
        own = bool(r) and r["owner"] == u.id
        pid = body.player if own else u.id
        p = c.execute("SELECT * FROM plays WHERE game_id=? AND player=?", (gid, pid)).fetchone() if r and r["mode"] == "pair" else None
        if not p or not own and body.player != r["owner"]:
            raise HTTPException(404, "Беседа не найдена")
        col, about = ("omark", p["g"]) if own else ("pmark", r["g"])  # ответы обо мне
        A, swaps, old = json.loads(about), json.loads(r["swaps"] or "{}"), json.loads(p[col] or "{}")
        g_other = r["g"] if own else p["g"]  # ответы обо втором
        todo, quiet = _todo(about, p[col]), _level(c, u.id) >= 2  # quiet — ограничение за нарушения: слова не показываем
        for k, x in body.marks.items():
            top = len(swaps[str(k)]["o"]) if str(k) in swaps else PASS
            if not 0 <= k < len(A) or A[k] == PASS or x.m not in (0, 2) or x.r is not None and not 0 <= x.r < top:
                raise HTTPException(422, "Такой карточки нет")
            t = "" if quiet else (x.t or "").strip()[:120]
            if str(k) not in old:  # открытую карточку не переписать: друг её уже видел
                old[str(k)] = {"m": x.m} | ({} if x.m else ({"t": t} if t else {"r": x.r} if x.r is not None else {}))
        c.execute(f"UPDATE plays SET {col}=? WHERE game_id=? AND player=?", (json.dumps(old, ensure_ascii=False), gid, pid))
        done = todo and not _todo(about, json.dumps(old))
        if done:
            p = c.execute("SELECT omark, pmark FROM plays WHERE game_id=? AND player=?", (gid, pid)).fetchone()
            n = sum(m["m"] == 2 for x in p for m in json.loads(x or "{}").values()) / 2
            c.execute("UPDATE plays SET boards=? WHERE game_id=? AND player=?", (n, gid, pid))
        total, ga = _pair_boards(c, u.id, body.player), _gn(c, u.id)
        pic = bridge_pic(c, u.id, body.player)
    if done and (own or not _todo(g_other, p["omark"])):  # тому, кто своё уже открыл и ждёт; автору, ещё не открывшему, бот писал, когда друг ответил
        _bg(_notify(body.player, f"{u.first_name} {gw(ga, 'открыл', 'открыла', 'открывает')} твои ответы. Посмотри, что совпало, и ваш мост 🌉", link(gid if own else f"{gid}_{u.id}"), pic=pic))
    return {"ok": True, "total": total}


def _bg(coro) -> None:
    """Не ждём Telegram: ответ игроку не должен висеть, пока бот шлёт сообщение."""
    t = asyncio.get_running_loop().create_task(coro)
    _tasks.add(t)
    t.add_done_callback(_tasks.discard)


class BoardsIn(BaseModel):
    friend: int
    n: float


@router.post("/game/{gid}/boards")
def boards(gid: str, body: BoardsIn, x_init_data: str | None = Header(default=None)):
    """Доски моста за партию считает клиент (зоны ответов живут в карточках на странице).
    Оба игрока видят одно и то же, поэтому пишется только первое значение."""
    u = _user(x_init_data)
    if not 0 <= body.n <= 2 * N:
        raise HTTPException(422, "Столько досок не бывает")
    with closing(_db()) as c, c:
        r = c.execute("SELECT owner, mode FROM games WHERE id=?", (gid,)).fetchone()
        if not r or r["owner"] not in (u.id, body.friend):
            raise HTTPException(404, "Беседа не найдена")
        player = body.friend if r["owner"] == u.id else u.id
        if r["mode"] != "pair":  # там доски считает сервер, когда карточки открыты
            c.execute("UPDATE plays SET boards=? WHERE game_id=? AND player=? AND boards IS NULL",
                      (body.n, gid, player))
        return {"ok": True, "total": _pair_boards(c, u.id, body.friend)}


def _pair_boards(c: sqlite3.Connection, a: int, b: int) -> float:
    """Весь мост пары: доски всех партий (кроме бутылок), своих ситуаций и дел вместе.
    Экран итога берёт число отсюда, а не складывает сам: иначе одна партия считалась дважды."""
    s = 0.0
    for r in c.execute("""SELECT p.boards, p.mark FROM plays p JOIN games g ON g.id = p.game_id
            WHERE g.bottle IS NULL AND ((g.owner = ? AND p.player = ?) OR (g.owner = ? AND p.player = ?))""",
                       (a, b, b, a)):
        s += (r["boards"] or 0) + STORY_BOARDS.get(r["mark"], 0)
    x, y = sorted((a, b))
    d = c.execute("SELECT n FROM deeds WHERE a=? AND b=?", (x, y)).fetchone()
    return s + 3 * (d["n"] if d else 0)


def bridge_pic(c: sqlite3.Connection, a: int, b: int) -> str:
    """Картинка моста этих двоих — той ступени, что у них на карте (пороги STG в nunu.html): most1 канатный … most4 каменный."""
    n = _pair_boards(c, a, b)
    return f"most{1 + sum(n >= x for x in (10, 30, 60))}"


class DeedIn(BaseModel):
    pid: str | None = None  # id общего дела: отметят оба — доски засчитаются один раз


class PlanIn(BaseModel):
    obj: str | None = None  # предложено в гостях: у какого объекта участка друга посадить
    pid: str
    text: str
    due: str | None = None  # YYYY-MM-DD
    at: str | None = None  # HH:MM по времени того, кто зовёт
    tz: int | None = None  # его getTimezoneOffset(), минуты
    wx: dict | None = None  # заказ погоды к делу (app/nunu_wx.py): бот напишет и другу


WX_BOOL, WX_NUM, WX_STR = ("dry", "sun", "calm", "adv", "wet", "windy"), ("t", "tx", "pp", "wmax", "need", "tn", "hot"), {"ll": 60, "what": 80, "where": 60}


def _wx_clean(wx: dict) -> dict:
    """Погода к общему делу уходит в сад друга: только известные ключи (как шлёт wxOut в nunu.html)."""
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and abs(v) < 1e4
    out = {k: bool(wx[k]) for k in WX_BOOL if k in wx}
    out |= {k: wx[k] if num(wx[k]) else None for k in WX_NUM if k in wx}
    out |= {k: str(wx[k])[:n] for k, n in WX_STR.items() if isinstance(wx.get(k), str)}
    h, dw = wx.get("h"), wx.get("dw")
    if isinstance(h, list) and len(h) == 2 and all(isinstance(x, int) and 0 <= x <= 24 for x in h):
        out["h"] = h
    if isinstance(dw, list) and all(isinstance(x, int) and 0 <= x <= 6 for x in dw):
        out["dw"] = dw[:7] or None
    return out


def _related(c: sqlite3.Connection, a: int, b: int) -> bool:
    """Друзья — мост (приглашение) или хоть одна партия (не бутылка), на которую другой ответил.
    Партия с to_id без ответа связью не считается: иначе любой открыл бы себе чужой участок, прислав партию."""
    return _friends(c, a, b) or c.execute(
        "SELECT 1 FROM games g JOIN plays p ON p.game_id=g.id WHERE g.bottle IS NULL AND "
        "((g.owner=? AND p.player=?) OR (g.owner=? AND p.player=?)) LIMIT 1", (a, b, b, a)).fetchone() is not None


@router.post("/friend/{fid}/deed")
async def deed(fid: int, body: DeedIn | None = None, x_init_data: str | None = Header(default=None)):
    """Сделали дело вместе в жизни: +3 доски общему мосту (одно дело — один раз, даже если отметили оба)."""
    u = _user(x_init_data)
    a, b = sorted((u.id, fid))
    if body and body.pid:  # исход для доверия: «Получилось»; второму — «А у тебя как?»
        from . import doverie
        for to, t, btns in doverie.mark(u.id, fid, body.pid[:16], "ok")[1]:
            _bg(_notify(to, t, link("garden"), pic="joint", btns=btns))
    with closing(_db()) as c, c:
        if body and body.pid:
            try:
                c.execute("INSERT INTO deed_ids(pid) VALUES(?)", (body.pid[:16],))
            except sqlite3.IntegrityError:
                return {"ok": True, "counted": False}
        c.execute("INSERT INTO deeds(a, b, n) VALUES(?,?,1) ON CONFLICT(a, b) DO UPDATE SET n=n+1", (a, b))
    return {"ok": True, "counted": True}


@router.post("/friend/{fid}/plan")
async def plan_deed(fid: int, body: PlanIn, x_init_data: str | None = Header(default=None)):
    """Общее дело: другу — сообщение от бота и то же семя в его сад (появится при следующем открытии игры)."""
    u = _user(x_init_data)
    text, due = body.text.strip()[:300], (body.due or "")[:10] or None
    if not text or not body.pid.strip():
        raise HTTPException(422, "Пустое дело")
    with closing(_db()) as c:
        if not _related(c, u.id, fid):
            raise HTTPException(404, "Друг не найден")
        _muted(c, u.id)
        here = _plot_obj(c, fid, body.obj) if body.obj and not (_owner_state(c, fid).get("nunu-prefs") or {}).get("visitClosed") else None
        seed = deed_seed(text, body.pid.strip()[:16], u.id, u.id, u.first_name) | {
            "due": due, "at": (body.at or "")[:5] or None, "tz": body.tz}
        if body.wx:  # общее дело — общая погода
            seed["wx"] = _wx_clean(body.wx)
        if here and "x" in here:  # семя встанет у этого объекта на участке друга
            seed["loc"] = {"x": here["x"] + (here.get("w") or 0) / 2, "y": here["y"] + (here.get("h") or 0) / 2,
                           "o": here["id"], "dx": 0, "dy": 0}
        with c:
            c.execute("INSERT INTO inbox(tg_id, seed) VALUES(?, ?)", (fid, json.dumps(seed, ensure_ascii=False)))
            c.execute("INSERT OR REPLACE INTO deed_calls(pid, by, to_id, text) VALUES(?,?,?,?)", (seed["pid"], u.id, fid, text))
        _seen(c, u)
        gf = _gn(c, fid)
    at = f" — на твоём участке у «{here.get('n', '')}»" if here else ""
    from . import doverie
    _bg(_notify(fid, f"{u.first_name} зовёт тебя на общее дело 🤝{at}\nДоверие: {doverie.of(u.id)}\n\n{text}\n\nОно уже в твоём саду. "
                     f"Когда сделаете, отметьте «{gw(gf, 'Так и сделал', 'Так и сделала', 'Получилось')}» — ваш мост получит +3 доски", link("plot" if here else "garden"), pic="joint",
                     btns=[("🤝 Принимаю", f"jd:y:{seed['pid']}"), ("Не сейчас", f"jd:n:{seed['pid']}")]))
    return {"ok": True}


def deed_seed(text: str, pid: str, by: int, fid: int, fname: str) -> dict:
    """Семя общего дела для сада: с кем (fid, fname) и кто позвал (by). Один pid у обоих — доски засчитаются один раз."""
    return {"c": "Удиви себя", "q": f"Общее дело · вдвоём: я и {fname[:30]}", "r": text, "z": -1,
            "d": date.today().isoformat(), "due": None, "at": None, "tz": None, "life": None, "mine": False, "step": 1,
            "with": fname[:30], "fid": fid, "by": by, "pid": pid}


def deed_answer(data: str, uid: int) -> tuple[str, tuple[int, str] | None]:
    """Кнопка под приглашением на общее дело: «Принимаю» / «Не сейчас».
    Ответ — строчка тому, кто нажал, и сообщение автору дела (один раз: повторное нажатие автору не пишет)."""
    yes, pid = data.startswith("jd:y:"), data[5:]
    with closing(_db()) as c, c:
        r = c.execute("SELECT * FROM deed_calls WHERE pid=? AND to_id=?", (pid, uid)).fetchone()
        if not r:
            return "Это дело уже не найти — загляни в сад 🌱", None
        first = c.execute("UPDATE deed_calls SET ans=? WHERE pid=? AND to_id=? AND ans IS NULL",
                          ("y" if yes else "n", pid, uid)).rowcount
        if first and yes and r["seed"]:  # обмен: в сад принявшего дело попадает только сейчас
            c.execute("INSERT INTO inbox(tg_id, seed) VALUES(?, ?)", (uid, r["seed"]))
        nm = lambda x: (c.execute("SELECT name FROM users WHERE tg_id=?", (x,)).fetchone() or {"name": "Друг"})["name"]  # noqa: E731
        by_name, me = nm(r["by"]), nm(uid)
        g = _gn(c, uid)
    if yes:
        reply = f"Договорились 🤝 {by_name} узнает. Дело в твоём саду — когда сделаете, отметьте его там."
        note = (f"{me} {gw(g, 'принял', 'приняла', 'принимает')} общее дело 🤝\n\n«{r['text']}»\n\n"
                "Когда сделаете, отметьте в саду — ваш мост получит +3 доски.")
    else:
        reply = f"Хорошо, {by_name} узнает, что пока не выходит." + ("" if r["seed"] else " Дело останется в саду — вдруг получится.")
        note = f"{me}: пока не выходит 🙏\n\n«{r['text']}»\n\nМожно предложить другой день."
    return reply, (r["by"], note) if first else None


_MONTHS = ("января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября",
           "ноября", "декабря")


def _ru_date(iso: str) -> str:
    try:
        d = date.fromisoformat(iso)
    except ValueError:
        return iso
    return f"{d.day} {_MONTHS[d.month - 1]}"


@router.post("/invite")
def invite(plot: int = 0, x_init_data: str | None = Header(default=None)):
    """Позвать друга: сначала он приходит на карту, потом вы вместе играете.
    plot=1 — «в гости»: хвост «p» в id, открывший сразу попадает на участок позвавшего."""
    u = _user(x_init_data)
    iid = "i" + secrets.token_hex(4) + ("p" if plot else "")
    with closing(_db()) as c, c:
        c.execute("INSERT INTO invites(id, owner) VALUES(?, ?)", (iid, u.id))
        _seen(c, u)
    return {"id": iid, "link": link(iid)}


@router.get("/invite/{iid}")
def invite_info(iid: str, x_init_data: str | None = Header(default=None)):
    """18.12 Кто зовёт — для экрана согласия перед мостом: имя, доверие, уже ли мост."""
    from . import doverie
    u = _user(x_init_data)
    with closing(_db()) as c:
        r = c.execute("SELECT i.owner, u.name FROM invites i LEFT JOIN users u ON u.tg_id=i.owner WHERE i.id=?", (iid,)).fetchone()
        if not r:
            raise HTTPException(404, "Приглашение не найдено")
        a, b = sorted((u.id, r["owner"]))
        known = r["owner"] == u.id or bool(c.execute("SELECT 1 FROM friends WHERE a=? AND b=?", (a, b)).fetchone())
        return {"name": r["name"] or "Друг", "gn": _gn(c, r["owner"]), "trust": doverie.line(doverie.trust(c, r["owner"])),
                "known": known, "plot": iid.endswith("p")}


@router.post("/invite/{iid}/accept")
async def accept(iid: str, x_init_data: str | None = Header(default=None)):
    """Друг открыл приглашение: между островами канатный мост, позвавшему — сообщение.
    ponytail: одно приглашение могут принять многие (ссылку переслали в чат) — это и хорошо."""
    u = _user(x_init_data)
    with closing(_db()) as c:
        r = c.execute("SELECT owner FROM invites WHERE id=?", (iid,)).fetchone()
        if not r:
            raise HTTPException(404, "Приглашение не найдено")
        if r["owner"] == u.id:
            return {"friend": None}
        a, b = sorted((u.id, r["owner"]))
        with c:
            new = c.execute("INSERT OR IGNORE INTO friends(a, b) VALUES(?, ?)", (a, b)).rowcount
            if new and c.execute("SELECT COUNT(*) FROM friends WHERE a=:g OR b=:g", {"g": u.id}).fetchone()[0] == 1:
                # первый мост гостя — значит, в игру его привёл этот человек
                c.execute("INSERT OR IGNORE INTO invited(guest, inviter) VALUES(?, ?)", (u.id, r["owner"]))
        _seen(c, u)
        n = c.execute("SELECT name FROM users WHERE tg_id=?", (r["owner"],)).fetchone()
        gr, ga = _gn(c, r["owner"]), _gn(c, u.id)
    if new:
        _bg(_notify(r["owner"], f"{u.first_name} {gw(ga, 'пришёл на твою карту', 'пришла на твою карту', 'теперь на твоей карте')} в JoyDAO. Между вами канатный мост — "
                                "начните беседу 🏝", f"https://t.me/{config.BOT_USERNAME}/{config.NUNU_APP}", pic="most1"))
    return {"friend": {"id": r["owner"], "name": n["name"] if n else "Друг", "gn": gr}}


class MeetIn(BaseModel):
    other: int


@router.post("/friend/{fid}/meet")
async def meet(fid: int, body: MeetIn, x_init_data: str | None = Header(default=None)):
    """Позвать двух своих друзей друг к другу. У двоих с общим другом больше шансов сойтись (Granovetter 1973).
    Ответ всегда одинаковый: позвавший не узнаёт, были ли они уже знакомы, — чужие связи не раскрываем.
    ponytail: одну пару один человек зовёт один раз (UNIQUE) — защита от спама; повтор молча ничего не шлёт."""
    u = _user(x_init_data)
    a, b = sorted((fid, body.other))
    with closing(_db()) as c:
        if a == b or u.id in (a, b) or not (_friends(c, u.id, a) and _friends(c, u.id, b)):
            raise HTTPException(404, "Друг не найден")
        with c:
            notes = meet_call(c, u.id, u.first_name, a, b)
        _seen(c, u)
    for to, text, kw in notes:
        _bg(_notify(to, text, kw.pop("url"), **kw))
    return {"ok": True}


def meet_call(c: sqlite3.Connection, by_id: int, by_name: str, a: int, b: int) -> list:
    """Приглашение познакомиться двоим (a < b): вести для _notify — (кому, текст, kw с url). Уже друзья или уже звали — пусто."""
    mid = "m" + secrets.token_hex(4)
    if _friends(c, a, b) or not c.execute("INSERT OR IGNORE INTO meets(id, by, a, b) VALUES(?,?,?,?)", (mid, by_id, a, b)).rowcount:
        return []
    names = {r["tg_id"]: r["name"] for r in c.execute("SELECT tg_id, name FROM users WHERE tg_id IN (?, ?)", (a, b))}
    by, out = html.escape(by_name), []
    for me, other in ((a, b), (b, a)):
        n = html.escape(names.get(other, "Друг"))
        out.append((me, f"🌉 <b>{by} знакомит вас: ты и {n}.</b>\n\n"
                        f"{by} дружит с вами обоими в JoyDAO и думает, что вам будет интересно вместе.\n\n"
                        f"Нажми «Принять знакомство». Когда {n} тоже примет, между вашими островами появится мост — "
                        "сможете понимать друг друга и делать дела вместе.",
                    {"url": link(mid), "html": True, "pic": "meet",
                     "btns": [("🤝 Принять знакомство", f"mt:y:{mid}"), ("Позже", f"mt:n:{mid}")]}))
    return out


def meet_ok(mid: str, uid: int, first_name: str) -> tuple[dict | None, list]:
    """Принять знакомство (из игры или кнопкой в боте). Мост — только когда приняли оба.
    Ответ: (что вернуть игре или None — приглашения нет, вести для _notify: (кому, текст, ссылка, kw))."""
    with closing(_db()) as c:
        r = c.execute("SELECT by, a, b, ok_a, ok_b FROM meets WHERE id=?", (mid,)).fetchone()
        if not r or uid not in (r["a"], r["b"]):
            return None, []
        col, other = ("ok_a", r["b"]) if uid == r["a"] else ("ok_b", r["a"])
        both = bool(r["ok_b"] if uid == r["a"] else r["ok_a"])
        with c:
            c.execute(f"UPDATE meets SET {col}=1 WHERE id=?", (mid,))
            new = c.execute("INSERT OR IGNORE INTO friends(a, b) VALUES(?, ?)", (r["a"], r["b"])).rowcount if both else 0
        n = c.execute("SELECT name FROM users WHERE tg_id=?", (other,)).fetchone()
        go, gb = _gn(c, other), _gn(c, r["by"])
    on = n["name"] if n else "Друг"
    notes = []
    if new:  # и тому, кто знакомил: иначе он не узнает — чужой мост на его карте не виден
        notes.append((r["by"], f"{first_name} и {on} теперь на одном мосту 🌉 "
                               f"Ты их {gw(gb, 'познакомил', 'познакомила', 'знакомишь')}.", link(), {"pic": "most1"}))
        # ссылка с тем же приглашением: повторное принятие ничего не меняет и открывает карту на этом мосту
        for to, nm in ((other, first_name), (uid, on)):
            notes.append((to, f"🌉 <b>Мост готов: ты и {html.escape(nm)}.</b>\nНачните первую беседу на взаимопонимание.",
                          link(mid), {"pic": "most1", "html": True, "open": f"Открыть мост: {nm}"}))
    return {"friend": {"id": other, "name": on, "gn": go}, "bridge": both}, notes


@router.post("/meet/{mid}/accept")
async def meet_accept(mid: str, x_init_data: str | None = Header(default=None)):
    """Мост между двумя друзьями общего друга — только когда приглашение открыли оба."""
    u = _user(x_init_data)
    res, notes = meet_ok(mid, u.id, u.first_name)
    if res is None:
        raise HTTPException(404, "Приглашение не найдено")
    with closing(_db()) as c:
        _seen(c, u)
    for to, text, url, kw in notes:
        _bg(_notify(to, text, url, **kw))
    return res


def meet_button(data: str, uid: int, first_name: str) -> tuple[str, list]:
    """Кнопки под приглашением в боте: «🤝 Принять знакомство» / «Позже». Ответ — строчка нажавшему и вести."""
    mid = data[5:]
    if data.startswith("mt:n:"):
        return "Хорошо. Приглашение подождёт: оно откроется при следующем входе в JoyDAO.", []
    res, notes = meet_ok(mid, uid, first_name)
    if res is None:
        return "Это приглашение уже не найти — загляни в JoyDAO 🏝", []
    if res["bridge"]:
        return ("" if notes else f"Мост уже готов: ты и {res['friend']['name']} 🌉"), notes
    return f"Готово 🤝 Ждём, когда {res['friend']['name']} тоже примет: тогда появится мост, и я напишу.", notes


def _friends(c: sqlite3.Connection, a: int, b: int) -> bool:
    a, b = sorted((a, b))
    return c.execute("SELECT 1 FROM friends WHERE a=? AND b=?", (a, b)).fetchone() is not None


def _wish(c: sqlite3.Connection, me: int, other: int) -> dict:
    """Взаимная бутылка: мост, только если оба захотели."""
    q = "SELECT 1 FROM wishes WHERE a=? AND b=?"
    return {"me": bool(c.execute(q, (me, other)).fetchone()), "them": bool(c.execute(q, (other, me)).fetchone()),
            "friends": _friends(c, me, other)}


@router.get("/bottle")
def catch(x_init_data: str | None = Header(default=None)):
    """Выловить бутылку: чужая, не друга, ещё не выловленная мной, без жалоб; реже ловленные — раньше."""
    u = _user(x_init_data)
    with closing(_db()) as c:
        _seen(c, u)
        r = c.execute("""SELECT g.id FROM games g
            WHERE g.bottle = 1 AND g.reported IS NULL AND g.owner != :me
              AND NOT EXISTS (SELECT 1 FROM plays p WHERE p.game_id = g.id AND p.player = :me)
              AND NOT EXISTS (SELECT 1 FROM friends f WHERE (f.a = :me AND f.b = g.owner) OR (f.b = :me AND f.a = g.owner))
              AND (SELECT COUNT(*) FROM plays p WHERE p.game_id = g.id) < :cap
            ORDER BY (SELECT COUNT(*) FROM plays p WHERE p.game_id = g.id), RANDOM() LIMIT 1""",
                      {"me": u.id, "cap": BOTTLE_CATCHES}).fetchone()
    return {"gid": r["id"] if r else None}


@router.get("/bottle/mine")
def my_bottles(x_init_data: str | None = Header(default=None)):
    """Свои бутылки: сколько плавает, сколько можно, кого уже выловили. Возвращённые на берег — только если их успели выловить."""
    u = _user(x_init_data)
    with closing(_db()) as c:
        rows = c.execute("""SELECT g.id, g.s, g.reported, substr(g.created_at, 1, 10) AS d,
            (SELECT COUNT(*) FROM plays p WHERE p.game_id = g.id) AS n
            FROM games g WHERE g.owner = ? AND g.bottle = 1 AND (g.reported IS NULL OR g.reported = 3)
            ORDER BY g.created_at DESC, g.rowid DESC""", (u.id,)).fetchall()
        sea = _afloat(c, u.id)
    return {"sea": sea, "max": BOTTLES_SEA, "cap": BOTTLE_CATCHES,
            "list": [{"id": r["id"], "d": r["d"], "q": len(json.loads(r["s"])), "n": r["n"],
                      "sea": not r["reported"] and r["n"] < BOTTLE_CATCHES} for r in rows if r["n"] or not r["reported"]]}


@router.post("/bottle/{gid}/back")
def bottle_back(gid: str, x_init_data: str | None = Header(default=None)):
    """«Вернуть на берег»: своя бутылка больше не ловится, ответы тех, кто успел, остаются."""
    u = _user(x_init_data)
    with closing(_db()) as c, c:
        if not c.execute("SELECT 1 FROM games WHERE id = ? AND owner = ? AND bottle = 1", (gid, u.id)).fetchone():
            raise HTTPException(404, "Бутылка не найдена")
        c.execute("UPDATE games SET reported = 3 WHERE id = ? AND reported IS NULL", (gid,))
    return {"ok": True}


class WishIn(BaseModel):
    other: int


@router.post("/bottle/{gid}/wish")
async def wish(gid: str, body: WishIn, x_init_data: str | None = Header(default=None)):
    """«Построить мост» с незнакомцем из бутылки. Оба захотели — острова на карте друг у друга."""
    u = _user(x_init_data)
    with closing(_db()) as c:
        r = c.execute("SELECT owner, bottle FROM games WHERE id=?", (gid,)).fetchone()
        player = body.other if r and r["owner"] == u.id else u.id
        ok = r and r["bottle"] and body.other != u.id and r["owner"] in (u.id, body.other) and c.execute(
            "SELECT 1 FROM plays WHERE game_id=? AND player=?", (gid, player)).fetchone()
        if not ok:
            raise HTTPException(404, "Бутылка не найдена")
        with c:
            new = c.execute("INSERT OR IGNORE INTO wishes(a, b) VALUES(?, ?)", (u.id, body.other)).rowcount
            w = _wish(c, u.id, body.other)
            if w["them"] and not w["friends"]:
                a, b = sorted((u.id, body.other))
                c.execute("INSERT OR IGNORE INTO friends(a, b) VALUES(?, ?)", (a, b))
                w["friends"] = True
        _seen(c, u)
    if not new:  # уже хотел раньше — второй раз не пишем
        return w
    if w["friends"]:
        _bg(_notify(body.other, f"Взаимная бутылка 🍾 {u.first_name} тоже захотел мост. Ваши острова теперь рядом",
                    f"https://t.me/{config.BOT_USERNAME}/{config.NUNU_APP}", pic="mutual"))
    else:
        _bg(_notify(body.other, f"{u.first_name} хочет построить с тобой мост 🍾 Захочешь тоже — острова окажутся рядом",
                    link(gid), pic="bottle"))
    return w


@router.post("/bottle/{gid}/report")
async def report(gid: str, x_init_data: str | None = Header(default=None)):
    """Жалоба: бутылка сразу перестаёт ловиться, админ-чату — сообщение."""
    u = _user(x_init_data)
    with closing(_db()) as c, c:
        r = c.execute("SELECT owner, name, story FROM games WHERE id=? AND bottle=1", (gid,)).fetchone()
        if not r:
            raise HTTPException(404, "Бутылка не найдена")
        c.execute("UPDATE games SET reported=1 WHERE id=?", (gid,))
        if r["owner"] != u.id:  # считается и в доле жалоб на автора (nunu_reports)
            c.execute("INSERT OR IGNORE INTO reports(by, uid, kind, ref, why, text) VALUES(?, ?, 'bottle', ?, '', '')", (u.id, r["owner"], gid))
    from . import nunu_reports
    with closing(_db()) as c:
        old, new, pct = nunu_reports._judge(c, r["owner"])
    if new > old:
        _bg(nunu_reports._apply(r["owner"], old, new, pct))
    if config.ADMIN_CHAT_ID:
        story = json.loads(r["story"])["q"] if r["story"] else "—"
        _bg(_notify(int(config.ADMIN_CHAT_ID), f"Жалоба на бутылку {gid} от {u.id}. Автор: {r['name']} ({r['owner']}).\n"
                                               f"Ситуация: {story}", link(gid), pic=None))
    return {"ok": True}


PLOT_B = {"house", "gazebo", "oven", "shed", "workshop", "greenhouse", "canopy", "wc", "garage"}
PLOT_G = {"bed", "warmbed", "raised", "flowers", "rockery", "compost", "tree", "fruit", "bush", "garden", "lawn", "planter", "pot"}
PLOT_W = {"path", "tiles", "gravel", "footbridge", "stream", "pond", "well", "barrel", "pipe", "gallery"}
BIG_F, BIG_T = ("rose", "peony", "mum", "sunf"), ("oak", "sak")  # что вырастает из десяти цветов и десяти деревьев
# другу отдаём вид острова, а не точный счёт: ступени те же, что у ISL_L в static/nunu.html
ISL_STEPS = {"own": (1, 5, 10, 15, 50), "fr": (1, 3, 7), "ex": (1, 3, 7, 30), "hp": (1, 3, 7), "gu": (5,)}


def _plot_done(p: dict) -> list[int]:
    """Чем заполнен участок (четыре четверти): форма, постройка, посадки, дорожка или вода."""
    m = p.get("map") if isinstance(p.get("map"), dict) else {}
    k = {o.get("k") for o in m.get("objs") or [] if isinstance(o, dict)}
    sides = p.get("sides") if isinstance(p.get("sides"), dict) else {}
    form = any(isinstance(v, dict) and str(v.get("l") or "").strip() for v in sides.values())
    return [int(form), int(bool(k & PLOT_B)), int(bool(k & PLOT_G)), int(bool(k & PLOT_W))]


def _seed_kind(s: dict) -> str:
    """Откуда семя: plan — человек задумал дело сам или с другом; story — рассказал свой случай; card — ответ на готовый вопрос партии.
    fromFriend — ситуацию написал друг, у того, кто на неё ответил, это тоже готовый вопрос."""
    if any(s.get(k) for k in ("step", "pid", "loc", "with", "fid")) or s.get("c") == "Удиви себя":
        return "plan"
    return "story" if s.get("c") == "Своя ситуация" and not s.get("fromFriend") else "card"


def _deeds(c: sqlite3.Connection, uid: int, d: dict) -> dict[str, dict]:
    """Сделанное по видам: own — свои дела («Так и сделал» в саду без друга) и свои рассказанные случаи, fr — дела с друзьями, ex — обмены, hp — помощь друзьям.
    Ключ — pid или место в саду, значение — строка deed_calls или семя: одно дело — один раз.
    «Не сейчас» и своё «Сорвалось» не считаются; просьба о помощи — заслуга того, кто помог.
    Ответы на готовые вопросы партий не считаются, даже с «Было со мной» (решение 24.12: «они не про меня»); семена остаются в саду."""
    rows = c.execute("""SELECT k.pid, k.text, k.pid GLOB 'h????????-*' AS help, k.by = :u AS mine,
        CASE WHEN k.by = :u THEN k.to_id ELSE k.by END AS other FROM deed_calls k
        JOIN deed_ids i ON i.pid = k.pid WHERE (k.by = :u OR k.to_id = :u) AND k.ans IS NOT 'n'
        AND NOT EXISTS (SELECT 1 FROM outcomes o WHERE o.pid = k.pid AND o.uid = :u AND o.res = 'fail') ORDER BY k.rowid""", {"u": uid}).fetchall()
    out: dict[str, dict] = {"own": {}, "fr": {}, "ex": {}, "hp": {}}
    seen = {r["pid"] for r in rows}
    for r in rows:
        k = "ex" if r["pid"][0] == "o" and r["text"].startswith("Обмен: ") else "fr" if not r["help"] else None if r["mine"] else "hp"
        if k:
            out[k].setdefault(r["pid"], r)
    for i, s in enumerate(d.get("nunu-seeds") or []):
        if not isinstance(s, dict) or str(s.get("pid")) in seen or (kind := _seed_kind(s)) == "card":
            continue
        life = s.get("life") if isinstance(s.get("life"), dict) else None
        if kind == "story":  # случай уже был в жизни — отметка в саду не нужна; один случай, рассказанный двоим, — один раз
            if s.get("mine") and (not life or life.get("same")):
                out["own"].setdefault("#" + str(s.get("q") or "").strip().lower(), s)
            continue
        if not (life and life.get("same")):
            continue
        shared = s.get("with") or s.get("fid")
        out["fr" if shared else "own"].setdefault(str(shared and s.get("pid") or f"#{i}"), s)
    return out


def _merits(c: sqlite3.Connection, uid: int, d: dict) -> dict:
    """За что на острове появляются рисунки (решение 24.12: у каждого действия своё место). own, fr, ex, hp — см. _deeds;
    go — у скольких друзей был на участке, gu — сколько друзей заглянули; pl — четверти участка; gl — большие цели;
    inv — пришли по приглашению, mt — познакомил, op — ответил в «Опросе доверия», big — выбранные цветы и деревья."""
    one = lambda q: c.execute(q, {"u": uid}).fetchone()[0]
    votes = c.execute("SELECT 1 FROM sqlite_master WHERE name = 'opros_golos'").fetchone()  # таблицу заводит app/opros.py
    p = d.get("nunu-prefs") if isinstance(d.get("nunu-prefs"), dict) else {}
    big = p.get("big") if isinstance(p.get("big"), dict) else {}
    pick = lambda k, ok: [x if x in ok else ok[0] for x in (big.get(k) if isinstance(big.get(k), list) else [])[:4]]
    plot = d.get("nunu-plot")
    return {**{k: len(v) for k, v in _deeds(c, uid, d).items()},
            "go": one("SELECT COUNT(*) FROM plot_visits WHERE guest = :u AND owner != :u"),
            "gu": one("SELECT COUNT(*) FROM plot_visits WHERE owner = :u AND guest != :u"),
            "pl": _plot_done(plot if isinstance(plot, dict) else {}),
            "gl": sum(1 for g in d.get("nunu-goals") or [] if isinstance(g, dict) and g.get("done") and not g.get("gone")),
            "inv": one("SELECT COUNT(*) FROM invited WHERE inviter = :u"),
            "mt": one("SELECT COUNT(*) FROM meets WHERE by = :u AND ok_a AND ok_b"),
            "op": int(bool(votes and c.execute("SELECT 1 FROM opros_golos WHERE uid = ? LIMIT 1", (uid,)).fetchone())),
            "big": {"f": pick("f", BIG_F), "t": pick("t", BIG_T)}}


@router.get("/isl/{k}")
def isl_deeds(k: str, x_init_data: str | None = Header(default=None)):
    """За что вырос рисунок на моём острове: дела, обмены, помощь, гости — от первых к последним.
    Видит только хозяин острова. t — что сделано (слова людей), w — с кем, d — дата, если она известна."""
    u = _user(x_init_data)
    with closing(_db()) as c:
        r = c.execute("SELECT data FROM state WHERE tg_id=?", (u.id,)).fetchone()
        d = json.loads(r["data"]) if r else {}
        name = lambda i: (n["name"] if (n := c.execute("SELECT name FROM users WHERE tg_id=?", (i,)).fetchone()) else None) or "Друг"
        if k in ("own", "fr", "ex", "hp"):
            seeds = {s["pid"]: s for s in d.get("nunu-seeds") or [] if isinstance(s, dict) and isinstance(s.get("pid"), str)}
            at = {o["pid"]: str(o["at"] or "")[:10] for o in c.execute(
                "SELECT pid, MIN(at) AS at FROM outcomes WHERE (uid = :u OR partner = :u) AND res != 'fail' GROUP BY pid", {"u": u.id})}
            L = []
            for pid, x in _deeds(c, u.id, d)[k].items():
                s = x if isinstance(x, dict) else seeds.get(pid) or {}
                life = s.get("life") if isinstance(s.get("life"), dict) else {}
                story = s is x and _seed_kind(s) == "story"  # у случая важно, что произошло, а не только ответ
                text = str((s.get("q") if story else s.get("r")) or s.get("q") or "") if s is x else x["text"].removeprefix("Обмен: ")
                L.append({"t": text[:160], "w": str(s.get("with") or "")[:30] if s is x else name(x["other"]),
                          "d": str(life.get("d") or at.get(pid) or (story and s.get("d")) or "")[:10]})
            return {"items": sorted(L, key=lambda x: x["d"] or "0")[:100]}  # без даты — старые, они первые
        if k == "gl":
            return {"items": [{"t": str(g.get("t") or "")[:160], "w": "", "d": ""} for g in d.get("nunu-goals") or []
                              if isinstance(g, dict) and g.get("done") and not g.get("gone")]}
        q = {"go": "SELECT owner AS a, NULL AS b, at FROM plot_visits WHERE guest = :u AND owner != :u ORDER BY at",
             "gu": "SELECT guest AS a, NULL AS b, at FROM plot_visits WHERE owner = :u AND guest != :u ORDER BY at",
             "inv": "SELECT guest AS a, NULL AS b, '' AS at FROM invited WHERE inviter = :u ORDER BY rowid",
             "mt": "SELECT a, b, '' AS at FROM meets WHERE by = :u AND ok_a AND ok_b ORDER BY rowid"}.get(k)
        if not q:
            raise HTTPException(404)
        return {"items": [{"t": "", "w": name(r["a"]) + (" · " + name(r["b"]) if r["b"] else ""), "d": str(r["at"] or "")[:10]}
                          for r in c.execute(q, {"u": u.id}).fetchmany(100)]}


def _merits_seen(m: dict) -> dict:
    """Тот же остров глазами друга: вместо счёта — последняя пройденная ступень."""
    out = {**m, **{k: max((x for x in st if x <= m[k]), default=0) for k, st in ISL_STEPS.items()}}
    n = sum(m["pl"])
    out["pl"] = [int(i < n) for i in range(4)]  # без подробностей, чего именно на участке нет
    return out | {"go": min(m["go"], 5), "gl": min(m["gl"], 7), "inv": min(m["inv"], 3), "mt": min(m["mt"], 1)}


def _island(c: sqlite3.Connection, uid: int) -> dict:
    """Сад, лес, скалы: сколько семян в каждой зоне и сколько из них взошло в жизни («так и сделал»)."""
    r = c.execute("SELECT data FROM state WHERE tg_id=?", (uid,)).fetchone()
    d = json.loads(r["data"]) if r else {}
    z, b = [0, 0, 0], [0, 0, 0]
    for s in d.get("nunu-seeds") or []:
        if isinstance(s, dict) and s.get("z") in (0, 1, 2):
            z[s["z"]] += 1
            if isinstance(s.get("life"), dict) and s["life"].get("same"):
                b[s["z"]] += 1
    out = {"island": z, "bloom": b, "isl": _merits(c, uid, d), "gn": g if (g := (d.get("nunu-prefs") or {}).get("gn")) in ("m", "f", "n") else ""}
    share = p.get("moodShare") if isinstance(p := d.get("nunu-prefs"), dict) else None
    if share or share is None:  # цвет вокруг острова друзья видят по умолчанию (23.12); False — «только мне»
        m = _mood(d, told_only=share is None)
        if m["mood"]:
            out |= m
    return out


def _mood(d: dict, told_only: bool = False) -> dict:
    """Отметки «Как ты сейчас?» за 3 дня (состояние, возраст в часах) и дела: распустилось за 14 дней, посажено за 7.
    Цвет считает страница (та же формула, что у своего острова).
    told_only — лишь отметки с v: их ставили, когда рядом было написано, что цвет видят друзья."""
    now, mood = datetime.now(timezone.utc), []
    for m in d.get("nunu-mood") or []:
        if told_only and not (isinstance(m, dict) and m.get("v")):
            continue
        try:
            age = (now - datetime.fromisoformat(str(m["t"]).replace("Z", "+00:00"))).total_seconds() / 3600
        except (KeyError, TypeError, ValueError):
            continue
        if 0 <= age < 72 and m.get("q") in (0, 1, 2, 3):
            mood.append([m["q"], round(age, 1)])
    d14, d7 = (str(date.today() - timedelta(days=n)) for n in (14, 7))
    seeds = [s for s in d.get("nunu-seeds") or [] if isinstance(s, dict)]
    act = [sum(1 for s in seeds if isinstance(s.get("life"), dict) and s["life"].get("same") and str(s["life"].get("d", "")) >= d14),
           sum(1 for s in seeds if str(s.get("d", "")) >= d7)]
    return {"mood": mood, "act": act}


# ---------- «Мой участок»: уклон по открытым данным рельефа ----------
# Open Topo Data (api.opentopodata.org): EU-DEM 25 м, иначе SRTM 30 м; публичный API — до 100 точек, 1 запрос в секунду,
# 1000 в день, CORS не обещан, поэтому ходит сервер. Модель рельефа усредняет высоту по ячейке 25–30 м: это общий
# наклон местности вокруг участка, а не микрорельеф. ponytail: кэш в памяти, до перезапуска; хватит, пока игроков мало.
_slope_cache: dict = {}
_LL = re.compile(r"(-?\d{1,2}\.\d{3,})\s*,\s*(-?\d{1,3}\.\d{3,})")
_GMAPS = re.compile(r"^https://(maps\.app\.goo\.gl|goo\.gl/maps|(www\.)?google\.[a-z.]{2,6}/maps)/")
DEM = (("eudem25m", "EU-DEM 25 м"), ("srtm30m", "SRTM 30 м"))


def _get(url: str, timeout: float = 8) -> tuple[str, bytes]:
    req = urllib.request.Request(url, headers={"User-Agent": "joydao-nunu/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.geturl(), r.read(400_000)


def _coords(q: str):
    """Координаты из «48.43, 22.71» или из ссылки Google Карт (короткую раскрываем на сервере)."""
    m = _LL.search(q)
    if m:
        return float(m[1]), float(m[2])
    if not _GMAPS.match(q):
        return None
    final, body = _get(q)
    for s in (urllib.parse.unquote(final), urllib.parse.unquote(body.decode("utf-8", "ignore"))):
        m = (re.search(r"!3d(-?\d+\.\d+)!4d(-?\d+\.\d+)", s) or re.search(r"@(-?\d+\.\d+),(-?\d+\.\d+)", s)
             or re.search(r"[?&](?:q|ll|query|center)=(-?\d+\.\d+),\+?(-?\d+\.\d+)", s))
        if m:
            return float(m[1]), float(m[2])
    return None


def slope_fit(pts: list[tuple[float, float, float]]) -> tuple[float, float, float]:
    """Плоскость z = a·восток + b·север + c методом наименьших квадратов → (уклон %, куда понижение °от севера, разброс м)."""
    n = len(pts)
    me, mn, mz = (sum(p[i] for p in pts) / n for i in range(3))
    ee = sum((p[0] - me) ** 2 for p in pts)
    nn = sum((p[1] - mn) ** 2 for p in pts)
    en = sum((p[0] - me) * (p[1] - mn) for p in pts)
    ez = sum((p[0] - me) * (p[2] - mz) for p in pts)
    nz = sum((p[1] - mn) * (p[2] - mz) for p in pts)
    d = ee * nn - en * en
    a, b = (ez * nn - nz * en) / d, (nz * ee - ez * en) / d
    rms = math.sqrt(sum((p[2] - (mz + a * (p[0] - me) + b * (p[1] - mn))) ** 2 for p in pts) / n)
    return math.hypot(a, b) * 100, (math.degrees(math.atan2(-a, -b)) + 360) % 360, rms


class SlopeIn(BaseModel):
    q: str


@router.post("/slope")
async def slope(body: SlopeIn, x_init_data: str | None = Header(default=None)):
    _user(x_init_data)
    try:
        ll = await asyncio.to_thread(_coords, body.q.strip()[:600])
    except Exception:
        ll = None
    if not ll or not (-60 <= ll[0] <= 60 and -180 <= ll[1] <= 180):
        raise HTTPException(422, "Не нашёл координаты. Нажми «Я на участке» или вставь ссылку на точку в Google Картах.")
    key = (round(ll[0], 4), round(ll[1], 4))
    if key in _slope_cache:
        return _slope_cache[key]
    grid = [(e, n) for n in (-60, -30, 0, 30, 60) for e in (-60, -30, 0, 30, 60)]  # 5×5 точек, шаг 30 м ≈ ячейка модели
    k = 111_320
    locs = "|".join(f"{ll[0] + n / k:.6f},{ll[1] + e / (k * math.cos(math.radians(ll[0]))):.6f}" for e, n in grid)
    zs, src = None, None
    for i, (ds, name) in enumerate(DEM):
        if i:
            await asyncio.sleep(1.1)  # публичный API: не чаще раза в секунду
        try:
            _, raw = await asyncio.to_thread(_get, f"https://api.opentopodata.org/v1/{ds}?locations={locs}&interpolation=bilinear")
            res = [r.get("elevation") for r in json.loads(raw).get("results", [])]
        except Exception:
            continue
        if len(res) == len(grid) and all(z is not None for z in res):
            zs, src = res, name
            break
    if not zs:
        raise HTTPException(502, "Сервис рельефа сейчас не отвечает. Попробуй позже.")
    pct, az, rms = slope_fit([(e, n, z) for (e, n), z in zip(grid, zs)])
    out = {"lat": round(ll[0], 6), "lon": round(ll[1], 6), "z": round(zs[12], 1), "pct": round(pct, 1), "az": round(az), "rms": round(rms, 1), "src": src}
    _slope_cache[key] = out
    return out


# ---------- «Мой участок»: спутниковая подложка ----------
# Esri World Imagery: публичные плитки, подпись «Esri, Maxar» на карте обязательна. Если в .env есть ESRI_KEY (ArcGIS Location
# Platform), он добавляется к запросу. Плитки кэшируются на диске — снимок участка меняется раз в годы.
# ponytail: эндпойнт без авторизации (картинки грузит <image>, заголовок не передать); ограничение — только крупные масштабы 16–20.
TILES = DB.parent / "tiles"
ESRI_TILE = "https://services.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"


# Где детального снимка нет, Esri отдаёт 200 с заглушкой «Map data not yet available» — одинаковой картинкой для любых
# плиток этого масштаба. Узнаём её по отпечатку: совпала с плиткой посреди Тихого океана или уже встречалась на другом месте →
# отвечаем 404, а клиент берёт плитку на масштаб крупнее и растягивает. ponytail: эвристика; однотонная вода тоже совпадёт — и это правильно.
_NOTILE: set = set()
_SEEN: dict = {}


async def _fetch_tile(z: int, x: int, y: int) -> bytes:
    f = TILES / str(z) / str(x) / f"{y}"
    if f.exists():
        return f.read_bytes()
    key = os.environ.get("ESRI_KEY", "")
    url = ESRI_TILE.format(z=z, x=x, y=y) + (f"?token={urllib.parse.quote(key)}" if key else "")
    try:
        _, raw = await asyncio.to_thread(_get, url, 10)
    except Exception:
        raise HTTPException(502, "Снимок сейчас недоступен")
    if not raw.startswith((b"\xff\xd8", b"\x89PNG")):
        raise HTTPException(502, "Снимок сейчас недоступен")
    if _tiles_n() < TILES_MAX:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(raw)
        _TN[0] += 1
    return raw


# ponytail: потолок по числу файлов (~25 КБ плитка → ~2,5 ГБ). Сверх него плитки отдаются, но не сохраняются.
TILES_MAX = int(os.environ.get("TILES_MAX", "100000"))
_TN: list = []


def _tiles_n() -> int:
    if not _TN:
        _TN.append(sum(1 for p in TILES.rglob("*") if p.is_file()) if TILES.exists() else 0)
    return _TN[0]


async def _is_blank(z: int, x: int, y: int, raw: bytes) -> bool:
    h = hashlib.md5(raw).hexdigest()
    if (z, "ocean") not in _SEEN:
        _SEEN[(z, "ocean")] = 1
        try:
            _NOTILE.add(hashlib.md5(await _fetch_tile(z, int(2 ** z * 40 / 360), 2 ** (z - 1))).hexdigest())
        except HTTPException:
            pass
    first = _SEEN.setdefault(h, (z, x, y))
    if first != (z, x, y):
        _NOTILE.add(h)
    return h in _NOTILE


@router.get("/tile/{z}/{x}/{y}")
async def tile(z: int, x: int, y: int):
    from fastapi.responses import Response
    if not (16 <= z <= 20 and 0 <= x < 2 ** z and 0 <= y < 2 ** z):
        raise HTTPException(404)
    raw = await _fetch_tile(z, x, y)
    if await _is_blank(z, x, y, raw):
        raise HTTPException(404, "Здесь нет снимка такой детальности")
    return Response(raw, media_type="image/png" if raw.startswith(b"\x89PNG") else "image/jpeg",
                    headers={"Cache-Control": "public, max-age=2592000"})


# Google Map Tiles API (2D, satellite): там, где у Esri только масштаб 18 (Закарпатье), у Google чёткий 20. Включается ключом
# GOOGLE_MAPS_KEY в .env (Google Cloud, API «Map Tiles API», ограничение ключа по сайту joydao.org/*). Плитки браузер берёт
# у Google сам — так велят условия Google (без кэша на нашем диске); сервер только выдаёт сеанс. Без ключа — {} и остаётся Esri.
_GSES: dict = {}


@router.get("/sat")
async def sat_src():
    key = os.environ.get("GOOGLE_MAPS_KEY", "")
    if not key:
        return {}
    if _GSES.get("exp", 0) < time.time() + 86400:
        def mk():
            req = urllib.request.Request("https://tile.googleapis.com/v1/createSession?key=" + urllib.parse.quote(key),
                                         data=json.dumps({"mapType": "satellite", "language": "ru-RU", "region": "UA"}).encode(),
                                         headers={"Content-Type": "application/json",  # ключ ограничен по сайту — называем свой сайт
                                                  "Referer": os.environ.get("WEBAPP_URL", "https://joydao.org").rstrip("/") + "/"})
            with urllib.request.urlopen(req, timeout=10) as r:
                return json.loads(r.read())
        try:
            j = await asyncio.to_thread(mk)
        except Exception as e:
            log.warning("google tiles session: %s", e)
            return {}
        _GSES.update(s=j["session"], exp=int(j.get("expiry") or time.time() + 7 * 86400))
    return {"g": {"key": key, "s": _GSES["s"]}}


@router.get("/world")
def world(x_init_data: str | None = Header(default=None)):
    """Карта: мой остров и острова тех, с кем есть хоть одна партия или приглашение.
    ponytail: всё считается на лету из games/plays; кэш, когда друзей станет сотни."""
    u = _user(x_init_data)
    with closing(_db()) as c:
        _seen(c, u)
        rows = c.execute("""SELECT g.id, g.owner, g.to_id, g.created_at, p.player, p.boards, p.created_at AS pt,
            p.guess, p.mark, g.mode, g.g, p.g AS pg, p.omark, p.pmark
            FROM games g LEFT JOIN plays p ON p.game_id = g.id
            WHERE (g.owner = :me OR g.to_id = :me OR p.player = :me) AND g.bottle IS NULL""", {"me": u.id}).fetchall()
        fr: dict[int, dict] = {}
        for r in rows:
            other = r["player"] if r["owner"] == u.id else r["owner"]
            if r["player"] is None:  # партия ещё без ответа
                other = r["to_id"] if r["owner"] == u.id else r["owner"]
            if not other or other == u.id or (r["player"] not in (None, u.id) and r["owner"] != u.id):
                continue
            f = fr.setdefault(other, {"id": other, "boards": 0.0, "turn": None, "gid": None, "last": None, "mark": None,
                                      "t": ""})
            if r["player"] is None:
                f["turn"], f["gid"] = ("them" if r["owner"] == u.id else "me"), r["id"]
            else:
                f["games"] = f.get("games", 0) + 1
                f["boards"] += (r["boards"] or 0) + STORY_BOARDS.get(r["mark"], 0)
                if r["owner"] == u.id and r["guess"] and r["mark"] is None:
                    f["mark"] = r["id"]  # друг угадывал мою ситуацию — жду отметки
                if r["mode"] == "pair" and (_todo(r["pg"], r["omark"]) if r["owner"] == u.id else _todo(r["g"], r["pmark"])):
                    f["open"] = r["id"]  # друг ответил за меня, а карточки я ещё не открыл
                if (r["pt"] or "") >= f["t"]:
                    f["last"], f["t"] = r["id"], r["pt"] or ""
        for f in fr.values():
            if f.get("open"):  # закрытые карточки обо мне — тоже мой ход, и он важнее
                f["turn"], f["gid"] = "me", f["open"]
        for r in c.execute("SELECT a, b FROM friends WHERE a=:me OR b=:me", {"me": u.id}):
            other = r["b"] if r["a"] == u.id else r["a"]
            fr.setdefault(other, {"id": other, "boards": 0.0, "turn": None, "gid": None, "last": None, "mark": None,
                                  "t": ""})
        from . import doverie, obmen, pomosh
        tk, ob = doverie.cfg(), obmen.fresh(u.id, fr)
        for f in fr.values():
            a, b = sorted((u.id, f["id"]))
            d = c.execute("SELECT n FROM deeds WHERE a=? AND b=?", (a, b)).fetchone()
            f["boards"] += 3 * (d["n"] if d else 0)
            # штампы паспорта: партии, дела, обмены. Обмен — тоже общее дело, его pid начинается с «o» (obmen.reply)
            x = c.execute("""SELECT COUNT(*) FROM deed_calls k JOIN deed_ids i ON i.pid=k.pid WHERE k.pid LIKE 'o%'
                AND k.text LIKE 'Обмен: %' AND ((k.by=? AND k.to_id=?) OR (k.by=? AND k.to_id=?))""", (a, b, b, a)).fetchone()[0]
            f["st"], f["ob"] = [f.pop("games", 0), max(0, (d["n"] if d else 0) - x), x], ob[f["id"]]
            n = c.execute("SELECT name FROM users WHERE tg_id=?", (f["id"],)).fetchone()
            f["name"] = n["name"] if n else "Друг"
            f |= _island(c, f["id"])
            f["isl"] = _merits_seen(f["isl"])
            f["trust"] = doverie.trust(c, f["id"], tk)
            del f["t"]
        # сеть приглашений в тумане: кого позвал друг и кого позвали они — только числа, без имён и id.
        # net = [у первого позванного своих позванных, у второго, …]; знакомые мне острова не повторяем
        known = {u.id, *fr}
        kids = lambda x: [r[0] for r in c.execute("SELECT guest FROM invited WHERE inviter=?", (x,)) if r[0] not in known]
        hid = 0
        for f in fr.values():
            f["net"] = [len(kids(k)) for k in kids(f["id"])]
            hid += len(f["net"]) + sum(f["net"])
        # в тумане: сколько ещё игроков в море — только число, без имён и id
        fog = c.execute("SELECT COUNT(*) FROM users WHERE tg_id != ?", (u.id,)).fetchone()[0] - len(fr) - hid
        # мосты между друзьями, которых я познакомил: о них я и так знаю (весть «теперь на одном мосту»), остальные чужие связи скрыты
        links = [[r["a"], r["b"]] for r in c.execute(
            """SELECT DISTINCT m.a, m.b FROM meets m JOIN friends f ON f.a = m.a AND f.b = m.b WHERE m.by = ?""", (u.id,))
            if r["a"] in fr and r["b"] in fr]
        # «Общие связи» (18.12, решение пользователя): предлагать только пары моих друзей, между которыми моста ещё нет
        # и которых я ещё не звал. ponytail: раскрывает, кто из моих друзей уже связан, — так просил пользователь
        ids = list(fr)
        q = ",".join("?" * len(ids))
        paired = [[r["a"], r["b"]] for r in c.execute(
            f"""SELECT a, b FROM friends WHERE a IN ({q}) AND b IN ({q})
                UNION SELECT a, b FROM meets WHERE by = ? AND a IN ({q}) AND b IN ({q})""",
            (*ids, *ids, u.id, *ids, *ids))] if len(ids) > 1 else []
        return {"me": {"id": u.id, "name": u.first_name, **_island(c, u.id), "trust": doverie.trust(c, u.id, tk)},
                "friends": sorted(fr.values(), key=lambda f: -f["boards"]), "fog": max(0, fog), "links": links,
                "paired": paired, "help": pomosh.for_map(c, u.id)}


_DAY: dict = {}


def _per_day(kind: str, uid: int, n: int) -> None:
    """Не больше n раз в сутки на человека. ponytail: в памяти, после перезапуска счёт с нуля — от спама хватает."""
    now = time.time()
    t = [x for x in _DAY.get((kind, uid), ()) if x > now - 86400]
    if len(t) >= n:
        raise HTTPException(429, "На сегодня хватит — продолжим завтра")
    _DAY[(kind, uid)] = t + [now]


def clean_jpeg(raw: bytes, side: int):
    """Пересобрать картинку в чистый RGB (без EXIF: места съёмки и прочего), не больше side px. Не картинка — ValueError."""
    from PIL import Image, ImageOps
    import io
    try:
        im = Image.open(io.BytesIO(raw))
        im.draft("RGB", (side * 2, side * 2))
        im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((side, side))
        return im
    except Exception:
        raise ValueError


class PicIn(BaseModel):
    data: str  # JPEG в base64 (телефон уже сжал до ~1000 px)


@router.put("/seedpic/{pid}")
def seedpic_put(pid: str, body: PicIn, x_init_data: str | None = Header(default=None)):
    """Своё фото к делу: бот пришлёт его в напоминании вместо картинки по умолчанию.
    Видят только хозяин и друг в общем деле; удаляется через месяц после «Так и сделал» (pic_gc)."""
    u = _user(x_init_data)
    if not PID_RE.fullmatch(pid):
        raise HTTPException(422, "Неверное семя")
    with closing(_db()) as c:
        _muted(c, u.id)
    try:
        raw = base64.b64decode(body.data.split(",")[-1], validate=True)
    except ValueError:
        raise HTTPException(422, "Не картинка")
    if not raw.startswith(b"\xff\xd8") or len(raw) > 800_000:
        raise HTTPException(422, "Нужна фотография JPEG до 800 КБ")
    try:
        im = clean_jpeg(raw, 1280)
    except ValueError:
        raise HTTPException(422, "Нужна фотография JPEG до 800 КБ")
    _per_day("seedpic", u.id, 30)
    d = _media(u.id)
    d.mkdir(parents=True, exist_ok=True)
    im.save(d / f"{pid}.jpg", "JPEG", quality=82, optimize=True)
    return {"ok": True}


@router.get("/seedpic/{pid}")
def seedpic_get(pid: str, x_init_data: str | None = Header(default=None)):
    """Своё фото к делу — хозяину, чтобы показать его на карточке в саду."""
    f = seed_pic(_user(x_init_data).id, pid)
    if not f:
        raise HTTPException(404)
    return FileResponse(f, media_type="image/jpeg", headers={"Cache-Control": "no-store"})  # фото личное: кэш браузера общий для аккаунтов


@router.delete("/seedpic/{pid}")
def seedpic_del(pid: str, x_init_data: str | None = Header(default=None)):
    u = _user(x_init_data)
    f = seed_pic(u.id, pid)
    if f:
        f.unlink()
    return {"ok": True}


STORY_ID = re.compile(r"[0-9a-f]{16}")


def _story_dir() -> Path:
    return Path(DB).parent / "media" / "story"


@router.post("/story")
async def story_put(req: Request, x_init_data: str | None = Header(default=None)):
    """Картинка итога для сторис (09.12): рисует игра, сюда — только чтобы дать Telegram ссылку (shareToStory берёт URL).
    Пересохраняем сами в JPEG 1080×1920 — в папку попадает только картинка. Живёт сутки."""
    from PIL import Image
    import io
    u = _user(x_init_data)
    raw = await req.body()
    if not raw or len(raw) > 6_000_000:
        raise HTTPException(413, "Картинка слишком большая")
    try:
        im = Image.open(io.BytesIO(raw))
        if im.size != (1080, 1920):
            raise ValueError
        im = im.convert("RGB")
    except Exception:
        raise HTTPException(415, "Это не картинка итога")
    _per_day("story", u.id, 20)
    d, old = _story_dir(), time.time() - 86400
    d.mkdir(parents=True, exist_ok=True)
    for f in d.glob("*.jpg"):  # ponytail: уборка при каждой записи — файлов за сутки немного
        if f.stat().st_mtime < old:
            f.unlink(missing_ok=True)
    sid = secrets.token_hex(8)
    im.save(d / f"{sid}.jpg", "JPEG", quality=88, optimize=True)
    return {"url": f"{config.WEBAPP_URL or 'https://joydao.org'}/nunu/api/story/{sid}.jpg"}


@router.get("/story/{sid}.jpg")
def story_get(sid: str):
    f = _story_dir() / f"{sid}.jpg"
    if not STORY_ID.fullmatch(sid) or not f.is_file():
        raise HTTPException(404)
    return FileResponse(f, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=86400"})


STORY_PAGE = {  # 16.12: страница картинки в обычном браузере — там системное «Поделиться» (Telegram на Android его не даёт)
    "ru": ("Открыть JoyDAO", "Сохранить", "Построим мост?", "Картинка JoyDAO"),
    "uk": ("Відкрити JoyDAO", "Зберегти", "Збудуємо міст?", "Картинка JoyDAO"),
    "en": ("Open JoyDAO", "Save", "Shall we build a bridge?", "JoyDAO picture"),
}


@router.get("/story/{sid}.html")
def story_page(sid: str, l: str = "ru"):
    from fastapi.responses import HTMLResponse
    if not STORY_ID.fullmatch(sid) or not (_story_dir() / f"{sid}.jpg").is_file():
        raise HTTPException(404)
    l = l if l in STORY_PAGE else "ru"  # l идёт в <html lang> — только известные языки
    sh, sv, tx, title = STORY_PAGE[l]
    link = f"https://t.me/{config.BOT_USERNAME}/{config.NUNU_APP}?startapp=d-ugadai-storis"
    img = f"{config.WEBAPP_URL or 'https://joydao.org'}/nunu/api/story/{sid}.jpg"  # превью ссылки в чате — сама картинка
    return HTMLResponse(f"""<!doctype html><html lang="{l}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><meta property="og:title" content="{tx}"><meta property="og:description" content="{title}"><meta property="og:image" content="{img}"><meta property="og:image:width" content="1080"><meta property="og:image:height" content="1920"><meta name="twitter:card" content="summary_large_image"><style>body{{margin:0;background:#17120E;color:#FBF3E6;font:16px system-ui,sans-serif;display:flex;flex-direction:column;align-items:center;gap:14px;padding:14px}}
img{{max-width:100%;max-height:72vh;border-radius:12px}}div{{display:flex;gap:10px}}button,a{{font:600 18px system-ui;padding:14px 22px;border-radius:12px;border:0;text-decoration:none}}
a.go{{background:#1F7A5C;color:#fff}}a{{background:#FBF3E6;color:#17120E}}</style></head><body>
<img src="{sid}.jpg" alt="{title}"><div><a class="go" href="{link}">{sh}</a><a href="{sid}.jpg" download="joydao-most.jpg">{sv}</a></div>
</body></html>""")


def pic_gc(days: int = 30) -> int:
    """Убрать фото, чьё дело уже отмечено (или удалено), если фото старше месяца. Возвращает, сколько удалено."""
    root, n, old = Path(DB).parent / "media", 0, datetime.now().timestamp() - days * 86400
    if not root.exists():
        return 0
    with closing(_db()) as c:
        for d in root.iterdir():
            if not d.name.isdigit():
                continue
            r = c.execute("SELECT data FROM state WHERE tg_id=?", (int(d.name),)).fetchone()
            try:
                wait = {str(x.get("pid")) for x in json.loads(r["data"]).get("nunu-seeds") or [] if isinstance(x, dict) and not x.get("life")} if r else set()
            except ValueError:
                wait = set()
            for f in d.glob("*.jpg"):
                if f.stem not in wait and f.stat().st_mtime < old:
                    f.unlink()
                    n += 1
    return n


class ShareIn(BaseModel):
    text: str
    url: str
    pic: str | None = None  # картинка итога для сторис (16.12): номер из POST /story — поделиться ею в чат


@router.post("/share")
async def share(body: ShareIn, x_init_data: str | None = Header(default=None)):
    """«Отправить в Telegram» (Bot API 8.0 shareMessage): бот готовит сообщение со ссылкой, Telegram сам
    открывает выбор чата — работает и на компьютере, где t.me/share/url из мини-приложения молчит (25.11).
    Ссылка — только на наш бот (t.me/<бот>/…), чтобы через нас нельзя было рассылать чужие ссылки."""
    u = _user(x_init_data)
    if not body.url.lower().startswith(f"https://t.me/{config.BOT_USERNAME}/".lower()) or len(body.url) > 300:  # имя бота в t.me без учёта регистра
        raise HTTPException(422, "Не та ссылка")
    from aiogram import Bot
    from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, InlineQueryResultPhoto
    from . import i18n_web as i18n
    try:
        with closing(_db()) as c:
            lang = i18n.lang_of(_owner_state(c, u.id))
    except Exception:
        lang = "ru"
    # запасная картинка, если личная карточка не нарисуется: друзья на мосту, текст и кнопка под ней
    pic, w, h = f"{config.WEBAPP_URL or 'https://joydao.org'}/img/priglashenie-druzya.jpg", 1200, 675
    bot = Bot(token=config.BOT_TOKEN)
    btn, cap = i18n.tr("Открыть JoyDAO", lang), f"{body.text[:900]}\n{body.url}"
    if body.pic:
        if not STORY_ID.fullmatch(body.pic) or not (_story_dir() / f"{body.pic}.jpg").is_file():
            raise HTTPException(422, "Картинки уже нет")
        pic, w, h = f"{config.WEBAPP_URL or 'https://joydao.org'}/nunu/api/story/{body.pic}.jpg", 1080, 1920
    else:  # 18.12 личное приглашение: фото, имя и счёт дел того, кто зовёт; ссылка — в кнопке, без голого адреса
        try:
            sid = await _invite_pic(bot, u, lang, "startapp=i" in body.url and body.url.endswith("p"))
            pic = f"{config.WEBAPP_URL or 'https://joydao.org'}/nunu/api/story/{sid}.jpg"
            btn, cap = "🤝 " + i18n.tr("Принять приглашение", lang), body.text[:900]
        except Exception as e:  # не нарисовалось — общая картинка, как раньше
            log.info("invite card: %s", e)
    try:
        m = await bot.save_prepared_inline_message(
            user_id=u.id, allow_user_chats=True, allow_group_chats=True, allow_channel_chats=True,
            result=InlineQueryResultPhoto(
                id=secrets.token_hex(8), photo_url=pic, thumbnail_url=pic, photo_width=w, photo_height=h,
                title="JoyDAO", description=body.text[:120], caption=cap,
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=btn, url=body.url)]])))
    except Exception as e:  # старый Telegram у бота/библиотеки — клиент откроет t.me/share как раньше
        log.info("shareMessage: %s", e)
        raise HTTPException(503, "Не получилось подготовить")
    finally:
        await bot.session.close()
    return {"id": m.id}


async def _card(bot, uid: int, first: str, lang: str, plot: bool) -> bytes:
    """Личная карточка-приглашение (app/invite_card.py): фото, имя и счёт дел того, кто зовёт."""
    import asyncio
    import io
    from . import doverie, invite_card
    from . import i18n_web as i18n
    with closing(_db()) as c:
        r = c.execute("SELECT name FROM users WHERE tg_id=?", (uid,)).fetchone()
        t = doverie.trust(c, uid)
    name = (r["name"] if r and r["name"] else first) or ""
    photo = None
    try:  # фото профиля, если человек открыл его боту; нет — первая буква имени
        ph = await asyncio.wait_for(bot.get_user_profile_photos(uid, limit=1), 4)
        if ph.total_count:
            buf = io.BytesIO()
            await asyncio.wait_for(bot.download(ph.photos[0][-1].file_id, destination=buf), 6)
            photo = buf.getvalue()
    except Exception as e:
        log.info("invite photo: %s", e)
    return invite_card.draw(name, lang, t.get("done", 0), t.get("total", 0), photo, plot)


async def _invite_pic(bot, u, lang: str, plot: bool) -> str:
    """Карточка для shareMessage — в папку картинок итога (живёт сутки, Telegram берёт копию себе)."""
    jpg = await _card(bot, u.id, u.first_name, lang, plot)
    d = _story_dir()
    d.mkdir(parents=True, exist_ok=True)
    sid = secrets.token_hex(8)
    (d / f"{sid}.jpg").write_bytes(jpg)
    return sid


# 18.12 «личная карточка для всех»: скопированная ссылка — joydao.org/i/<id>. В чате Telegram её превью — та же личная
# карточка (og:image), а открывшего страница сразу отправляет в приложение t.me/<бот>/<app>?startapp=<id>.
pages = APIRouter()
INV_ID = re.compile(r"i[0-9a-f]{8}p?|[0-9a-f]{8}")  # приглашение на карту/в гости или партия
INV_V = 3  # поменялся текст или вид карточки — прибавить: новая картинка вместо сохранённой на сервере и в Telegram
INV_PAGE = {  # заголовок и подпись: обычное приглашение, в гости; кнопка; если имени нет
    "ru": (("{} приглашает в JoyDAO", "Сообщество для друзей"), ("{} зовёт тебя в гости на участок", "Пара минут · вход через Telegram"), "Открыть в Telegram", "Друг"),
    "uk": (("{} запрошує у JoyDAO", "Спільнота для друзів"), ("{} кличе тебе в гості на ділянку", "Пара хвилин · вхід через Telegram"), "Відкрити в Telegram", "Друг"),
    "en": (("{} invites you to JoyDAO", "A community for friends"), ("{} invites you to visit their plot", "A couple of minutes · sign in with Telegram"), "Open in Telegram", "A friend"),
}


def _inviter(iid: str):
    """(id, имя, язык) того, чья это ссылка, или 404."""
    from . import i18n_web as i18n
    if not INV_ID.fullmatch(iid):
        raise HTTPException(404)
    with closing(_db()) as c:
        r = c.execute(f"SELECT x.owner, u.name FROM {'invites' if iid[0] == 'i' else 'games'} x LEFT JOIN users u ON u.tg_id=x.owner WHERE x.id=?",
                      (iid,)).fetchone()
        if not r:
            raise HTTPException(404)
        try:
            lang = i18n.lang_of(_owner_state(c, r["owner"]))
        except Exception:
            lang = "ru"
    return r["owner"], r["name"] or "", lang


@pages.get("/i/{iid}.jpg")
async def invite_jpg(iid: str):
    """Личная карточка для превью ссылки; рисуется раз в сутки (доверие растёт — картинка догоняет)."""
    from aiogram import Bot
    owner, name, lang = _inviter(iid)
    f = Path(DB).parent / "media" / "invite" / f"{iid}-{INV_V}.jpg"
    if not f.is_file() or f.stat().st_mtime < time.time() - 86400:
        bot = Bot(token=config.BOT_TOKEN)
        try:
            jpg = await _card(bot, owner, name, lang, iid.endswith("p"))
        finally:
            await bot.session.close()
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(jpg)
    return FileResponse(f, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=3600"})


@pages.get("/i/{iid}")
def invite_page(iid: str):
    from fastapi.responses import HTMLResponse
    from html import escape as E
    owner, name, lang = _inviter(iid)
    usual, visit, btn, friend = INV_PAGE.get(lang, INV_PAGE["ru"])
    head, note = visit if iid.endswith("p") else usual
    title = E(head.format(name or friend))
    go = link(iid)
    base = config.WEBAPP_URL or "https://joydao.org"
    return HTMLResponse(f"""<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><meta property="og:type" content="website"><meta property="og:site_name" content="JoyDAO"><meta property="og:title" content="{title}"><meta property="og:description" content="{E(note)}">
<meta property="og:url" content="{base}/i/{iid}"><meta property="og:image" content="{base}/i/{iid}.jpg?v={INV_V}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="675"><meta name="twitter:card" content="summary_large_image"><meta name="robots" content="noindex">
<style>body{{margin:0;background:#FBF3E6;color:#2A1F17;font:16px system-ui,sans-serif;display:flex;flex-direction:column;align-items:center;gap:16px;padding:16px}}img{{max-width:100%;width:720px;border-radius:14px;box-shadow:0 4px 18px #0002}}
a{{font:600 18px system-ui;padding:14px 24px;border-radius:12px;background:#1F7A5C;color:#fff;text-decoration:none}}</style></head><body>
<img src="/i/{iid}.jpg?v={INV_V}" alt="{title}"><a href="{go}">🤝 {E(btn)}</a>
<script>location.replace({json.dumps(go)})</script></body></html>""")


# ---------- картинки к сообщениям бота (25.11) ----------
# Свои — у каждого вида сообщения (static/img/bot/<вид>.jpg — объёмные острова в стиле карты: tools/ostrov/sceny.py и pogoda.py); своё фото игрока — у его дела.
PICS = Path(__file__).resolve().parent.parent / "static" / "img" / "bot"
_pic_ids: dict[str, str] = {}  # картинка уже в Telegram — дальше шлём по file_id, без повторной загрузки


def pic_file(name: str) -> Path:
    """Картинка вида сообщения."""
    return PICS / f"{name}.jpg"


PID_RE = re.compile(r"[A-Za-z0-9_-]{4,16}")


def _media(uid: int) -> Path:
    return Path(DB).parent / "media" / str(int(uid))


def seed_pic(uid: int, pid) -> Path | None:
    """Фото игрока к делу (pid — id семени), если он его добавил."""
    if not pid or not PID_RE.fullmatch(str(pid)):
        return None
    f = _media(uid) / f"{pid}.jpg"
    return f if f.exists() else None


class Rem(tuple):
    """(uid, text) как раньше, плюс .pic — какая картинка к напоминанию."""
    def __new__(cls, uid: int, text: str, pic):
        t = super().__new__(cls, (uid, text))
        t.pic = pic
        return t


def user_tr(uid: int):
    """Переводчик на язык игрока (его выбор в игре — nunu-prefs.lang), для сообщений бота."""
    from . import i18n_web as i18n
    try:
        with closing(_db()) as c:
            lang = i18n.lang_of(_owner_state(c, uid))
    except Exception:
        lang = "ru"
    return lambda s: i18n.tr(s, lang)


async def _notify(tg_id: int, text: str, url: str, html: bool = False, pic: "str | Path | None" = "note",
                  btns: list[tuple[str, str]] | None = None, open: str = "Открыть JoyDAO",
                  rows: bool = False) -> None:
    """Сообщение игроку от бота, с картинкой: pic — вид (имя файла в static/img/bot), путь к фото игрока или None.
    btns — кнопки-ответы (текст, callback_data) строкой над «Открыть»; rows — каждая на своей строке (длинные подписи).
    Не написал боту /start — Telegram не пустит, это не ошибка игры."""
    from aiogram import Bot
    from aiogram.types import FSInputFile, InlineKeyboardButton, InlineKeyboardMarkup
    bot, t_ = Bot(token=config.BOT_TOKEN), user_tr(tg_id)
    text = t_(text)
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=t_(t), callback_data=d) for t, d in r]
                                               for r in ([[b] for b in btns] if rows else [btns]) if btns]
                              + [[InlineKeyboardButton(text=t_(open), url=url)]])
    f = pic if isinstance(pic, Path) else pic_file(pic) if pic else None
    try:
        if f and f.exists() and len(text) <= 1024:  # подпись к фото — до 1024 знаков
            m = await bot.send_photo(tg_id, _pic_ids.get(str(f)) or FSInputFile(f), caption=text,
                                     parse_mode="HTML" if html else None, reply_markup=kb)
            if isinstance(pic, str) and m.photo:
                _pic_ids[str(f)] = m.photo[-1].file_id
        else:
            await bot.send_message(tg_id, text, parse_mode="HTML" if html else None, reply_markup=kb)
    except Exception as e:
        log.info("Не отправил уведомление %s: %s", tg_id, e)
    finally:
        await bot.session.close()


# ---------- напоминания: «сегодня ваше дело», «пора полить», «посади новые» ----------
# Наука: напоминание в заранее выбранный день усиливает план «если — то» (Gollwitzer & Sheeran 2006),
# а частые пуши раздражают и их отключают — поэтому про сад не чаще раза в неделю, и всё выключается в настройках.
GARDEN_EVERY = 7  # ponytail: дней между напоминаниями про сад; подстроить по отпискам


def _when(s: dict) -> datetime | None:
    """Момент напоминания в UTC (без tzinfo) для дела с часом: due + at по времени игрока (tz = getTimezoneOffset)."""
    try:
        return datetime.fromisoformat(f"{s['due']}T{s['at']}") + timedelta(minutes=int(s.get("tz") or 0))
    except Exception:
        return None


def reminders_due(today: date, now: datetime | None = None, daily: bool = True, garden_every: int = GARDEN_EVERY) -> list[tuple[int, str]]:
    """Кому и что напомнить. daily — утренний проход (дела без часа и сад); now — минутный проход для дел с часом.
    Отметки пишутся сразу: одно и то же не придёт дважды."""
    out, iso, week_ago = [], today.isoformat(), (today - timedelta(days=garden_every)).isoformat()
    with closing(_db()) as c, c:
        for r in c.execute("SELECT tg_id, data FROM state").fetchall():
            try:
                d = json.loads(r["data"])
                seeds = [s for s in (d.get("nunu-seeds") or []) if isinstance(s, dict)]
            except Exception:
                continue
            if (d.get("nunu-prefs") or {}).get("remind") is False or not seeds:
                continue
            # в саду — только семена намерений и «Это было со мной»; прочие ответы партий — для портрета острова (как inGarden в nunu.html)
            uid, wait = r["tg_id"], [s for s in seeds if not s.get("life") and any(s.get(k) for k in ("step", "mine", "pid", "loc"))]
            for s in wait:
                w = _when(s) if s.get("due") and s.get("at") else None
                if w:  # дело с часом: в его минуту (и не позже суток — если сервер лежал)
                    if not (now and w <= now < w + timedelta(days=1)):
                        continue
                elif not (daily and s.get("due") == iso):
                    continue
                kind = "due:" + str(s.get("pid") or s.get("r", ""))[:60]
                if c.execute("INSERT OR IGNORE INTO reminders VALUES(?,?,?)", (uid, kind, iso)).rowcount:
                    own = seed_pic(uid, s.get("pid")) or (s.get("by") and seed_pic(s["by"], s.get("pid")))  # общее дело — фото автора
                    out.append(Rem(uid, f"{'Пора: твоё дело ⏰' if w else 'Сегодня твоё дело 📅'}\n\n{s.get('r', '')}\n\n"
                                     f"Когда сделаешь, отметь в саду «{gw((d.get('nunu-prefs') or {}).get('gn') or '', 'Так и сделал', 'Так и сделала', 'Получилось')}».", own or "deed"))
            if not daily:
                continue
            last = c.execute("SELECT at FROM reminders WHERE tg_id=? AND kind='garden'", (uid,)).fetchone()
            if last and last["at"] > week_ago:
                continue
            old = [s for s in wait if str(s.get("d") or iso) <= week_ago]
            if old:
                text = (f"Пора полить семена 🌱 Неделю ждут отметки: {len(old)}. "
                        "Загляни в сад: что из этого случилось в жизни?")
            elif max(str(s.get("d") or iso) for s in seeds) <= week_ago:
                text = "Сад неделю без новых семян 🌱 Поставь новую цель — бот напомнит о первом шаге."
            else:
                continue
            c.execute("INSERT INTO reminders VALUES(?, 'garden', ?) ON CONFLICT(tg_id, kind) DO UPDATE SET at=excluded.at",
                      (uid, iso))
            out.append(Rem(uid, text, "garden"))
    return out


async def remind_loop() -> None:
    """Раз в минуту: дела с часом — в их минуту; дела без часа и сад — после часа из админки (по Киеву, по умолчанию 8).
    Перезапуск сервиса не дублирует: отметки в базе."""
    # ponytail: каждую минуту читаем всю таблицу state — хватит на тысячи игроков; дальше — индекс по due
    from zoneinfo import ZoneInfo
    from . import admin_more
    while True:
        now = datetime.now(timezone.utc)
        try:
            cfg = admin_more.get("remind")  # время и частота — из админки («Напоминания»), час — по Киеву
            # ponytail: час до 2–3 ночи по Киеву попадает на прошлые сутки UTC — утренние напоминания так рано не нужны
            hour_utc = (cfg["hour"] - int(now.astimezone(ZoneInfo("Europe/Kyiv")).utcoffset().total_seconds() // 3600)) % 24
            for r in (reminders_due(now.date(), now.replace(tzinfo=None), daily=now.hour >= hour_utc,
                                    garden_every=cfg["garden_every"]) if cfg["on"] else []):
                await _notify(r[0], r[1], link("garden"), pic=getattr(r, "pic", "deed"))  # про дела и сад — сразу в сад
            if now.hour == 1 and now.minute == 0:
                await asyncio.to_thread(pic_gc)
                await asyncio.sleep(0.05)
        except Exception as e:
            log.warning("Напоминания: %s", e)
        await asyncio.sleep(60)


# ---------- в гости на участок: только друзья по мосту, только карта и 3D, комментарии к объектам ----------
def _gn(c: sqlite3.Connection, uid: int) -> str:
    """Как человек просит к себе обращаться (Настройки → «Как к тебе обращаться?»): m, f, n или "" — не выбрано."""
    g = (_owner_state(c, uid).get("nunu-prefs") or {}).get("gn")
    return g if g in ("m", "f", "n") else ""


def gw(g: str, m: str, f: str, n: str | None = None) -> str:
    """Слово в роде человека; «без разницы» — нейтральный вариант, если он есть; не выбрано — как раньше (м. р.)."""
    return f if g == "f" else n if g == "n" and n is not None else m


def _owner_state(c: sqlite3.Connection, uid: int) -> dict:
    r = c.execute("SELECT data FROM state WHERE tg_id=?", (uid,)).fetchone()
    return json.loads(r["data"]) if r else {}


def _portrait(c: sqlite3.Connection, uid: int) -> dict:
    """Портрет «Как меня понять» для друзей: без скрытых строк, без слов, убранных по жалобам, и без имён тех, кто что понял."""
    p = _owner_state(c, uid).get("nunu-prefs")
    p = p if isinstance(p, dict) else {}
    pt, hid = (p.get(k) if isinstance(p.get(k), dict) else {} for k in ("pt", "ph"))
    gone = {r["text"] for r in c.execute("SELECT text FROM reports WHERE uid=? AND kind='portrait' AND status='removed'", (uid,))}
    mute, out = _level(c, uid) >= 2, {}
    for k, e in pt.items():
        m = re.fullmatch(r"([twacs])(\d{1,4})", k)
        if not m or not isinstance(e, dict):
            continue
        th = int(m[2]) // 4 if m[1] == "t" else 5  # темы по четыре вопроса, как TH и CT в nunu.html; 5 — свои слова из прочих карточек
        t, r = e.get("t"), e.get("r")
        if hid.get(str(th)):
            continue
        at = e.get("at") if type(e.get("at")) in (int, float) else 0
        w = e.get("w") if isinstance(e.get("w"), list) else []
        if isinstance(t, str) and t.strip():
            t = t.strip()[:120]
            if not mute and t not in gone:
                out[k] = {"t": t, "at": at, "w": w}
        elif m[1] == "t" and type(r) is int and 0 <= r < 4:
            out[k] = {"r": r, "at": at, "w": w}
    return out


@router.get("/portrait/{fid}")
def portrait(fid: int, x_init_data: str | None = Header(default=None)):
    """Портрет друга. О том, кто ещё его понял, не говорим: чужие связи скрыты, человек узнаёт только про себя."""
    u = _user(x_init_data)
    with closing(_db()) as c:
        if fid == u.id or not _related(c, u.id, fid):
            raise HTTPException(404, "Друг не найден")
        return {"lines": {k: {x: e[x] for x in ("r", "t", "at") if x in e} | {"me": u.id in e["w"]}
                          for k, e in _portrait(c, fid).items()}}


def _plot_obj(c: sqlite3.Connection, uid: int, oid: str) -> dict | None:
    objs = ((_owner_state(c, uid).get("nunu-plot") or {}).get("map") or {}).get("objs") or []
    return next((o for o in objs if isinstance(o, dict) and o.get("id") == oid), None)


def _comments(c: sqlite3.Connection, owner: int) -> list[dict]:
    return [dict(r) for r in c.execute(
        "SELECT pc.id, pc.obj, pc.text, pc.author, pc.created_at AS at, COALESCE(us.name, 'Друг') AS name "
        "FROM plot_comments pc LEFT JOIN users us ON us.tg_id = pc.author WHERE pc.owner=? ORDER BY pc.id", (owner,))]


@router.get("/visit/{fid}")
async def visit(fid: int, x_init_data: str | None = Header(default=None)):
    """Участок друга: форма, стороны и объекты — без анкеты, ресурсов, координат и снимка."""
    u = _user(x_init_data)
    with closing(_db()) as c:
        if fid == u.id or not _related(c, u.id, fid):
            raise HTTPException(404, "Друг не найден")
        d = _owner_state(c, fid)
        p, prefs = d.get("nunu-plot") or {}, d.get("nunu-prefs") or {}
        if prefs.get("visitClosed"):  # гости — по обоюдному желанию: хозяин закрыл участок
            raise HTTPException(403, "Участок закрыт для гостей")
        site = p.get("site") or {}
        plot = {"site": {"n": site.get("n"), "face": site.get("face")}, "sides": p.get("sides") or {},
                "diags": p.get("diags") or {}, "map": {"objs": ((p.get("map") or {}).get("objs") or [])}}
        r = c.execute("SELECT name FROM users WHERE tg_id=?", (fid,)).fetchone()
        last = c.execute("SELECT at FROM plot_visits WHERE owner=? AND guest=?", (fid, u.id)).fetchone()
        fresh = not last or last["at"] < (datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=12)).isoformat()
        with c:
            c.execute("INSERT OR REPLACE INTO plot_visits(owner, guest, at) VALUES(?,?,?)", (fid, u.id, datetime.now(timezone.utc).replace(tzinfo=None).isoformat()))
        _seen(c, u)
        out = {"name": r["name"] if r else None, "plot": plot, "comments": _comments(c, fid)}
    if fresh and not prefs.get("visitOff"):  # не чаще раза в 12 ч от одного друга; хозяин может выключить
        _bg(_notify(fid, f"👋 {u.first_name} заглянул к тебе на участок", link("plot"), pic="visit"))
    return out


@router.get("/plot/comments")
def my_comments(x_init_data: str | None = Header(default=None)):
    u = _user(x_init_data)
    with closing(_db()) as c:
        return _comments(c, u.id)


class CommentIn(BaseModel):
    obj: str
    text: str


@router.post("/visit/{fid}/comment")
async def comment(fid: int, body: CommentIn, x_init_data: str | None = Header(default=None)):
    u = _user(x_init_data)
    text = body.text.strip()[:300]
    if not text:
        raise HTTPException(422, "Пустой комментарий")
    with closing(_db()) as c:
        if fid == u.id or not _related(c, u.id, fid):
            raise HTTPException(404, "Друг не найден")
        if (_owner_state(c, fid).get("nunu-prefs") or {}).get("visitClosed"):
            raise HTTPException(403, "Участок закрыт для гостей")
        _muted(c, u.id)
        o = _plot_obj(c, fid, body.obj)
        if not o:
            raise HTTPException(404, "Такого объекта уже нет")
        if c.execute("SELECT COUNT(*) FROM plot_comments WHERE author=? AND created_at >= datetime('now','-1 day')",
                     (u.id,)).fetchone()[0] >= 30:
            raise HTTPException(429, "На сегодня комментариев хватит")
        with c:
            c.execute("INSERT INTO plot_comments(owner, author, obj, text) VALUES(?,?,?,?)", (fid, u.id, body.obj, text))
        _seen(c, u)
        prefs = _owner_state(c, fid).get("nunu-prefs") or {}
        out = _comments(c, fid)
    if not prefs.get("commOff"):
        _bg(_notify(fid, f"💬 {u.first_name} у «{str(o.get('n', ''))[:40]}»: {text}", link("plot"), pic="visit"))
    return out


@router.delete("/comment/{cid}")
def comment_del(cid: int, x_init_data: str | None = Header(default=None)):
    """Удалить может автор или хозяин участка."""
    u = _user(x_init_data)
    with closing(_db()) as c, c:
        r = c.execute("SELECT owner, author FROM plot_comments WHERE id=?", (cid,)).fetchone()
        if not r or u.id not in (r["owner"], r["author"]):
            raise HTTPException(404)
        c.execute("DELETE FROM plot_comments WHERE id=?", (cid,))
    return {"ok": True}
