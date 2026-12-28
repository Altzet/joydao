"""Бот JoyDAO — обычный режим JoyDAO: в личке зовёт в игру, сам ставит себе имя, «О боте»,
описание и кнопку меню «Играть»; игра — /nunu, её сервер — app/nunu.py.
Старый JoyDao (знакомства, нумерология, рассылки, агент канала, турниры) — LEGACY=1 в .env.
ponytail: файл называется pause.py по истории — переименовать, когда LEGACY уйдёт совсем."""
from __future__ import annotations

import asyncio
import html
import logging
import mimetypes
import re
from urllib.parse import urlsplit
from pathlib import Path

import uvicorn
from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import Command
from aiogram.types import (BotCommand, CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, MenuButtonWebApp, Message,
                           WebAppInfo)
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse, RedirectResponse, Response

from . import admin_more, config, db, doverie, i18n_web, landing, mir, more, nunu, nunu_admin, obmen, nunu_mood, nunu_reports, nunu_subs, nunu_wx, opros, pages, pomosh, predlozheniya, rules, sprosit, svet, svet_karta, vhod
from .nunu import remind_loop  # имя nunu ниже занято маршрутом /nunu
mimetypes.add_type("image/webp", ".webp")  # в Python 3.10 .webp не знает: FileResponse отдавал octet-stream

TEXT = (  # 18.12: под слоган «мосты доверия»; живой стиль «Друг в чате» (скил zhivoi-tekst)
    "🏝 <b>JoyDAO — мосты доверия</b>\n\n"
    "Привет! Здесь мы с друзьями лучше понимаем друг друга и делаем дела вместе. Чем больше общих дел, тем крепче мост между вами.\n\n"
    "🤝 <b>Понимание</b> — ответь за друга, друг ответит за тебя, и откройте, что друг о друге думаете\n"
    "🌱 <b>Сад намерений</b> — поставь цель на неделю и отмечай, что получилось\n"
    "🔄 <b>Обмен</b> — делись урожаем, вещами и умениями с теми, кому доверяешь\n\n"
    "Начни с простого: позови друга — это пара минут.\n\n"
    "Жми «Открыть JoyDAO» 👇"
)
GAME_URL = f"https://t.me/{config.BOT_USERNAME}/{config.NUNU_APP}"  # Direct Link: игра откроется с аккаунтом
CHANNEL_URL = f"https://t.me/{config.CHANNEL_ID.lstrip('@')}" if config.CHANNEL_ID.startswith("@") else "https://t.me/joydao"

# Украинский и английский — по языку Telegram человека; русский по умолчанию (как на сайте, static/i18n.js).
TEXTS = {
    "ru": TEXT,
    "uk": ("🏝 <b>JoyDAO — мости довіри</b>\n\n"
           "Привіт! Тут ми з друзями краще розуміємо одне одного й робимо справи разом. Що більше спільних справ, то міцніший міст між вами.\n\n"
           "🤝 <b>Взаєморозуміння</b> — дай відповіді за друга, друг відповість за тебе, і відкрийте, що думаєте одне про одного\n"
           "🌱 <b>Сад намірів</b> — постав ціль на тиждень і відзначай, що вийшло\n"
           "🔄 <b>Обмін</b> — ділися врожаєм, речами й уміннями з тими, кому довіряєш\n\n"
           "Почни з простого: поклич друга — це пара хвилин.\n\n"
           "Тисни «Відкрити JoyDAO» 👇"),
    "en": ("🏝 <b>JoyDAO — bridges of trust</b>\n\n"
           "Hi! Here friends get to understand each other better and do things together. The more you do together, the stronger the bridge between you.\n\n"
           "🤝 <b>Mutual understanding</b>: answer for a friend, your friend answers for you, then open what you think of each other\n"
           "🌱 <b>Garden of intentions</b>: set a goal for the week and mark what worked out\n"
           "🔄 <b>Exchange</b>: share harvest, things and skills with people you trust\n\n"
           "Start simple: invite a friend, it takes a couple of minutes.\n\n"
           "Tap “Open JoyDAO” 👇"),
}
BTN = {"ru": ("🌱 Открыть JoyDAO", "📢 Канал", "Открыть", "💡 Предупреждать об отключениях света"),
       "uk": ("🌱 Відкрити JoyDAO", "📢 Канал", "Відкрити", "💡 Попереджати про відключення світла"),
       "en": ("🌱 Open JoyDAO", "📢 Channel", "Open", "💡 Power outage alerts")}


