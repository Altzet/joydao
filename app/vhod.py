"""Вход в JoyDAO (25.12): новичок ловит бутылку на море и проходит тест из пяти ситуаций либо приходит по ссылке друга.

Что подходящий ответ — первый, знает только сервер: на страницу ответы уходят вперемешку. Какие ситуации и в каком порядке
выпали, записано в подписанном билете, поэтому до входа о госте ничего не храним.
"""
import hashlib
import hmac
import itertools
import re
import secrets
import sqlite3
import time
from contextlib import closing

from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from . import admin_more, config, nunu

router = APIRouter()
NEED = 4  # столько подходящих ответов из пяти
WAIT = 86400  # не прошёл — новая попытка через сутки
TICKET = 6 * 3600  # билет теста и пропуск живут шесть часов
V0, OWN = 1679616, 1999  # V0 — как в static/nunu.html (pick); записки гостей — номера OWN * V0 + код

RULES = (  # (тема, о чём договорились, две ситуации: вопрос и ответы, подходящий — первый)
    ("Честность", "Говорим как есть и исход дела отмечаем по правде.", (
        ("Общее дело сорвалось из-за тебя. Что отметишь?",
         ("«Сорвалось», и скажу, что причина во мне", "«Получилось», чтобы не портить счёт", "Ничего, само забудется")),
        ("Друг спрашивает твоё мнение о своей затее, а тебе она не нравится.",
         ("Скажу честно и объясню почему", "Похвалю, чтобы не обидеть", "Уйду от ответа")))),
    ("Уважение", "Спорим о деле, без грубости и давления.", (
        ("Ты слышишь мнение, которое тебе совсем не близко.",
         ("Спрошу, откуда такой взгляд", "Начну доказывать, что это ошибка", "Прекращу общение")),
        ("В разговоре тебе грубят.",
         ("Спокойно скажу, что со мной так нельзя", "Отвечу тем же", "Промолчу и запомню")))),
    ("Чужое личное", "Личное друга рассказываем только с согласия друга.", (
        ("Ты знаешь личное о друге, и знакомые просят рассказать, что случилось.",
         ("Предложу спросить у друга напрямую", "Расскажу в двух словах", "Расскажу, но попрошу молчать")),
        ("Друг присылает тебе смешной ответ о себе. Хочется показать другим.",
         ("Сначала спрошу у друга", "Покажу без имени", "Покажу, это же шутка")))),
    ("Всё по желанию", "Дела, обмен и помощь бывают, только когда хотят оба.", (
        ("Ты зовёшь друга на общее дело и слышишь: «Не сейчас».",
         ("Хорошо, позову в другой раз", "Буду уговаривать", "Обижусь и больше не позову")),
        ("Твоя помощь пригодилась, а в ответ ничего.",
         ("Всё в порядке, это был мой выбор", "Напомню о долге", "Больше помогать не буду")))),
    ("Слово", "Договорились, значит делаем. Планы изменились, значит предупреждаем заранее.", (
        ("Завтра ты не успеваешь сделать обещанное.",
         ("Предупрежу сегодня и предложу другой день", "Напишу завтра, вдруг успею", "Подожду, пока спросят")),
        ("Вы с другом договорились о деле, но в назначенный час ты на месте без напарника.",
         ("Спрошу, что случилось", "Больше не буду договариваться с этим человеком", "Сделаю всё без помощи и промолчу")))))
PERM = tuple(itertools.permutations(range(3)))

# Записка гостя: люди или помощь → цель или участок → между двумя выбранными. Те же карточки и в том же порядке стоят первыми
# в BB из static/nunu.html (сверяет tests/test_vhod.py)
TASTE = (
    ("Новому знакомому я скорее…", ("расскажу о себе", "предложу помощь")),
    ("Доверие для меня начинается…", ("с разговора по душам", "с общего дела")),
    ("Друзья пришли в гости. Мы скорее…", ("проговорим до ночи", "что-нибудь вместе починим")),
    ("Свободный год я потрачу…", ("на свою большую цель", "на дом и сад")),
    ("Свободное утро. Меня тянет…", ("к моим планам", "к земле и растениям")),
    ("Мне радостнее видеть…", ("как сбываются мои планы", "как растёт мой сад")),
    ("Вечер свободен. Я…", ("встречусь с друзьями", "сделаю шаг к своей цели")),
    ("Год удался, если…", ("рядом появились близкие люди", "сбылось задуманное")),
    ("Дом мечты — это…", ("друзья за большим столом", "сад вокруг дома")),
    ("Выходной за городом. Я…", ("болтаю с друзьями у костра", "сажаю деревья")),
    ("Свободный час я отдам…", ("тому, кому нужна помощь", "своей цели")),
    ("Я горжусь, когда…", ("выручаю человека", "довожу своё дело до конца")),
    ("Уродилось много яблок. Я…", ("раздам друзьям", "посажу ещё одну яблоню")),
    ("У меня есть хороший инструмент. Я…", ("поделюсь с тем, кому нужно", "построю беседку в саду")))


