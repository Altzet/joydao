"""База старого JoyDao (suisai.db): сам бот удалён 31.12.2026, данные людей лежат здесь.
Нужна, чтобы стирать их по просьбе человека (nunu.forget) и разослать анонс (/announce)."""
from __future__ import annotations

import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "suisai.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    tg_id      INTEGER PRIMARY KEY,
    name       TEXT NOT NULL,
    birth_date TEXT NOT NULL,           -- ISO YYYY-MM-DD
    gender     TEXT NOT NULL,           -- m | f
    seek       TEXT NOT NULL,           -- m | f | any
    city       TEXT DEFAULT '',
    bio        TEXT DEFAULT '',
    photo_id   TEXT DEFAULT '',         -- Telegram file_id
    active     INTEGER DEFAULT 1,
    created_at TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS likes (
    from_id INTEGER NOT NULL,
    to_id   INTEGER NOT NULL,
    is_like INTEGER NOT NULL,
    created_at TEXT DEFAULT (datetime('now')),
    PRIMARY KEY (from_id, to_id)
);
CREATE TABLE IF NOT EXISTS shown (
    user_id      INTEGER NOT NULL,
    candidate_id INTEGER NOT NULL,
    day          TEXT NOT NULL,         -- ISO date показа
    PRIMARY KEY (user_id, candidate_id)
);
CREATE TABLE IF NOT EXISTS thanks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    amount  INTEGER NOT NULL,           -- Telegram Stars
    message TEXT DEFAULT '',
    created_at TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS referrals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    referrer_id  INTEGER NOT NULL,
    referred_id  INTEGER NOT NULL UNIQUE,
    status       TEXT DEFAULT 'pending',   -- pending | confirmed
    created_at   TEXT DEFAULT (datetime('now')),
    confirmed_at TEXT
);
CREATE TABLE IF NOT EXISTS referral_bonus (
    user_id INTEGER NOT NULL,
    day     TEXT NOT NULL,
    bonus   INTEGER DEFAULT 0,
    PRIMARY KEY (user_id, day)
);
CREATE TABLE IF NOT EXISTS events (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL,
    event      TEXT NOT NULL,             -- start | birth | pair_open | pair_done | profile_done | like | match
    meta       TEXT DEFAULT '',           -- источник, id пригласившего и т.п.
    created_at TEXT DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS events_ev_ts ON events(event, created_at);
-- JOY energy: журнал начислений и трат (баланс = сумма).
-- При удалении аккаунта НЕ чистится: иначе удалил-зарегистрировался = новый JOY.
CREATE TABLE IF NOT EXISTS joy_ledger (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL,
    delta      INTEGER NOT NULL,          -- mJOY: 1 JOY = 1000
    reason     TEXT NOT NULL,             -- onboarding | quiz:2026-10-10 | streak:2026-W41
    created_at TEXT DEFAULT (datetime('now')),
    UNIQUE (user_id, reason)              -- одна награда за одно событие
);
CREATE TABLE IF NOT EXISTS joy_answers (
    user_id INTEGER NOT NULL,
    day     TEXT NOT NULL,                -- вопрос «Числа дня»: один ответ в день
    choice  INTEGER NOT NULL,
    correct INTEGER NOT NULL,
    PRIMARY KEY (user_id, day)
);
CREATE TABLE IF NOT EXISTS joy_reports (     -- кэш ИИ-текста купленного глубокого разбора
    user_id  INTEGER NOT NULL,
    other_id INTEGER NOT NULL,
    text     TEXT NOT NULL,
    created_at TEXT DEFAULT (datetime('now')),
    PRIMARY KEY (user_id, other_id)
);
CREATE TABLE IF NOT EXISTS pair_quiz (       -- квиз пары: ответы о себе и догадки о партнёре
    user_id  INTEGER NOT NULL,
    other_id INTEGER NOT NULL,
    self     TEXT NOT NULL,                  -- «01101»: выбор в каждом из 5 вопросов
    guess    TEXT NOT NULL,                  -- догадки об ответах партнёра
    created_at TEXT DEFAULT (datetime('now')),
    PRIMARY KEY (user_id, other_id)
);
CREATE TABLE IF NOT EXISTS tournament (      -- клубный турнир: одна попытка в неделю
    week       TEXT NOT NULL,                 -- «2026-W41»
    user_id    INTEGER NOT NULL,
    started_at TEXT DEFAULT (datetime('now')),
    score      INTEGER,                       -- NULL — вошёл, ещё не ответил
    seconds    INTEGER,                       -- время прохождения: при равенстве баллов выше быстрый
    PRIMARY KEY (week, user_id)
);
CREATE TABLE IF NOT EXISTS profile_nudges (  -- напоминания заполнить анкету: какое уже отправлено
    user_id INTEGER NOT NULL,
    step    INTEGER NOT NULL,
    sent_at TEXT DEFAULT (datetime('now')),
    PRIMARY KEY (user_id, step)
);
CREATE TABLE IF NOT EXISTS signups_source (
    tg_id      INTEGER PRIMARY KEY,
    source     TEXT NOT NULL,             -- метка из /start src_<источник>
    created_at TEXT DEFAULT (datetime('now'))
);
"""

# Колонки, добавленные после первого релиза (ALTER идемпотентен через try)
_MIGRATIONS = [
    "ALTER TABLE users ADD COLUMN username TEXT DEFAULT ''",
    "ALTER TABLE users ADD COLUMN daily_opt INTEGER DEFAULT 1",
    # Цели в сообществе: love,friend,business (через запятую). Старые анкеты — знакомства.
    "ALTER TABLE users ADD COLUMN goals TEXT DEFAULT 'love'",
    "ALTER TABLE shown ADD COLUMN goal TEXT DEFAULT 'love'",
    "ALTER TABLE users ADD COLUMN lang TEXT DEFAULT ''",  # язык интерфейса (пусто — как в Telegram)
    "ALTER TABLE users ADD COLUMN member_at TEXT DEFAULT ''",  # сдан тест принципов — участник клуба
]
_migrated = False


def connect() -> sqlite3.Connection:
    global _migrated
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    if not _migrated:
        conn.executescript(SCHEMA)
        for sql in _MIGRATIONS:
            try:
                conn.execute(sql)
            except sqlite3.OperationalError:
                pass  # колонка уже есть
        if conn.execute("PRAGMA user_version").fetchone()[0] < 1:
            # ponytail: разовый пересчёт JOY ×1000 под выпуск 9 млрд; user_version не даст умножить дважды
            with conn:
                conn.execute("UPDATE joy_ledger SET delta = delta * 1000")
                conn.execute("PRAGMA user_version = 1")
        _migrated = True
    return conn


def delete_user(tg_id: int) -> None:
    """Удалить аккаунт и все следы в ленте/лайках/рефералах. Платежи-благодарности
    остаются для учёта, но обезличиваются."""
    with connect() as c:
        c.execute("DELETE FROM users WHERE tg_id=?", (tg_id,))
        c.execute("DELETE FROM likes WHERE from_id=? OR to_id=?", (tg_id, tg_id))
        c.execute("DELETE FROM shown WHERE user_id=? OR candidate_id=?", (tg_id, tg_id))
        c.execute("DELETE FROM referrals WHERE referrer_id=? OR referred_id=?", (tg_id, tg_id))
        c.execute("DELETE FROM referral_bonus WHERE user_id=?", (tg_id,))
        c.execute("DELETE FROM signups_source WHERE tg_id=?", (tg_id,))
        c.execute("DELETE FROM events WHERE user_id=?", (tg_id,))
        c.execute("DELETE FROM pair_quiz WHERE user_id=? OR other_id=?", (tg_id, tg_id))
        c.execute("DELETE FROM profile_nudges WHERE user_id=?", (tg_id,))
        c.execute("UPDATE thanks SET user_id=0, message='' WHERE user_id=?", (tg_id,))