def lang_of(code: str | None) -> str:
    """Язык Telegram → ru/uk/en. Пусто и языки соседей — русский, прочие — английский."""
    c = (code or "ru").lower()
    return "uk" if c.startswith("uk") else "ru" if c[:2] in ("ru", "be", "kk", "ky", "uz", "tg", "hy", "az", "ka", "tt", "ba") else "en"


def kb(lang: str = "ru") -> InlineKeyboardMarkup:
    b = BTN[lang]
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=b[0], url=GAME_URL)],
        *([] if svet.solo() else [[InlineKeyboardButton(text=b[3], callback_data="sv:start")]]),  # свет — app/svet.py (с 17.12 свой бот)
        [InlineKeyboardButton(text=b[1], url=CHANNEL_URL)],
    ])


KB = kb()


async def hello(msg: Message) -> None:
    """Приветствие в личке на языке человека."""
    lang = lang_of(msg.from_user.language_code if msg.from_user else None)
    await msg.answer(TEXTS[lang], parse_mode="HTML", reply_markup=kb(lang))
    if lang != "ru" and config.WEBAPP_URL:  # кнопка меню общая на всех; на своём языке — для этого чата
        try:
            u = urlsplit(config.WEBAPP_URL)
            await msg.bot.set_chat_menu_button(chat_id=msg.chat.id, menu_button=MenuButtonWebApp(
                text=BTN[lang][2], web_app=WebAppInfo(url=f"{u.scheme}://{u.netloc}/nunu")))
        except Exception:
            pass

router = Router()


@router.message(Command("announce"))
async def announce(msg: Message):
    """Админ: разослать анонс всем пользователям один раз.
    Работает из админ-чата (ADMIN_CHAT_ID) или из лички админа, если там его user id."""
    admin = str(config.ADMIN_CHAT_ID)
    if not admin or admin not in (str(msg.chat.id), str(msg.from_user.id)):
        if msg.chat.type == "private":
            await hello(msg)
        return  # в группах молчим
    with db.connect() as c:
        ids = [r["tg_id"] for r in c.execute("SELECT tg_id FROM users").fetchall()]
    sent = 0
    for uid in ids:
        try:
            await msg.bot.send_message(uid, TEXT, parse_mode="HTML", reply_markup=KB)
            sent += 1
        except Exception:
            pass  # закрыл личку боту
        await asyncio.sleep(0.04)  # лимит Telegram ~30 сообщений/с
    await msg.answer(f"Анонс отправлен: {sent} из {len(ids)}")


@router.poll()
async def poll_update(poll):
    """Голоса в опросах «Ситуаций участников»: Telegram присылает их боту, который опрос создал."""
    nunu_subs.on_poll(poll.id, [o.voter_count for o in poll.options])


# Только личка: бот — админ в общем чате и канале, там отвечать нельзя.
@router.message(F.chat.type == "private")
async def any_message(msg: Message):
    t = msg.text or ""
    if t.startswith("/start src_") and msg.from_user:  # метка источника в ссылке t.me/JOYDAO_bot?start=src_<метка>
        from contextlib import closing
        from . import nunu as game  # имя nunu здесь занято маршрутом
        with closing(game._db()) as c:
            game.mark_src(c, msg.from_user.id, t.split("src_", 1)[1][:32] + ":bot")
    await hello(msg)


def _ut(cb):
    """Ответ на кнопку — на языке игрока из игры."""
    from . import nunu as game
    return game.user_tr(cb.from_user.id)


@router.callback_query(F.data.startswith("wx:"))
async def wx_button(cb: CallbackQuery):
    """Погодное семя: «Сделаю» / «Не сейчас». Кнопки убираем, отвечаем строчкой без вины."""
    await cb.answer()
    if cb.message:
        try:
            await cb.message.edit_reply_markup(reply_markup=None)
        except Exception:
            pass
        await cb.message.answer(_ut(cb)(nunu_wx.answer(cb.data)))


@router.callback_query(F.data.startswith("mood:"))
async def mood_button(cb: CallbackQuery):
    """«Как ты сейчас?» из чата: отметка ложится в игру, кнопки убираем (опыт ABAB, app/nunu_mood.py)."""
    await cb.answer()
    text = await asyncio.to_thread(nunu_mood.answer, cb.data, cb.from_user.id)
    if cb.message:
        try:
            await cb.message.edit_reply_markup(reply_markup=None)
        except Exception:
            pass
        await cb.message.answer(_ut(cb)(text))