def on() -> bool:
    """Море на главной выключено — теста негде пройти, поэтому и вход открыт всем, как раньше."""
    return bool(admin_more.get("more")["on"])


# ---------- участники ----------
def schema(c: sqlite3.Connection) -> None:
    """Зовёт nunu._db() на каждом подключении."""
    try:
        c.execute("CREATE TABLE members (uid INTEGER PRIMARY KEY, how TEXT NOT NULL, at TEXT DEFAULT (datetime('now')))")
    except sqlite3.OperationalError:
        return  # таблица уже есть
    with c:  # один раз: все, кто был в JoyDAO до теста, остаются
        c.execute("CREATE TABLE IF NOT EXISTS vhod_wait (uid INTEGER PRIMARY KEY, until INTEGER NOT NULL, was TEXT NOT NULL)")
        c.execute("""INSERT OR IGNORE INTO members(uid, how) SELECT tg_id, 'old' FROM users UNION SELECT tg_id, 'old' FROM state
            UNION SELECT owner, 'old' FROM games UNION SELECT player, 'old' FROM plays UNION SELECT a, 'old' FROM friends UNION SELECT b, 'old' FROM friends""")


def member(c: sqlite3.Connection, uid: int) -> bool:
    """Прошёл тест или пришёл от друга: принял мост, ответил на партию по ссылке, вошёл в поместье по приглашению."""
    if c.execute("SELECT 1 FROM members WHERE uid=?", (uid,)).fetchone():
        return True
    q = ["SELECT 1 FROM friends WHERE a=:u OR b=:u",
         "SELECT 1 FROM plays p JOIN games g ON g.id=p.game_id WHERE p.player=:u AND g.bottle IS NULL AND g.owner<>:u"]
    if c.execute("SELECT 1 FROM sqlite_master WHERE name='zhiteli'").fetchone():
        q.append("SELECT 1 FROM zhiteli WHERE uid=:u AND owner=0")
    if not any(c.execute(x + " LIMIT 1", {"u": uid}).fetchone() for x in q):
        return False
    admit(c, uid, "friend")
    return True


def admit(c: sqlite3.Connection, uid: int, how: str) -> None:
    with c:
        c.execute("INSERT OR IGNORE INTO members(uid, how) VALUES(?, ?)", (uid, how))
        c.execute("DELETE FROM vhod_wait WHERE uid=?", (uid,))


# 29.12 решение пользователя: личное открыто сразу после Telegram (сад, план, участок, своё фото к делу, своё доверие),
# а тест стоит перед тем, где есть другие люди. Ещё открыто то, без чего не войти: ссылка друга, партия друга, записка с моря
OPEN = re.compile(r"/nunu/api/(state|hit|forget|sea/\w+|invite/\w+(/accept)?|meet/\w+/accept|game/\w+(/play)?|svet.*"
                  r"|seedpic/[\w-]+|slope|sat|tile/.*|plot/comments|trust/0)$")


def shut(method: str, path: str) -> bool:
    if path.startswith("/nunu/api/"):
        return not (OPEN.match(path) and not (method == "POST" and path == "/nunu/api/invite"))
    return method == "POST" and (path.startswith("/obmen/api/") or path.startswith("/predlozheniya/api/") or path.startswith("/mir/api/") and not path.endswith("/take"))


async def gate(request: Request, call_next):
    """Вошёл через Telegram, но ещё не в сообществе — 403 с меткой X-Vhod: приложение по ней объясняет, что дальше люди, и предлагает тест."""
    who, site = request.headers.get("x-init-data"), request.headers.get("x-tg-login")
    who = who or (nunu.SITE + site if site else None)  # /obmen на сайте шлёт вход своим заголовком
    if not who or not shut(request.method, request.url.path) or not on():
        return await call_next(request)
    try:
        uid = nunu._user(who).id
    except HTTPException:
        return await call_next(request)  # сама ручка ответит 401 или 403
    with closing(nunu._db()) as c:
        if member(c, uid):
            return await call_next(request)
    return JSONResponse({"detail": "Сначала войди в JoyDAO: вылови бутылку на joydao.org или открой приглашение друга"}, 403, {"X-Vhod": "1"})