@router.callback_query(F.data.startswith("jd:"))
async def deed_button(cb: CallbackQuery):
    """Приглашение на общее дело: «Принимаю» / «Не сейчас». Кнопки ответа убираем, «Открыть» оставляем, автору — весть."""
    from . import nunu as game  # имя nunu в этом файле занято маршрутом /nunu
    await cb.answer()
    text, note = await asyncio.to_thread(game.deed_answer, cb.data, cb.from_user.id)
    if cb.message:
        try:
            rows = cb.message.reply_markup.inline_keyboard if cb.message.reply_markup else []
            await cb.message.edit_reply_markup(reply_markup=InlineKeyboardMarkup(inline_keyboard=rows[-1:]) if rows else None)
        except Exception:
            pass
        await cb.message.answer(_ut(cb)(text))
    if note:
        await game._notify(note[0], note[1], game.link("garden"), pic="joint")


@router.callback_query(F.data.startswith("tr:"))
async def trust_button(cb: CallbackQuery):
    """Исход общего дела для доверия: «Получилось» / «Сорвалось» → причина; «Так и было» / «Было иначе»."""
    from . import nunu as game
    await cb.answer()
    text, more, notes = await asyncio.to_thread(doverie.bot_button, cb.data, cb.from_user.id)
    if cb.message:
        try:
            await cb.message.edit_reply_markup(reply_markup=None)
        except Exception:
            pass
        if text:
            kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=_ut(cb)(t), callback_data=d)]
                                                       for t, d in more]) if more else None
            await cb.message.answer(_ut(cb)(text), reply_markup=kb)
    for to, t, btns in notes:
        await game._notify(to, t, game.link("garden"), pic="joint", btns=btns or None)


@router.callback_query(F.data.startswith("hp:"))
async def help_button(cb: CallbackQuery):
    """Просьба о помощи: «Помогу» / «Знаю, кто поможет» / «Сейчас не могу»; автору — можно ли спросить дальше."""
    from . import nunu as game
    await cb.answer()
    text, notes = await asyncio.to_thread(pomosh.button, cb.data, cb.from_user.id, cb.from_user.username or "")
    if cb.message:
        try:
            rows = cb.message.reply_markup.inline_keyboard if cb.message.reply_markup else []
            await cb.message.edit_reply_markup(reply_markup=InlineKeyboardMarkup(inline_keyboard=rows[-1:]) if rows else None)
        except Exception:
            pass
        await cb.message.answer(_ut(cb)(text), parse_mode="HTML")
    for to, t, kw in notes:
        await game._notify(to, t, kw.pop("url"), **({"pic": "help"} | kw))


@router.callback_query(F.data.startswith("mt:"))
async def meet_button(cb: CallbackQuery):
    """Приглашение познакомиться: «🤝 Принять знакомство» / «Позже». Кнопки ответа убираем, «Открыть» оставляем."""
    from . import nunu as game
    await cb.answer()
    text, notes = await asyncio.to_thread(game.meet_button, cb.data, cb.from_user.id, cb.from_user.first_name or "Друг")
    if cb.message:
        try:
            rows = cb.message.reply_markup.inline_keyboard if cb.message.reply_markup else []
            await cb.message.edit_reply_markup(reply_markup=InlineKeyboardMarkup(inline_keyboard=rows[-1:]) if rows else None)
        except Exception:
            pass
        if text:
            await cb.message.answer(_ut(cb)(text))
    for to, t, url, kw in notes:
        await game._notify(to, t, url, **kw)


@router.callback_query()
async def any_callback(cb: CallbackQuery):
    await cb.answer()
    if cb.message and cb.message.chat.type == "private":  # старые кнопки из лички
        lang = lang_of(cb.from_user.language_code)
        await cb.message.answer(TEXTS[lang], parse_mode="HTML", reply_markup=kb(lang))


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)  # список адресов API наружу не показываем


class HeadAsGet:
    """HEAD → тот же ответ, что GET (без тела: uvicorn сам отбросит его по исходному scope). Иначе 405 для роботов и проверок."""
    def __init__(self, a):
        self.a = a

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["method"] == "HEAD":
            scope = dict(scope, method="GET")  # копия: исходный scope uvicorn остаётся HEAD
        await self.a(scope, receive, send)


@app.middleware("http")
async def site_langs(request: Request, call_next):
    """/en/… и /uk/… — те же страницы сайта, переведённые на сервере (для поисковиков); у всех трёх — hreflang."""
    m = re.match(r"^/(en|uk)(/.*)?$", request.url.path)
    lang, base = (m[1], m[2] or "/") if m else ("ru", request.url.path)
    if request.method != "GET" or not i18n_web.localized(base):
        return await call_next(request)
    if m:
        request.scope["path"], request.scope["raw_path"] = base, base.encode()
        request.scope["jd_lang"] = lang  # страница может сама взять текст на нужном языке (app/opros.py)
    r = await call_next(request)
    if r.status_code != 200 or not r.headers.get("content-type", "").startswith("text/html"):
        return r
    body = b"".join([c async for c in r.body_iterator]).decode()
    return HTMLResponse(i18n_web.page(body, lang, base), headers={k: v for k, v in r.headers.items() if k != "content-length"})


GA = ('<script async src="https://www.googletagmanager.com/gtag/js?id=G-W0DL15RH86"></script>'
      '<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments)}'
      'gtag("js",new Date());gtag("config","G-W0DL15RH86");</script>')


@app.middleware("http")
async def analytics(request: Request, call_next):
    """Google Analytics (уникальные посетители) — в каждую HTML-страницу сайта и игры, кроме админки."""
    r = await call_next(request)
    if r.status_code != 200 or "/admin" in request.url.path or not r.headers.get("content-type", "").startswith("text/html"):
        return r
    body = b"".join([c async for c in r.body_iterator]).decode()
    if "</head>" in body and "G-W0DL15RH86" not in body:
        body = body.replace("</head>", GA + "</head>", 1)
    return HTMLResponse(body, headers={k: v for k, v in r.headers.items() if k not in ("content-length", "etag", "last-modified")})


SECURE = {"Strict-Transport-Security": "max-age=31536000",  # браузер ходит только по HTTPS
          "X-Content-Type-Options": "nosniff", "Referrer-Policy": "strict-origin-when-cross-origin"}


@app.middleware("http")
async def secure_headers(request: Request, call_next):
    """Защитные заголовки на каждый ответ (свои у админки не трогаем)."""
    r = await call_next(request)
    for k, v in SECURE.items():
        r.headers.setdefault(k, v)
    return r


app.middleware("http")(vhod.gate)  # новичок без теста и приглашения видит только вход
app.add_middleware(HeadAsGet)  # снаружи site_langs: тот видит HEAD как GET
app.include_router(nunu.router)  # до catch-all внизу
app.include_router(nunu.pages)  # /i/<id> — личная карточка-приглашение для скопированной ссылки
app.include_router(nunu_admin.router)  # комната администратора /nunu/admin
app.include_router(nunu_subs.router)  # ситуации участников
app.include_router(nunu_reports.router)  # жалобы участников
app.include_router(nunu_reports.admin)
app.include_router(nunu_mood.admin)  # опыт «Как ты сейчас?»
app.include_router(rules.admin)  # рассылка о правилах
app.include_router(obmen.router)  # обмен /obmen
app.include_router(pomosh.router)  # «Нужна помощь»: просьбы друзьям
app.include_router(doverie.router)  # уровень доверия
app.include_router(mir.router)  # мир поселений /mir
app.include_router(vhod.router)  # тест входа; до more: там /more/{name}
app.include_router(predlozheniya.router)  # предложения сообщества /predlozheniya
app.include_router(more.router)  # море на главной: бутылки для гостя, перенос в Telegram
app.include_router(opros.router)  # Опрос доверия: опросы /opros
app.include_router(opros.admin)
app.include_router(admin_more.admin)  # админка: обмен, люди, рассылка, напоминания, страницы, копия базы
# Страница Mini App: светлая карточка в стиле промо, не зависит от темы Telegram.
# Ссылки t.me открываем через Telegram.WebApp — иначе WebView грузит их внутри себя.
PAGE = f"""<!doctype html><html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<script src="https://telegram.org/js/telegram-web-app.js"></script>
<style>
*{{box-sizing:border-box}}
body{{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;padding:24px 16px;
 font-family:Inter,-apple-system,"Segoe UI",Roboto,sans-serif;color:#1A0F1C;
 background:radial-gradient(120% 80% at 10% 0%,#FFE4EC 0%,transparent 60%),
 radial-gradient(100% 70% at 100% 100%,#EFE4FF 0%,transparent 60%),#FFF7FA}}
.card{{width:100%;max-width:420px;background:#fff;border-radius:24px;padding:32px 24px 24px;
 box-shadow:0 12px 40px rgba(123,63,228,.14);text-align:center;animation:up .5s ease-out both}}
.ico{{font-size:56px;line-height:1;animation:fly 2.4s ease-in-out infinite}}
h1{{font-size:22px;line-height:1.25;margin:16px 0 12px;font-weight:800}}
h1 span{{background:linear-gradient(90deg,#7B3FE4,#FF5FA2);-webkit-background-clip:text;background-clip:text;color:transparent}}
p{{font-size:15px;line-height:1.55;color:#4A3F4D;margin:0 0 12px}}
a.btn{{display:block;padding:15px;border-radius:14px;font-weight:700;font-size:16px;text-decoration:none;margin-top:10px;transition:transform .1s}}
a.btn:active{{transform:scale(.97)}}
.main{{background:linear-gradient(90deg,#7B3FE4,#FF5FA2);color:#fff}}
.sec{{background:#F3EEFB;color:#5B2DB5}}
@keyframes up{{from{{opacity:0;transform:translateY(16px)}}to{{opacity:1;transform:none}}}}
@keyframes fly{{0%,100%{{transform:translateY(0)}}50%{{transform:translateY(-6px)}}}}
</style></head><body><div class="card">
<div class="ico">🚀</div>
<h1>JoyDAO готовит <span>грандиозное обновление</span></h1>
<p>Мы ненадолго поставили бот на паузу и перестраиваем всё вокруг главного — живого общения.</p>
<p>Подпишись на канал — там первыми узнают о запуске 👇</p>
<a class="btn main" href="{html.escape(CHANNEL_URL)}">📢 Подписаться на канал</a>
</div><script>
var tg=window.Telegram&&Telegram.WebApp;
if(tg){{tg.ready();tg.expand();try{{tg.setHeaderColor("#FFF7FA");tg.setBackgroundColor("#FFF7FA")}}catch(e){{}}
 document.querySelectorAll("a.btn").forEach(function(a){{a.onclick=function(e){{e.preventDefault();tg.openTelegramLink(a.href)}}}})}}
</script></body></html>"""