# ---------- билеты ----------
def _sign(kind: str, body: str) -> str:
    s = f"{kind}.{int(time.time())}.{body}"
    return s + "." + hmac.new(("vhod" + config.BOT_TOKEN).encode(), s.encode(), hashlib.sha256).hexdigest()[:32]


def _read(kind: str, t: str) -> str:
    p = t.split(".")
    if len(p) == 4 and p[0] == kind and p[1].isdigit() and time.time() - int(p[1]) < TICKET:
        good = hmac.new(("vhod" + config.BOT_TOKEN).encode(), ".".join(p[:3]).encode(), hashlib.sha256).hexdigest()[:32]
        if hmac.compare_digest(good, p[3]):
            return p[2]
    raise HTTPException(422, "Записка размокла. Вылови другую бутылку")


def _uid(init: str | None) -> int | None:
    try:
        return nunu._user(init).id if init else None
    except HTTPException:
        return None


@router.get("/more/vhod")
def test(was: str = "", x_init_data: str | None = Header(default=None)):
    """Пять ситуаций, по одной из темы. was — какие были в прошлый раз (01011): теперь выпадут другие."""
    uid, wait = _uid(x_init_data), 0
    if uid:
        with closing(nunu._db()) as c:
            if member(c, uid):
                return {"in": True}
            if r := c.execute("SELECT until, was FROM vhod_wait WHERE uid=?", (uid,)).fetchone():
                was, wait = r["was"], r["until"] if r["until"] > time.time() else 0
    half = [1 - int(x) for x in was] if re.fullmatch(r"[01]{5}", was) else [secrets.randbelow(2) for _ in RULES]
    perm = [secrets.randbelow(len(PERM)) for _ in RULES]
    q = [[RULES[i][2][half[i]][0], [RULES[i][2][half[i]][1][j] for j in PERM[perm[i]]]] for i in range(len(RULES))]
    return {"in": False, "wait": wait, "t": _sign("t", "".join(f"{h}{p}" for h, p in zip(half, perm))), "q": q}


class TestIn(BaseModel):
    t: str
    a: list[int]


@router.post("/more/vhod")
def check(body: TestIn, x_init_data: str | None = Header(default=None)):
    code = _read("t", body.t)
    if len(body.a) != len(RULES) or any(x not in (0, 1, 2) for x in body.a):
        raise HTTPException(422, "Ответь на все ситуации")
    half, perm = code[::2], [int(x) for x in code[1::2]]
    ok = [PERM[p][a] == 0 for p, a in zip(perm, body.a)]
    uid = _uid(x_init_data)
    with closing(nunu._db()) as c:
        if uid and c.execute("SELECT 1 FROM vhod_wait WHERE uid=? AND until>?", (uid, time.time())).fetchone():
            raise HTTPException(429, "Новая попытка будет через сутки после прошлой")
        if sum(ok) < NEED:
            until = int(time.time()) + WAIT
            if uid:
                with c:
                    c.execute("INSERT OR REPLACE INTO vhod_wait(uid, until, was) VALUES(?,?,?)", (uid, until, half))
            return {"ok": False, "n": sum(ok), "wait": until, "was": half, "diff": [RULES[i][:2] for i, x in enumerate(ok) if not x]}
    a, b, d = secrets.randbelow(3), secrets.randbelow(3), secrets.randbelow(2)
    return {"ok": True, "n": sum(ok), "pass": _sign("p", f"{a}{b}{d}{secrets.token_hex(4)}"),
            "own": [TASTE[a], TASTE[3 + b], [TASTE[6 + 2 * g + d] for g in range(4)]]}  # третий вопрос — по двум первым ответам


def note_seed(ticket: str, s: list[int]) -> int:
    """Номер записки гостя: по нему static/nunu.html (pick) покажет те же три вопроса."""
    a, b, d = (int(x) for x in _read("p", ticket)[:3])
    return OWN * V0 + a + 3 * b + 9 * (2 * (2 * s[0] + s[1]) + d)