# Маршрут /nunu обязан стоять до catch-all ниже, иначе игру перехватит заглушка.
@app.get("/nunu")
@app.get("/ugadai")  # дверь «Взаимопонимание» для посевов: гость сразу в партию
@app.get("/blizhe")  # дверь «Узнай ближе» для пар
@app.get("/sad")  # дверь «Сад намерений»: гость сразу сажает семя
async def nunu(request: Request):
    """Игра «Взаимопонимание» работает и на паузе. Файл перечитывается, если изменился: обновлять без перезапуска.
    Правки из админки подставляются в страницу."""
    return nunu_admin.page(request.url.path, request.scope.get("jd_lang", "ru"))


@app.get("/rules")
async def rules_page():
    """Свод правил JoyDAO — своя страница (до 30.11 был частью манифеста)."""
    return pages.render("rules")


STATIC = Path(__file__).resolve().parent.parent / "static"


def _i18n_v() -> str:
    return str(int(max((STATIC / "i18n" / f"{l}.json").stat().st_mtime for l in ("en", "uk"))))


@app.get("/i18n.js")
async def i18n_js():
    """Переводчик страниц (русский → украинский, английский). Словарь подключается с версией: обновился — браузер возьмёт новый."""
    js = (STATIC / "i18n.js").read_text(encoding="utf-8").replace('window.I18N_V||""', f'"{_i18n_v()}"', 1)
    return Response(js, media_type="application/javascript", headers={"Cache-Control": "public, max-age=300"})


@app.get("/i18n/{lang}.js")
async def i18n_dict(lang: str):
    if lang not in ("en", "uk"):
        return Response("I18N_SET({})", media_type="application/javascript")
    d = (STATIC / "i18n" / f"{lang}.json").read_text(encoding="utf-8")
    return Response(f"I18N_SET({d})", media_type="application/javascript",
                    headers={"Cache-Control": "public, max-age=604800"})  # адрес меняется с версией словаря


@app.get("/robots.txt")
async def robots():
    """SEO: в поиск — лендинг и правила; игра, админка и API — нет."""
    return PlainTextResponse("User-agent: *\nAllow: /\nDisallow: /nunu\n"
                             f"Sitemap: {landing.SITE}/sitemap.xml\n")


@app.get("/og.png")
async def og_image():
    """Старый адрес превью: теперь отдаёт новую картинку JoyDAO (04.12, без «Ну-ну») — для сохранённых в админке ссылок."""
    return FileResponse(Path(__file__).resolve().parent.parent / "static" / "img" / "og-joydao2.jpg", media_type="image/jpeg",
                        headers={"Cache-Control": "public, max-age=86400"})


@app.get("/favicon.ico")
@app.get("/favicon.svg")
async def favicon(request: Request):
    n = request.url.path.lstrip("/")
    return FileResponse(Path(__file__).resolve().parent.parent / "static" / n,
                        media_type="image/svg+xml" if n.endswith("svg") else "image/x-icon",
                        headers={"Cache-Control": "public, max-age=604800"})


@app.get("/m3d/{name}")
async def model3d(name: str):
    """3D-модели участка (static/models: *.glb из Poly Haven, CC0) и загрузчик GLTF для three.js.
    Новую версию модели класть под новым именем: кэш браузера 30 дней."""
    p = Path(__file__).resolve().parent.parent / "static" / "models" / name
    if not re.fullmatch(r"[A-Za-z0-9_-]+\.(glb|js)", name) or not p.is_file():
        return Response(status_code=404)
    return FileResponse(p, media_type="model/gltf-binary" if name.endswith(".glb") else "text/javascript",
                        headers={"Cache-Control": "public, max-age=2592000"})


@app.get("/img/{name}")
async def page_img(name: str):
    return pages.img(name)


@app.get("/pro-{k}")
async def page_intro(k: str):
    """Страничка двери «что это и зачем» (app/pages.py INTRO)."""
    if k == "poselenie":  # старый адрес шестого моста
        return RedirectResponse("/pro-mir", 301)
    return pages.intro(k)


@app.get("/o-joydao")
async def page_o_joydao():
    """Прежняя главная с рассказом о проекте: в запасе, пока на / море. Море выключили — она снова на /."""
    return nunu_admin.landing_page("/o-joydao") if more.on() else RedirectResponse("/", 302)


@app.get("/uchastok")
async def page_uchastok():
    return pages.render("uchastok")


@app.get("/poselenie")
async def page_poselenie():
    """3D-макет поселения JoyDAO с экскурсией (static/poselenie.html, three.js)."""
    f = Path(__file__).resolve().parent.parent / "static" / "poselenie.html"
    return HTMLResponse(f.read_text(encoding="utf-8").replace("%BOT%", config.BOT_TOKEN.split(":")[0]).replace("</body>", landing.tg_js() + "</body>"))


@app.get("/mir")
async def page_mir():
    """Карта мира с поселениями JoyDAO (static/mir.html, app/mir.py)."""
    f = Path(__file__).resolve().parent.parent / "static" / "mir.html"
    h1 = ('<h1 style="position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap">'
          'Мир JoyDAO — карта поселений</h1>')  # на странице только карта: заголовок для поиска и экранного диктора
    return HTMLResponse(f.read_text(encoding="utf-8").replace("%BOT%", config.BOT_TOKEN.split(":")[0]).replace("<body>", "<body>" + h1, 1)
                        .replace("</body>", landing.tg_js() + "</body>"))


@app.get("/esli-to")
async def page_esli_to():
    return pages.render("esli-to")


@app.get("/voprosy-dlya-pary")
async def page_voprosy():
    return pages.render("voprosy-dlya-pary")


@app.get("/bank-vremeni")
async def page_bank():
    return pages.render("bank-vremeni")


@app.get("/kak-sozdat-soobshchestvo")
async def page_community():
    return pages.render("kak-sozdat-soobshchestvo")


@app.get("/kak-naiti-ekoposelenie")
async def page_ecovillage():
    return pages.render("kak-naiti-ekoposelenie")


@app.get("/kak-naiti-druzei")
async def page_friends():
    return pages.render("kak-naiti-druzei")


@app.get("/komu-mozhno-doveryat")
async def page_whom_to_trust():
    return pages.render("komu-mozhno-doveryat")


@app.get("/kak-sprosit")
async def page_ask(request: Request):
    """Справочник: как составить вопрос для поиска и ИИ и куда обратиться, для любой страны (app/sprosit.py)."""
    return sprosit.page(request)


@app.get("/svet")
async def page_svet():
    return pages.render("svet")


@app.get("/svet/karta")
async def page_svet_karta():
    return svet_karta.page()


@app.get("/svet/lines")
async def svet_lines(lat: float = 48.44, lon: float = 22.72):
    return await asyncio.to_thread(svet_karta.lines, lat, lon)


@app.get("/svet/api")
async def svet_api(reg: str = "", grp: str = ""):
    return await asyncio.to_thread(svet.web, reg, grp)


@app.get("/svet/addr")
async def svet_addr(reg: str = "", step: str = "", q: str = "", cid: str = "", sid: str = "", city: str = "", full: int = 0):
    try:
        return await asyncio.to_thread(svet.web_addr, reg, step, q, cid, sid, city, svet._get, bool(full))
    except Exception as e:
        logging.info("Адрес на сайте %s %s: %s", reg, step, e)
        return {"err": 1}


@app.get("/svet/{reg}")
@app.get("/svet/{reg}/{grp}")
async def svet_queue(reg: str, grp: str = ""):
    """Страница области и очереди (после /svet/api, /svet/addr, /svet/karta, /svet/lines)."""
    return await asyncio.to_thread(pages.svet_page, reg, grp)


app.post("/nunu/api/svet")(svet.api)  # кнопка внутри Telegram: бот присылает настройку в чат


@app.get("/if-then")  # короткий адрес генератора плана
async def page_if_then():
    return RedirectResponse("/esli-to#plan", status_code=301)


@app.get("/ot-avtora")
async def page_author():
    return pages.render("ot-avtora")


@app.get("/manifest")
async def page_manifest():
    return pages.render("manifest")


@app.get("/sitemap.xml")
async def sitemap():
    pro = tuple((f"/pro-{k}", "0.6") for k in pages.INTRO)  # все странички мостов; /uk/, /en/ — только у переведённых (i18n_web.LOC)
    u = "".join(f"<url><loc>{landing.SITE}{i18n_web.url(l, p)}</loc><priority>{w}</priority></url>" for l in i18n_web.OG for p, w in (("/", "1.0"), *((("/o-joydao", "0.7"),) if more.on() else ()), ("/obmen", "0.8"), ("/uchastok", "0.8"), ("/esli-to", "0.8"), ("/svet", "0.9"), *((f"/svet/{k}", "0.7") for k in svet.REG), ("/voprosy-dlya-pary", "0.8"), ("/bank-vremeni", "0.8"), ("/kak-sozdat-soobshchestvo", "0.8"), ("/kak-naiti-ekoposelenie", "0.8"), ("/kak-naiti-druzei", "0.8"), ("/komu-mozhno-doveryat", "0.8"), ("/kak-sprosit", "0.9"), *pro, ("/manifest", "0.6"), ("/predlozheniya", "0.6"), ("/rules", "0.5"), ("/ot-avtora", "0.5"))
                if l == "ru" or i18n_web.localized(p)) + opros.sitemap() + f"<url><loc>{landing.SITE}/poselenie</loc><priority>0.8</priority></url><url><loc>{landing.SITE}/mir</loc><priority>0.7</priority></url>"  # очереди /svet/<место>/<очередь> — ссылками со страниц областей
    return Response('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                    + u + "</urlset>", media_type="application/xml")


@app.get("/{path:path}")
async def page(request: Request, path: str = ""):
    """Сайт: лендинг из админки (раздел «Лендинг»). Остальные адреса — честная 404, а не копия главной (дубли вредят поиску)."""
    if path.strip("/") in ("", "index.html"):
        return more.page() if more.on() else nunu_admin.landing_page()
    t = "/" + path.strip("/")
    if path.endswith("/") and re.fullmatch(r"(/[\w.-]+)+", t):  # /obmen/ → /obmen (корень, /en/, /uk/ сюда не доходят)
        q = request.url.query
        return RedirectResponse(t + ("?" + q if q else ""), 301)
    return HTMLResponse(f'<!doctype html><html lang="ru"><head><meta charset="utf-8">{landing.I18N}<meta name="viewport" content="width=device-width,initial-scale=1">'
                        f'<meta name="robots" content="noindex"><title>Страница не найдена · JoyDAO</title>{landing.ICON}<style>{landing.CSS}</style></head>'
                        f'<body><main class="w" style="padding:80px 20px"><h1>Такой страницы нет</h1><p><a href="/">На главную →</a></p></main></body></html>', 404)


log = logging.getLogger("joydao")
# Профиль бота. Русские имя, «О боте» и описание задаёт сам пользователь в @BotFather — код их НЕ трогает
# (раньше код при каждом перезапуске возвращал старый текст поверх правки в BotFather).
# Профиль на других языках: Telegram показывает его людям с этим языком приложения.
PROFILE = {
    "uk": ("JoyDAO", "JoyDAO — мости довіри. Пізнай друзів ближче, саджай наміри, ділися достатком.",
           "JoyDAO — простір, де люди будують мости довіри.\n\n"
           "🤝 Взаєморозуміння: відповідай на запитання й подивись, наскільки друзі розуміють тебе.\n"
           "💞 Пізнай ближче: запитання для пари.\n"
           "🌱 Сад намірів: план «якщо — то» на тиждень.\n"
           "🔄 Обмін: ділися врожаєм, речами й уміннями з сусідами.\n"
           "🏡 Ділянка мрії: намалюй свій маєток у 3D.\n\n"
           "Без анкет, почати можна одразу."),
    "en": ("JoyDAO", "JoyDAO — bridges of trust. Know your friends better, plant intentions, share your abundance.",
           "JoyDAO is a place where people build bridges of trust.\n\n"
           "🤝 Mutual understanding: answer questions and see how well your friends understand you.\n"
           "💞 Get closer: questions for couples.\n"
           "🌱 Garden of intentions: an “if — then” plan for the week.\n"
           "🔄 Exchange: share harvest, things and skills with your neighbours.\n"
           "🏡 Dream home: draw your house and garden in 3D.\n\n"
           "No forms to fill in — start right away."),
}


async def setup_profile(bot: Bot) -> None:
    """Кнопка меню и команды — из кода; русский профиль — только из @BotFather."""
    try:
        if svet.solo():  # у @JOYDAO_bot команд нет, /svet — в боте света
            await bot.delete_my_commands()
        else:
            await bot.set_my_commands([BotCommand(command="svet", description="💡 Предупреждать об отключениях света")])
        if config.WEBAPP_URL:  # кнопка слева от поля ввода: игра с аккаунтом в один тап
            u = urlsplit(config.WEBAPP_URL)
            await bot.set_chat_menu_button(menu_button=MenuButtonWebApp(
                text="Открыть", web_app=WebAppInfo(url=f"{u.scheme}://{u.netloc}/nunu")))
    except Exception:
        log.exception("Не удалось обновить профиль бота")  # не мешаем запуску
    await clear_old_descriptions(bot)


async def clear_old_descriptions(bot: Bot) -> None:
    """Профиль на украинском и английском — из PROFILE; старые описания знакомств на прочих языках снимаем
    (пустая строка — человек видит русский профиль)."""
    from .i18n import REMOVED
    for lang, (name, about, desc) in PROFILE.items():
        try:
            if (await bot.get_my_name(language_code=lang)).name != name:
                await bot.set_my_name(name, language_code=lang)
            if (await bot.get_my_short_description(language_code=lang)).short_description != about:
                await bot.set_my_short_description(about, language_code=lang)
            if (await bot.get_my_description(language_code=lang)).description != desc:
                await bot.set_my_description(desc, language_code=lang)
        except Exception:
            log.exception("Не удалось обновить профиль бота (%s)", lang)
    for lang in ("ru", *REMOVED):
        try:
            await bot.set_my_description("", language_code=lang)
            await bot.set_my_short_description("", language_code=lang)
        except Exception:
            pass  # не мешаем запуску


async def main() -> None:
    bot = Bot(token=config.BOT_TOKEN)
    await setup_profile(bot)
    dp = Dispatcher()
    dp.include_router(opros.bot)  # раньше общего: /start op-…, кнопки и ввод страны
    sbot = Bot(token=config.SVET_BOT_TOKEN) if svet.solo() else None  # 17.12: свет — отдельный бот
    dp.include_router(svet.MOVED if sbot else svet.router)  # раньше общего: ввод улицы и геолокация для графика света
    dp.include_router(router)
    server = uvicorn.Server(uvicorn.Config(app, host=config.HOST, port=config.PORT, log_level="info"))
    tasks = [asyncio.create_task(dp.start_polling(bot)), asyncio.create_task(server.serve()),
             asyncio.create_task(remind_loop()), asyncio.create_task(nunu_subs.loop()),
             asyncio.create_task(nunu_wx.loop(bot)), asyncio.create_task(nunu_mood.loop(bot)),
             asyncio.create_task(svet.loop(sbot, bot) if sbot else svet.loop(bot))]
    if sbot:
        try:
            await sbot.set_my_commands([BotCommand(command="svet", description="💡 Мои предупреждения и настройки")])
        except Exception:
            log.exception("Не удалось задать команды бота света")
        sdp = Dispatcher()
        sdp.include_router(svet.router)
        sdp.include_router(svet.SOLO)
        tasks.append(asyncio.create_task(sdp.start_polling(sbot, handle_signals=False)))
    _, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    for t in pending:
        t.cancel()
    await asyncio.gather(*pending, return_exceptions=True)
