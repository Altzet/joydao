"""Лендинг на главной: «чистый минимал». Всё содержимое — настройки из админки (раздел «Лендинг»),
здесь только вёрстка и тексты по умолчанию. Страница собирается на сервере: поисковики видят текст."""
from __future__ import annotations

import html
import json
import re

from . import config

# Адрес сайта для canonical, sitemap и превью ссылок (SEO). WEBAPP_URL из .env, иначе боевой домен.
SITE = re.sub(r"/nunu/?$", "", (config.WEBAPP_URL or "https://joydao.org").rstrip("/"))


# ---------- общее меню всех страниц сайта ----------
# Сайт и игра — одно целое: что можно сделать на сайте (обмен, правила, статьи), делается на сайте;
# игра тоже: кнопка «Играть» ведёт на /nunu (вход через Telegram). Открыли страницу внутри JoyDAO (Mini App) —
# кнопка становится «← На карту», ссылки t.me открывает Telegram, чужие сайты — браузер.
# Языки: русский — исходный; украинский и английский переводит static/i18n.js прямо в браузере.
I18N = '<script src="/i18n.js"></script>'
LANGS = '<span class="langs" translate="no">' + " · ".join(
    f'<a href="?lang={l}" data-lang="{l}">{l.upper()}</a>' for l in ("ru", "uk", "en")) + "</span>"
MENU = (("/", "Главная"), ("/uchastok", "Участок"), ("/esli-to", "План"), ("/opros", "Опрос доверия"), ("/manifest", "Манифест"), ("/ot-avtora", "От автора"))
HEADER_CSS = """.site{position:sticky;top:0;padding-top:calc(var(--tg-safe-area-inset-top,0px) + var(--tg-content-safe-area-inset-top,0px));z-index:9;background:var(--card,#FFFDF8);border-bottom:1px solid var(--line,#E8DEC8);font-family:inherit}
.site .sw{margin:0 auto;padding:10px clamp(16px,3vw,48px);display:flex;align-items:center;flex-wrap:wrap;gap:6px 16px}
.site .logo{display:flex;align-items:center;gap:8px;text-decoration:none;color:var(--ink,#1F2A24);font:500 16px Unbounded,"Golos Text",sans-serif;white-space:nowrap}.site .logo span{color:var(--acc,#1D7A5C)}
header.site nav{display:flex;gap:2px;margin-left:auto;overflow-x:auto;scrollbar-width:none}
.site nav a{padding:8px 11px;border-radius:10px;text-decoration:none;color:var(--muted,#5E655C);font-size:15px;white-space:nowrap}
.site nav a:hover{color:var(--ink,#1F2A24)}.site nav a[aria-current=page]{color:var(--acc,#1D7A5C);background:var(--acc-soft,#E3F1EA);font-weight:600}
.site .play{display:inline-flex;align-items:center;min-height:40px;padding:0 16px;border-radius:12px;background:var(--acc,#1D7A5C);color:var(--acc-fg,#fff);
text-decoration:none;font-weight:600;font-size:15px;white-space:nowrap}
.site .langs{font-size:13px;color:var(--muted,#5E655C);white-space:nowrap}.site .langs a{color:inherit;text-decoration:none;padding:4px 2px}
@media(max-width:760px),(pointer:coarse){.site .langs a{display:inline-block;padding:12px 5px;margin:-12px -1px}}
.site .langs a:hover,.site .langs a[aria-current]{color:var(--ink,#1F2A24)}.site .langs a[aria-current]{font-weight:600}
@media(max-width:860px){header.site nav{order:3;width:calc(100% + 16px);margin:0 -8px;flex-wrap:wrap;overflow:visible}.site nav a{padding:6px 9px;font-size:14px}.site .play{margin-left:auto}}
.site .me{display:inline-flex;align-items:center;gap:7px;min-height:36px;padding:0 10px 0 4px;border-radius:99px;text-decoration:none;color:var(--ink,#2B231B);font-size:14px;font-weight:600;white-space:nowrap;background:none;border:1px solid var(--line,#EEDDC2);cursor:pointer;font-family:inherit}
.site .me i{width:28px;height:28px;border-radius:50%;box-sizing:border-box;flex:none;color:#F0A81E;display:flex;background:center/cover}.site .me i.ph{border:2px solid;box-shadow:0 0 7px currentColor}.site .me i svg{width:100%}
.site .me.out{padding:0 14px;color:var(--acc,#1F7A5C)}.site .me[hidden]{display:none}
.me-err{position:fixed;z-index:30;top:64px;left:12px;right:12px;max-width:420px;margin:0 auto;padding:14px 16px;border-radius:14px;background:#17120E;color:#FBF3E6;font-size:15px;line-height:1.45;box-shadow:0 18px 40px -16px rgba(0,0,0,.5)}
.me-err a{color:#F0B455;font-weight:600}
.tabbar,.tb-sheet{display:none}
@media(max-width:760px){.site .sw{padding:8px 16px;flex-wrap:nowrap}header.site nav,.site .play{display:none}.site .langs{margin-left:auto}.site .me b{max-width:88px;overflow:hidden;text-overflow:ellipsis}
body{padding-bottom:calc(64px + env(safe-area-inset-bottom))}
.tabbar{display:grid;grid-template-columns:repeat(5,1fr);position:fixed;left:0;right:0;bottom:0;z-index:20;background:var(--card,#FFFAF1);border-top:1px solid var(--line,#EEDDC2);
padding:4px 2px calc(4px + env(safe-area-inset-bottom));box-shadow:0 -6px 20px -14px rgba(60,40,10,.35);transition:transform .25s ease}
.tabbar.hid{transform:translateY(110%)}
.tabbar a{min-width:0;text-align:center;display:flex;flex-direction:column;align-items:center;gap:2px;padding:5px 0 3px;text-decoration:none;color:var(--muted,#6B5F51);font-size:11.2px;line-height:1.2;-webkit-tap-highlight-color:transparent}
.tabbar svg{width:25px;height:25px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.tabbar a[aria-current=page]{color:var(--acc,#1F7A5C);font-weight:600}.tabbar a[aria-current=page] svg{stroke-width:2.2}
.tabbar .tb-m svg{width:40px;height:40px;margin-top:-16px;padding:8px;border-radius:50%;background:var(--acc,#1F7A5C);color:var(--acc-fg,#fff);box-shadow:0 6px 16px -6px rgba(31,122,92,.8)}
.tabbar .tb-m:not([aria-current]) svg{background:var(--acc-soft,#E6F2EA);color:var(--acc,#1F7A5C);box-shadow:none}
.tb-sheet.on{display:block;position:fixed;left:10px;right:10px;bottom:calc(72px + env(safe-area-inset-bottom));z-index:21;background:var(--card,#FFFAF1);
border:1px solid var(--line,#EEDDC2);border-radius:18px;padding:8px;box-shadow:0 18px 40px -16px rgba(60,40,10,.45)}
.tb-sheet a{display:block;padding:13px 14px;border-radius:12px;text-decoration:none;color:var(--ink,#2B231B);font-size:16px}.tb-sheet a[aria-current=page]{color:var(--acc,#1F7A5C);background:var(--acc-soft,#E6F2EA);font-weight:600}}
.up{position:fixed;right:16px;bottom:24px;z-index:19;width:46px;height:46px;border-radius:50%;border:1px solid var(--line,#EEDDC2);background:var(--card,#FFFAF1);color:var(--acc,#1F7A5C);
display:flex;align-items:center;justify-content:center;cursor:pointer;box-shadow:0 8px 22px -10px rgba(60,40,10,.5);opacity:0;visibility:hidden;transform:translateY(12px);transition:.25s ease}
.up.on{opacity:1;visibility:visible;transform:none}.up svg{width:22px;height:22px;fill:none;stroke:currentColor;stroke-width:2.2;stroke-linecap:round;stroke-linejoin:round}
@media(max-width:760px){.up{bottom:calc(78px + env(safe-area-inset-bottom))}}
@media(max-width:350px){.site .sw{column-gap:8px}.site .me,.site .me.out{padding:0 8px}}"""
# обмен с 23.12 живёт в паспорте друга (карта → остров); общая страница /obmen открывается по ссылкам, в меню её нет
# нижнее меню телефона: 3 раздела + «Ещё» (остальные пункты MENU); иконки — линии, как в приложениях
IC = {"mosty": '<path d="M3 15c3-5 15-5 18 0"/><path d="M3 15v4M21 15v4M7.5 11.6V19M12 10.6V19M16.5 11.6V19M3 19h18"/>',
      "sad": '<path d="M12 21v-9"/><path d="M12 12C12 8 9 6 5 6c0 4 3 6 7 6z"/><path d="M12 14c0-3.5 2.5-5.5 7-5.5 0 3.5-2.5 5.5-7 5.5z"/>',
      "day": '<rect x="4" y="5" width="16" height="15" rx="2.5"/><path d="M4 9.5h16M8.5 3v4M15.5 3v4M9 14.5l2.2 2.2 4-4"/>',
      "plot": '<rect x="3.5" y="4.5" width="17" height="15" rx="2.2"/><path d="M3.5 12.5h7v7M10.5 4.5V8"/><circle cx="16" cy="11" r="2.2"/><path d="M16 13.2V16"/>',
      "more": '<circle cx="5.5" cy="12" r="1.4"/><circle cx="12" cy="12" r="1.4"/><circle cx="18.5" cy="12" r="1.4"/>'}
# меню приложения (23.12), то же в static/nunu.html (NAV/NI): «Карта» по центру, страницы сайта — в «Ещё»
TABS = (("/nunu?to=day", "Сегодня", "day"), ("/sad", "Сад", "sad"), ("/nunu?to=map", "Карта", "mosty"), ("/nunu?startapp=plot", "Участок", "plot"))
# профиль в шапке: вход общий для всего сайта (localStorage "obmen-login", его же читают /obmen и /nunu, живёт 30 дней).
# Вошёл — аватар и имя открывают настройки (28.12); нет — «Войти» в один тап: окно Telegram (кто уже входил в этом
# браузере, только подтверждает). Внутри Telegram вход и так автоматический — кнопка не нужна.
# Кружок у имени — огонёк цвета настроения (28.12), как meDot в static/nunu.html; цвета — MOOD оттуда же, отметки лежат в браузере
# ponytail: браузер не может сам прочитать вход в приложении Telegram — это закрыто самим Telegram
ME_JS = """<script>(function(){var b=document.querySelector(".site .me"),d,u;try{d=JSON.parse(sessionStorage.getItem("__telegram__initParams")||"{}").tgWebAppData}catch(e){}
if(d||/tgWebAppData/.test(location.hash))return;b.hidden=false;
try{u=JSON.parse(decodeURIComponent(localStorage.getItem("obmen-login")||""));if(Date.now()/1e3-u.auth_date>30*86400)u=null}catch(e){u=null}
if(u){var a=document.createElement("a");a.className="me";a.href="/nunu?to=settings";a.title="Настройки";var i=document.createElement("i"),n=document.createElement("b");
i.innerHTML='<svg viewBox="0 0 20 20" aria-hidden="true" fill="currentColor"><circle cx="10" cy="10" r="9.8" opacity=".3"/><circle cx="10" cy="10" r="7" opacity=".5"/><circle cx="10" cy="10" r="4.6"/><circle cx="10" cy="10" r="2.7" fill="#FFFBE0"/></svg>';
try{var C=["#F2B544","#5DCAA5","#F0997B","#9C93E6"],q=-1,h=72;JSON.parse(localStorage.getItem("nunu-mood")||"[]").forEach(function(m){var t=(Date.now()-Date.parse(m.t))/36e5;if(C[m.q]&&t>=0&&t<h){h=t;q=m.q}});if(q>=0)i.style.color=C[q]}catch(e){}
if(u.photo_url){var f=new Image();f.onload=function(){i.textContent="";i.className="ph";i.style.backgroundImage="url("+JSON.stringify(f.src)+")"};f.src=u.photo_url}
n.textContent=u.first_name||"Профиль";
a.append(i,n);b.replaceWith(a);return}
function ld(f){var s=document.createElement("script");s.src="https://telegram.org/js/telegram-widget.js?22";s.onload=f;s.onerror=function(){s.remove();if(f)no()};document.head.appendChild(s)}
function no(){if(document.querySelector(".me-err"))return;var e=document.createElement("p"),a=document.createElement("a");e.className="me-err";e.setAttribute("role","alert");
a.href="https://t.me/%(name)s";a.textContent="открой JoyDAO в Telegram";e.append("Не удалось загрузить вход Telegram. Проверь соединение или ",a);document.body.appendChild(e);setTimeout(function(){e.remove()},10000)}
addEventListener("load",function(){setTimeout(function(){if(!window.Telegram||!Telegram.Login)ld()},1500)});  /* заранее: окно входа должно открыться прямо по нажатию */
b.onclick=function(){function go(){Telegram.Login.auth({bot_id:"%(bot)s",request_access:"write"},function(v){if(!v)return;
try{localStorage.setItem("obmen-login",encodeURIComponent(JSON.stringify(v)))}catch(e){}location.reload()})}
window.Telegram&&Telegram.Login?go():ld(go)}})()</script>"""
# кнопка «Наверх»: видна, когда человек ушёл дальше экрана вниз и потянул страницу вверх (хочет вернуться);
# при прокрутке вниз и у верха прячется — читать не мешает. Копия в static/nunu.html (#up).
UP = ('<button class="up" type="button" aria-label="Наверх" title="Наверх"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 19V5M5.5 11.5 12 5l6.5 6.5"/></svg></button>'
      '<script>(function(){var b=document.querySelector(".up"),y=scrollY;b.onclick=function(){scrollTo({top:0,behavior:"smooth"})};'
      'addEventListener("scroll",function(){var n=scrollY;if(Math.abs(n-y)<8&&n>innerHeight)return;b.classList.toggle("on",n<y&&n>innerHeight);y=n},{passive:true})})()</script>')
TAB_JS = """<script>(function(){var t=document.querySelector(".tabbar"),m=document.querySelector(".tb-sheet"),y=scrollY;
addEventListener("scroll",function(){var n=scrollY;if(Math.abs(n-y)<8)return;var h=n>y&&n>80;t.classList.toggle("hid",h);if(h)m.classList.remove("on");y=n},{passive:true});
t.querySelector(".tb-more").onclick=function(e){e.preventDefault();m.classList.toggle("on")};
document.addEventListener("click",function(e){if(!e.target.closest(".tabbar,.tb-sheet"))m.classList.remove("on")})})()</script>"""
LOGO = ('<svg width="30" height="30" viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="8" fill="#86C3D4"/>'
        '<ellipse cx="12" cy="20" rx="8" ry="4" fill="#F3E8CF"/><ellipse cx="12" cy="18.5" rx="6" ry="2.8" fill="#A9D872"/>'
        '<path d="M12 18v-5M12 14c-2 0-3-1-3-2.5 2 0 3 1 3 2.5zM12 14c2 0 3-1 3-2.5-2 0-3 1-3 2.5z" stroke="#2E7D5B" stroke-width="1.2" fill="none"/>'
        '<path d="M18.5 18.5q3.5-2.5 6.5-1" stroke="#BA7517" stroke-width="1.6" fill="none"/><ellipse cx="26" cy="19.5" rx="3" ry="1.6" fill="#F3E8CF"/></svg>')
# raw-строка: иначе \b в регулярке JS становится символом backspace (кнопка бота в Telegram молчала до 09.12)
# Вошёл (в Telegram или на сайте) — кнопки мостов открываются здесь же (data-web); гостя ведут в бота (27.12)
# 28.12 правило пользователя: ссылки на внешние ресурсы открываются в новом окне. Один обработчик на все страницы, видит и ссылки из админки;
# свой бот (t.me/…JoyDAO_bot) — это сам JoyDAO, он открывается как прежде. Внутри Telegram ссылки ведёт go().
TG_JS = r"""<script>document.addEventListener("click",function(e){var a=e.target.closest&&e.target.closest("a[href]");
if(!a||!/^https?:$/.test(a.protocol)||a.origin===location.origin||/^https:\/\/t\.me\/\w*joydao_bot\b/i.test(a.href))return;a.target="_blank";a.relList.add("noopener")},true);
(function(){var d,u;function web(){document.querySelectorAll("a[data-web]").forEach(function(a){a.href=a.dataset.web;a.removeAttribute("data-web")})}
try{d=JSON.parse(sessionStorage.getItem("__telegram__initParams")||"{}").tgWebAppData}catch(e){}
if(!d&&!/tgWebAppData/.test(location.hash)){try{u=JSON.parse(decodeURIComponent(localStorage.getItem("obmen-login")||""));if(Date.now()/1e3-u.auth_date<30*86400)web()}catch(e){}return}
web();
document.querySelectorAll('a[href^="https://t.me/%(bot)s/"],a[href="/nunu"],a[href="/nunu?to=map"]').forEach(function(a){var m=a.classList.contains("play")||a.classList.contains("sp")||a.classList.contains("tb-m");a.href=m?"/nunu?to=map":"/nunu";if(a.classList.contains("play"))a.textContent="← На карту"});
function go(){if(!window.Telegram)return;var W=Telegram.WebApp;W.ready();if(document.body.dataset.back!=="own")try{W.BackButton.show();W.BackButton.onClick(function(){history.length>1?history.back():location.href="/nunu"})}catch(e){}
document.addEventListener("click",function(e){var a=e.target.closest&&e.target.closest("a[href]");if(!a||a.origin===location.origin)return;e.preventDefault();
var sv=/^https:\/\/t\.me\/%(bot)s\?start=(svet[\w-]*)(?![\w-])/.exec(a.href);if(sv&&W.initData){var t=a.textContent;a.textContent="…";fetch("/nunu/api/svet?start="+sv[1],{method:"POST",headers:{"X-Init-Data":W.initData}}).then(function(r){if(!r.ok)throw 0;a.textContent="✓ Бот прислал настройку в чат";setTimeout(function(){W.close()},1500)}).catch(function(){a.textContent=t;a.insertAdjacentHTML("afterend","<p>Напиши боту @%(bot)s команду /svet</p>")});return}
/^https:\/\/t\.me\//.test(a.href)?W.openTelegramLink(a.href):W.openLink(a.href)},true)}
if(window.Telegram&&Telegram.WebApp)go();else{var s=document.createElement("script");s.src="https://telegram.org/js/telegram-web-app.js";s.onload=go;document.head.appendChild(s)}})()</script>"""


def _brand(b: str) -> str:
    """«JoyDAO · X»: «· X» цветом действия, как в брендбуке."""
    a, sep, c = b.partition(" · ")
    return html.escape(a) + (f"<span> · {html.escape(c)}</span>" if sep else "")


def menu() -> list:
    """Меню сайта: из админки («Страницы сайта» → «Меню»), пусто там — MENU из кода."""
    from . import admin_more
    return [tuple(x) for x in admin_more.get("menu")["items"]] or list(MENU)


def header(cur: str, brand: str = "JoyDAO") -> str:
    """Шапка с меню: одна на весь сайт, текущая страница отмечена."""
    nav = "".join(f'<a href="{E(u)}"{" aria-current=page" if u == cur else ""}>{E(t)}</a>' for u, t in menu())
    return (f'<header class="site"><div class="sw"><a class="logo" href="/">{LOGO}{_brand(brand)}</a>'
            f'<nav aria-label="Разделы сайта">{nav}</nav>{LANGS}<button class="me out" type="button" hidden>Войти</button><a class="play" href="/nunu?to=map">Карта</a></div></header>'
            + tabbar(cur) + UP + ME_JS % {"bot": config.BOT_TOKEN.split(":")[0], "name": config.BOT_USERNAME})


def tabbar(cur: str) -> str:
    """Нижнее меню телефона: при прокрутке вниз прячется, при прокрутке вверх появляется."""
    ic = lambda k: f'<svg viewBox="0 0 24 24" aria-hidden="true">{IC[k]}</svg>'
    main = {u for u, _, _ in TABS}
    rest = [(u, {"/": "Сайт JoyDAO", "/uchastok": "Про участок"}.get(u, t)) for u, t in [*menu(), *([] if any(u == "/predlozheniya" for u, _ in menu()) else [("/predlozheniya", "Предложения")])] if u not in main]
    tabs = "".join(f'<a href="{u}"{" class=tb-m" if k == "mosty" else ""}{" aria-current=page" if u == cur else ""}>{ic(k)}{t}</a>'
                   for u, t, k in TABS)
    more = any(u == cur for u, _ in rest)
    return (f'<nav class="tabbar" aria-label="Меню">{tabs}<a href="#" class="tb-more"{" aria-current=page" if more else ""}>{ic("more")}Ещё</a></nav>'
            '<nav class="tb-sheet" aria-label="Ещё">' + "".join(
                f'<a href="{E(u)}"{" aria-current=page" if u == cur else ""}>{E(t)}</a>' for u, t in rest) + "</nav>" + TAB_JS)


def tg_js() -> str:
    """В конец body любой страницы: поведение внутри Telegram."""
    return TG_JS % {"bot": config.BOT_USERNAME}


def absu(u: str) -> str:
    return SITE + u if u.startswith("/") else u


LP_V = 4  # 18.12: всё на главной — из админки; norm() один раз переносит в неё прежние подмены из кода; v3 — мост JOY
HERO_TITLE = "Доверие начинается\nс честного ответа"
MOST_DOVERIA = {"t": "Опрос доверия", "d": "Каким профессиям доверяют люди? Ответь и посмотри рейтинг: от уважения до позора.",
                "img": "/img/dver-doverie2.webp", "u": "/opros"}
MOST_JOY = {"t": "JOY — мера доверия", "d": "Как мы меряем доверие: JOY растёт от дел, которые подтвердил другой человек. Купить или потратить его нельзя.",
            "img": "/img/dver-joy2.webp", "u": "/nunu?to=trust"}  # 18.12: мост-рассказ о концепции JOY (pages.INTRO["joy"])
BLOCKS = {"hero": "Первый экран", "doors": "Мосты", "start": "Как начать", "how": "Ценности", "author": "От автора", "features": "Инструменты",
          "science": "Куда мы идём", "cta": "Призыв", "faq": "Вопросы"}


def default() -> dict:
    ch = config.CHANNEL_ID.lstrip("@") if config.CHANNEL_ID.startswith("@") else "joydao"
    return {
        "brand": "JoyDAO",
        "seo": {"title": "JoyDAO — мосты доверия: тест на дружбу, вопросы для пары, трекер привычек, обмен вещами",
                "desc": "JoyDAO — площадка взаимопонимания и доверия: тест на дружбу и вопросы для друзей, вопросы для пары, сад намерений (трекер привычек и план «если — то»), обмен вещами по уровню доверия, планировщик участка в 3D и рейтинг доверия к профессиям."},
        "links": {"play": f"https://t.me/{config.BOT_USERNAME}/{config.NUNU_APP}", "channel": f"https://t.me/{ch}",
                  "chat": ""},
        "v": LP_V,
        "order": ["hero", "doors", "start", "how", "features", "author", "science", "faq", "cta"],
        "off": [],
        "hero": {"kicker": "Площадка JoyDAO", "title": "JoyDAO — мосты\nдоверия",
                 "sub": "",
                 "cta": "Выбрать мост", "cta2": "Во что мы верим", "img": ""},
        "doors": {"title": "Попробуй сразу", "sub": "Выбери мост и войди через Telegram в один тап.", "items": [
            MOST_DOVERIA,
            MOST_JOY,
            {"t": "Понимание", "d": "Ты отвечаешь на карточки за друга, а друг за тебя. Потом каждый открывает, что о нём думают. Вдвоём или всей компанией.", "img": "/img/dver-drug.webp", "u": "/ugadai"},
            {"t": "Узнай ближе", "d": "Вопросы для двоих: ты отвечаешь за близкого человека, а он за тебя. Откройте ответы и поговорите.", "img": "/img/dver-para.webp", "u": "/blizhe"},
            {"t": "Сад намерений", "d": "Посади намерение на неделю и вырасти его делами, в своём темпе.", "img": "/img/dver-sad.webp", "u": "/sad"},
            {"t": "Обмен", "d": "Урожай, вещи и умения: поделись тем, что есть в избытке, и найди нужное у соседей и друзей.", "img": "/img/dver-obmen.webp", "u": "/obmen"},
            {"t": "Участок мечты", "d": "Нарисуй дом и сад своей мечты поверх снимка со спутника и пройдись по ним в 3D.", "img": "/img/dver-uchastok.webp", "u": "/nunu?startapp=plot"},
            {"t": "Полезные технологии", "d": "Инструменты, которые берегут время и технику. Бот предупредит об отключении света за 30 минут.", "img": "/img/dver-tech2.webp", "u": "/svet", "off": True}]},  # off — скрыт на главной, галочка в админке
        "start": {"title": "Как начать за 30 секунд", "items": [
            {"t": "Выбери мост", "d": "Нажми на любой остров выше. Вход через Telegram в один тап, без анкет."},
            {"t": "Сделай первый шаг", "d": "Ответь на пару вопросов, посади намерение на неделю или выложи то, чем готов поделиться."},
            {"t": "Позови друга", "d": "Отправь ссылку другу: его ответы покажут, насколько вы понимаете друг друга."}]},
        "how": {"title": "Во что мы верим", "items": [
            {"t": "Доверие впереди сделки", "d": "Сначала мост, потом обмен. Доверие растёт понемногу: из сдержанных обещаний и дел, сделанных вместе."},
            {"t": "Ценность создают дела", "d": "Время, руки, умения, урожай и запасы — вот настоящее богатство. Час жизни одного человека равен часу другого."},
            {"t": "Решения — на науке", "d": "Лучший ответ рождается из проверки: исследования, данные, опыт. Где опоры мало, честно говорим «гипотеза» и проверяем её."},
            {"t": "Каждый ценен", "d": "Мы видим в людях людей. У каждого есть что дать, и каждый здесь нужен."}]},
        "author": {"title": "От автора", "text": "Мне близка идея, что большие изменения начинаются с малого. Одного честного разговора. Одного выполненного обещания. Одного посаженного дерева. Одного поступка, который делает чей-то день лучше.\n\nJoyDAO — это эксперимент, который развивается вместе с людьми. Мне хочется, чтобы он стал местом, где виртуальное помогает настоящему. Где знакомство может перерасти в дружбу, намерение — в поступок, а маленькое действие — в большое изменение.",
                   "sign": "С теплом, автор JoyDAO", "img": ""},
        "features": {"title": "Наши инструменты", "items": [
            {"t": "Мосты", "d": "У каждого свой остров. Отвечайте на вопросы друг друга, делайте общие дела, и между островами растут мосты доверия, а в саду — ваши намерения.", "img": "", "u": "/nunu"},
            {"t": "Участок", "d": "Если твоя цель — свой дом и земля, нарисуй участок поверх снимка со спутника и пройдись по нему в 3D.", "img": "", "u": "/uchastok"},
            {"t": "План", "d": "План «если — то»: заранее реши, что сделаешь, когда появится помеха. Так намерение доходит до дела.", "img": "", "u": "/esli-to"}]},
        "science": {"title": "Куда мы идём", "items": [
            {"t": "Сегодня", "d": "Делимся урожаем своего участка и меняемся с друзьями по мостам доверия."},
            {"t": "Завтра", "d": "Общая база, к которой подключаются сообщества, готовые делиться запасами и своей продукцией."},
            {"t": "Цель — РОЭ", "d": "JoyDAO — путь от дефицита к изобилию: понимаем друг друга, делимся достатком, строим жизнь на ресурсах. Решения принимаем по данным и научному методу."}]},
        "cta": {"title": "Начни с одного моста", "sub": "Позови друга, положите первые доски и поделитесь тем, что есть в избытке. В Telegram или на сайте, без установки.", "btn": "Присоединиться"},
        "faq": {"title": "Вопросы", "items": [
            {"q": "Что такое JoyDAO?", "a": "Сообщество людей, которые решают вместе и держатся на истинных ценностях: доверии, честном труде и том, что выросло своими руками. ДАО — значит, правила открыты и общие для всех."},
            {"q": "Как устроен обмен?", "a": "Делишься тем, что есть в избытке: дарю, меняю или часами. Сначала с друзьями по мостам, потом с их друзьями, потом со всеми. Ценность вещи определяют два человека, которые ею меняются."},
            {"q": "Как принимаются решения?", "a": "Научным подходом: исследования, данные, проверка. Каждую идею проверяем, гипотезу честно называем гипотезой."},
            {"q": "Кто видит мои цели?", "a": "Только ты. Друг видит те дела, которые вы делаете вдвоём, а твои предложения в обмене — те, кому ты их открыл(а)."},
            {"q": "Что нужно, чтобы начать?", "a": "Только Telegram. Всё работает внутри него и здесь, на сайте."},
            {"q": "Где прочитать подробнее?", "a": "В манифесте JoyDAO: в нём наши ценности, путь к РОЭ и свод правил."}]},
        "footer": "JoyDAO · сообщество",
    }


def norm(lp) -> dict:
    """Сохранённые раньше настройки + блоки, которых тогда не было (их порядок — как по умолчанию)."""
    if not isinstance(lp, dict):
        return lp
    d, lp = default(), dict(lp)
    for k in BLOCKS:
        if k not in lp:
            lp[k] = d[k]
    if isinstance(lp.get("order"), list):
        o = [k for k in lp["order"] if k in BLOCKS]
        for k in d["order"]:
            if k not in o:  # новый блок встаёт туда, где он стоит по умолчанию
                o.insert(d["order"].index(k), k)
        lp["order"] = o
    if lp.get("v", 0) < 2 and isinstance(lp.get("doors"), dict) and isinstance(lp["doors"].get("items"), list):
        # до 18.12 код сам подменял на главной: заголовок, «Мир» → «Опрос доверия» первым, «Полезные технологии» скрыты.
        # Теперь это обычные правки в админке; старую опубликованную версию переводим так, чтобы главная не изменилась.
        if isinstance(lp.get("hero"), dict) and " ".join(str(lp["hero"].get("title", "")).split()) == "Ценность создают люди":
            lp["hero"] = {**lp["hero"], "title": HERO_TITLE}
        it = [dict(MOST_DOVERIA) if isinstance(x, dict) and x.get("u") in ("/mir", "/poselenie") else x for x in lp["doors"]["items"]]
        it = [{**x, "off": True} if isinstance(x, dict) and x.get("u") in ("/svet", "/pro-tech") else x for x in it]
        it.sort(key=lambda x: not (isinstance(x, dict) and x.get("u") == "/opros"))
        lp["doors"] = {**lp["doors"], "items": it}
        lp["v"] = 2
    if lp.get("v", 0) < 3 and isinstance(lp.get("doors"), dict) and isinstance(lp["doors"].get("items"), list):
        it = list(lp["doors"]["items"])  # мост JOY встаёт вторым, после «Опроса доверия»; убрать или скрыть — в админке
        if not any(isinstance(x, dict) and x.get("u") == MOST_JOY["u"] for x in it):
            it.insert(1 if it and isinstance(it[0], dict) and it[0].get("u") == "/opros" else 0, dict(MOST_JOY))
        lp["doors"] = {**lp["doors"], "items": it}
        lp["v"] = 3
    if lp.get("v", 0) < 4:
        # 24.12: JoyDAO Club убран, общение — в приложении. Ссылку и фразу о клубе снимаем и с опубликованной версии из админки
        if isinstance(lp.get("links"), dict) and "joydao_club" in str(lp["links"].get("chat", "")):
            lp["links"] = {**lp["links"], "chat": ""}
        if isinstance(lp.get("faq"), dict) and isinstance(lp["faq"].get("items"), list):
            lp["faq"] = {**lp["faq"], "items": [{**x, "a": x["a"].replace(" Обсуждаем в клубе @joydao_club.", "")}
                                                if isinstance(x, dict) and isinstance(x.get("a"), str) else x for x in lp["faq"]["items"]]}
        lp["v"] = 4
    return lp


def _str(x, n) -> bool:
    return isinstance(x, str) and len(x) <= n


def _url(x) -> bool:
    return isinstance(x, str) and (x == "" or re.fullmatch(r"(https://|/)[^\s\"'<>]{0,500}", x) is not None)


def check(lp) -> list[str]:
    """Только то, что безопасно вставить в страницу: строки разумной длины, ссылки https:// или свои."""
    e, d = [], default()
    if not isinstance(lp, dict):
        return ["Лендинг: настройки сломаны"]
    lp = norm(lp)
    for k in (*BLOCKS, "seo", "links"):
        if not isinstance(lp.get(k), dict):
            return [f"Лендинг: нет раздела {k}"]
    if not (_str(lp.get("brand"), 40) and lp["brand"].strip()) or not _str(lp.get("footer"), 200):
        e.append("Лендинг: название — до 40 знаков")
    if not all(_str(lp["seo"].get(k), n) for k, n in (("title", 120), ("desc", 300))):
        e.append("Лендинг: заголовок для поиска до 120 знаков, описание до 300")
    if not re.fullmatch(r"[\w-]{0,100}", str(lp["seo"].get("gsc", ""))) or not _url(lp["seo"].get("img", "")):
        e.append("Лендинг: код Google Search Console — латиница, цифры, «-» и «_»; картинка превью — ссылка или загруженный файл")
    if not all(_url(lp["links"].get(k)) for k in d["links"]) or not lp["links"].get("play"):
        e.append("Лендинг: ссылки должны начинаться с https://, ссылка «Играть» обязательна")
    if not isinstance(lp.get("order"), list) or sorted(lp["order"]) != sorted(BLOCKS) \
            or not isinstance(lp.get("off"), list) or any(k not in BLOCKS for k in lp["off"]):
        e.append("Лендинг: порядок блоков сломан")
    h = lp["hero"]
    if not all(_str(h.get(k), n) for k, n in (("kicker", 60), ("title", 120), ("sub", 400), ("cta", 40), ("cta2", 40))) \
            or not h.get("title", "").strip() or not h.get("cta", "").strip() or not _url(h.get("img", "")):
        e.append("Лендинг, первый экран: нужен заголовок и текст кнопки")
    a = lp["author"]
    if not all(_str(a.get(k), n) for k, n in (("title", 80), ("text", 2000), ("sign", 80))) or not _url(a.get("img", "")):
        e.append("Лендинг, «От автора»: текст до 2000 знаков")
    if not _str(lp["doors"].get("sub", ""), 300):
        e.append("Лендинг, «Мосты»: текст до 300 знаков")
    for k, mx in (("doors", 8), ("start", 6), ("how", 6), ("features", 8), ("science", 6), ("faq", 20)):
        b, items = lp[k], lp[k].get("items")
        if not _str(b.get("title"), 80) or not isinstance(items, list) or len(items) > mx:
            e.append(f"Лендинг, «{BLOCKS[k]}»: до {mx} пунктов")
            continue
        for i, it in enumerate(items):
            a, z = ("q", "a") if k == "faq" else ("t", "d")
            if not isinstance(it, dict) or not (_str(it.get(a), 120) and it[a].strip()) or not _str(it.get(z), 600) \
                    or not _url(it.get("img", "")) or not _url(it.get("u", "")):
                e.append(f"Лендинг, «{BLOCKS[k]}» №{i + 1}: заполни заголовок")
    c = lp["cta"]
    if not all(_str(c.get(k), n) for k, n in (("title", 120), ("sub", 300), ("btn", 40))):
        e.append("Лендинг, призыв: слишком длинный текст")
    return e


E = html.escape


def _src(u: str, sizes: str) -> str:
    """src/srcset: телефону — уменьшенная копия (картинки из админки ?w=, двери — /img/*-480.webp)."""
    if u.startswith("/nunu/admin/up/") and not u.endswith(".gif"):
        return f'src="{E(u)}?w=480" srcset="{E(u)}?w=480 480w, {E(u)}?w=960 960w" sizes="{sizes}"'
    m = re.fullmatch(r"/img/(dver-[a-z]+)\.webp", u)
    if m:
        return f'src="/img/{m[1]}-480.webp" srcset="/img/{m[1]}-480.webp 480w, {E(u)} 840w" sizes="{sizes}"'
    return f'src="{E(u)}"'


def _p(s: str) -> str:
    return "<br>".join(E(x) for x in s.split("\n"))


LEAF = '<svg viewBox="0 0 40 40" width="40" height="40" aria-hidden="true"><path d="M20 34V18" stroke="#1D7A5C" stroke-width="2.5" stroke-linecap="round"/><path d="M20 22c0-7 5-11 12-11 0 7-5 11-12 11zM20 26c0-5-4-8-10-8 0 5 4 8 10 8z" fill="#1D7A5C"/></svg>'

# ---------- двери = парящие острова, связанные мостами ----------
# Порядок пути: понимание строит мост, по мосту идут общие дела и обмен. Шаг подписан по адресу двери;
# чужие адреса из админки — без подписи. На ПК острова в ряд волной (% сцены 1200×640),
# на телефоне столбиком змейкой (остров + подпись в строку), высота — по тексту.
ISL_STEP = {"/ugadai": "Пойми", "/blizhe": "Стань ближе", "/sad": "Вырасти", "/obmen": "Поделись", "/nunu?startapp=plot": "Построй мечту", "/uchastok": "Построй мечту", "/poselenie": "Увидь будущее", "/mir": "Увидь будущее", "/svet": "Будь готов"}


def _bridges(pts, w, h, iw, rim, sag, cls):
    """Мосты-доски между соседними островами: верёвки, доски, тёплый свет и огонёк, бегущий по мосту."""
    out = []
    for i, ((x1, y1), (x2, y2)) in enumerate(zip(pts, pts[1:])):
        d = 1 if x2 > x1 else -1
        a = (x1 * w / 100 + d * iw * .4, y1 * h / 100 + rim)
        b = (x2 * w / 100 - d * iw * .4, y2 * h / 100 + rim)
        m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + sag)  # провисает между островами
        q, up = (f"M{a[0]:.0f} {a[1] + o:.0f}Q{m[0]:.0f} {m[1] + o:.0f} {b[0]:.0f} {b[1] + o:.0f}" for o in (0, -12))
        out.append(f'<path d="{q}" class="bg"/><path d="{q}" class="pl"/><path d="{up}" class="rp"/><path d="{q}" class="rp"/>'
                   f'<circle r="5" class="fly"><animateMotion dur="{5 + i}s" repeatCount="indefinite" path="{q}"/></circle>')
    return f'<svg class="arch-br {cls}" viewBox="0 0 {w} {h}" preserveAspectRatio="none" aria-hidden="true">{"".join(out)}</svg>'


ROCK = ('<svg class="isl-r" viewBox="0 0 200 110" aria-hidden="true"><defs><clipPath id="rkc">'
        '<path d="M6 8 C40 22 160 22 194 8 L182 30 L186 44 L162 56 L152 74 L128 82 L114 106 L102 90 L88 108 L76 82 L54 76 L42 58 L20 48 L22 32Z"/></clipPath>'
        '<linearGradient id="rkg" x1="0" y1="0" x2="0" y2="1"><stop offset=".45" stop-color="#2A1A10" stop-opacity="0"/><stop offset="1" stop-color="#2A1A10" stop-opacity=".4"/></linearGradient></defs>'
        '<g clip-path="url(#rkc)"><image href="/img/skala.webp" x="-4" y="-6" width="208" height="120" preserveAspectRatio="xMidYMid slice"/>'
        '<rect width="200" height="110" fill="url(#rkg)"/></g></svg>')


# телефон: мост между строками, от острова слева к острову справа (или наоборот), уходит за острова
TEL_BR = ('<svg class="isl-c" viewBox="0 0 400 90" preserveAspectRatio="none" aria-hidden="true">'
          + "".join(f'<path d="M108 {4 + o}C108 {60 + o} 292 {30 + o} 292 {86 + o}" class="{c}"/>' for o, c in ((0, "bg"), (0, "pl"), (-10, "rp"), (0, "rp")))
          + "</svg>")


ISL_N: dict = {}  # номер моста на главной по ключу странички /pro-…


def _islands(b: dict, play: str, eager: bool = False) -> str:
    from .pages import INTRO, INTRO_BY_URL  # страничка «что это и зачем» перед дверью
    items = [x for x in b["items"] if not x.get("off")]  # порядок, тексты и показ — из админки (Лендинг → Мосты)
    from .opros import uchastniki  # с 100 ответивших — «Уже ответили больше N человек», до того ничего
    items = [{**x, "d": f'{x["d"]} {uchastniki()}'.strip()} if x.get("u") == "/opros" else x for x in items]
    ISL_N.clear()  # скрытый в админке мост теряет номер
    ISL_N.update({INTRO_BY_URL[x["u"]]: i + 1 for i, x in enumerate(items) if x.get("u") in INTRO_BY_URL})  # «Мост N» на /pro-…
    n, isl = len(items), []
    lazy = "" if eager else ' loading="lazy"'  # первый экран грузим сразу — его ждёт заставка
    w = min(19, 90 / n)  # ширина острова на ПК, % сцены
    pc = [(100 * (i + .5) / n, 9 if i % 2 == 0 else 22) for i in range(n)]
    for i, x in enumerate(items):
        px, py = pc[i]
        u, k = x.get("u") or play, INTRO_BY_URL.get(x.get("u", ""))
        src = x.get("img") or (INTRO[k]["img"] if k else "")  # без картинки в админке — картинка моста из кода
        img = f'<img class="isl-p" {_src(src, "(max-width:1000px) 44vw, 240px")} alt=""{lazy} width="840" height="560">' if src else '<span class="isl-p"></span>'
        if i:
            isl.append(TEL_BR.replace('class="isl-c"', 'class="isl-c m"') if i % 2 == 0 else TEL_BR)
        go = f'href="/pro-{k}" data-intro="{k}" data-go="{INTRO[k].get("to", INTRO[k]["u"])}"' if k else f'href="{E(u)}"'
        isl.append(f'<a class="isl rv{" r" if i % 2 else ""}" {go} style="--x:{px};--y:{py};--d:-{i * 1.7:.1f}s">'
                   f'<span class="isl-f">{img}{ROCK}</span><span class="isl-t"><b>{E(x["t"])}</b><span>{_p(x["d"])}</span></span></a>')
    return (f'<div class="arch" style="--w:{w:.1f}"><div class="arch-sky"></div>'
            + _bridges(pc, 1200, 640, w * 12, w * 7.9, 22, "pc")
            + "".join(isl) + "</div>" + SKIP_JS)


# дверь с галочкой «Сразу открывать» — остров ведёт прямо в неё (на /en/, /uk/ — в переведённую); 18.12: и в браузере тоже в дверь,
# не на t.me — у гостя без Telegram не было пути назад
SKIP_JS = """<script>(function(){var l=(location.pathname.match(/^\\/(en|uk)\\//)||[])[1];document.querySelectorAll("a[data-intro]").forEach(function(a){
try{if(localStorage.getItem("jd-intro-"+a.dataset.intro)!=="1")return}catch(e){return}var g=a.dataset.go;a.href=l&&/^\\/[a-z-]+$/.test(g)?"/"+l+g:g})})()</script>"""


# заставка первого экрана: острова по очереди всплывают и соединяются мостами, пока грузятся картинки;
# первый экран показывается целиком, когда загружено всё (или через 4 с — медленная сеть не держит сайт)
LOADER = ('<div class="ih-ld" aria-hidden="true"><svg viewBox="0 0 240 90" width="240" height="90">'
          + "".join(f'<path d="M{a} {y1 + 2}Q{(a + b) / 2:.0f} {max(y1, y2) + 16} {b} {y2 + 2}" pathLength="1" class="ld-b" style="animation-delay:{d}s"/>'
                    for a, y1, b, y2, d in ((60, 50, 98, 38, .45), (142, 38, 180, 50, .8)))
          + "".join(f'<g transform="translate({x} {y})"><g class="ld-i" style="animation-delay:{d}s">'
                    '<path d="M-26 0Q0 6 26 0L15 12L5 28L-4 16L-17 10Z" fill="#A0703F"/><ellipse rx="27" ry="6" fill="#6FAE62"/>'
                    '<path d="M0 0V-13" stroke="#6B4A2E" stroke-width="2.4"/><circle cy="-18" r="8" fill="#1F7A5C"/></g></g>'
                    for x, y, d in ((36, 48, 0), (120, 36, .2), (204, 48, .4)))
          + '</svg></div>')
LOADER_JS = """<script>(function(){var h=document.querySelector(".hero.ih.ld");if(!h)return;var ps=["/img/skala.webp","/img/oblaka.webp"].map(function(u){
return new Promise(function(r){var i=new Image();i.onload=i.onerror=r;i.src=u})});[].forEach.call(h.querySelectorAll("img"),function(i){
if(!i.complete)ps.push(new Promise(function(r){i.addEventListener("load",r);i.addEventListener("error",r)}))});
function go(){h.classList.remove("ld")}Promise.all(ps).then(go);setTimeout(go,4000)})()</script>"""

HERO_IMG = "/img/glavnaya.webp"  # сад на парящем острове (картинка пользователя); своя из админки — поверх

PHONE = """<div class="phone" aria-hidden="true"><div class="scr"><div class="ph-top"><b>JoyDAO</b><span>4 / 10</span></div>
<div class="ph-bar"><i style="width:40%"></i></div><div class="ph-c">Друзья</div>
<div class="ph-q">Ночь, костёр в горах, гитара по кругу. Доходит до тебя: «Давай, твоя очередь!»</div>
<div class="ph-o">Спою, как умею</div><div class="ph-o on">Передам гитару дальше</div><div class="ph-o">Попрошу научить аккорд</div>
<div class="ph-b">Дальше</div></div></div>"""

CSS = """*{box-sizing:border-box}html{scroll-behavior:smooth}
:root{--bg:#FBF3E6;--card:#FFFAF1;--ink:#2B231B;--muted:#6B5F51;--line:#EEDDC2;--acc:#1F7A5C;--acc-h:#18634B;--acc-fg:#fff;--acc-soft:#E6F2EA;--amber:#E8A33D;--amber-ink:#94560F;--amber-soft:#FCEBD0}
body{margin:0;font:17px/1.6 "Golos Text",system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:var(--ink);background:var(--bg);-webkit-font-smoothing:antialiased}
a{color:inherit}.w{margin:0 auto;padding:0 clamp(24px,4vw,64px)}
h1,h2{font-family:Unbounded,"Golos Text",system-ui,sans-serif;font-weight:500}
.btn{display:inline-flex;align-items:center;gap:8px;background:var(--acc);color:var(--acc-fg);text-decoration:none;font-weight:600;font-size:16px;padding:14px 22px;border-radius:12px;transition:transform .15s,background .15s}
.btn:hover{background:var(--acc-h);transform:translateY(-1px)}.btn.sm{font-size:14px;padding:9px 16px;border-radius:10px}.btn.g{background:transparent;color:var(--ink);box-shadow:inset 0 0 0 1px var(--line)}.btn.g:hover{background:var(--card)}
.hero{padding:84px 0 96px}.hero .w{display:grid;grid-template-columns:1.15fr .85fr;gap:56px;align-items:center}
.kick{display:inline-block;font-size:13px;font-weight:600;color:var(--acc);background:var(--acc-soft);border-radius:99px;padding:5px 12px;margin-bottom:22px}
h1{font-size:clamp(36px,5.4vw,60px);line-height:1.08;letter-spacing:-.02em;margin:0}
.lead{font-size:19px;color:var(--muted);max-width:540px;margin:24px 0 34px}.acts{display:flex;gap:12px;flex-wrap:wrap}#start .acts{margin-top:32px}
.hero img{width:100%;height:auto;border-radius:22px;display:block}
.phone{width:290px;margin:0 auto;border:10px solid var(--ink);border-radius:44px;background:var(--bg);padding:22px 16px 26px}
.scr{display:flex;flex-direction:column;gap:10px}.ph-top{display:flex;justify-content:space-between;font-size:14px}.ph-top span{color:var(--muted)}
.ph-bar{height:5px;background:var(--line);border-radius:3px}.ph-bar i{display:block;height:100%;background:var(--acc);border-radius:3px}
.ph-c{font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);margin-top:6px}.ph-q{font-weight:600;font-size:16px;line-height:1.35}
.ph-o{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:11px 12px;font-size:14px}.ph-o.on{border-color:var(--acc);background:var(--acc-soft);color:var(--acc);font-weight:600}
.ph-b{margin-top:6px;background:var(--acc);color:var(--acc-fg);text-align:center;border-radius:12px;padding:11px;font-size:14px;font-weight:600}
section{padding:96px 0}.alt{background:var(--card);border-top:1px solid var(--line);border-bottom:1px solid var(--line)}
h2{font-size:clamp(28px,3.4vw,40px);letter-spacing:-.015em;line-height:1.15;margin:0 0 48px}
.steps{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:36px}.steps .n{font-size:15px;font-weight:700;color:var(--acc);margin-bottom:14px}
.steps h3,.cards h3{font-size:20px;font-weight:600;margin:0 0 8px}.steps p,.cards p{margin:0;color:var(--muted)}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:16px}.card{background:var(--card);border-radius:16px;padding:24px;border:1px solid var(--line)}.alt .card{background:var(--bg)}
.card .more{display:inline-block;margin-top:14px;color:var(--acc);font-weight:600;text-decoration:none}.card .more:after{content:" →"}.card img{width:100%;aspect-ratio:16/10;object-fit:cover;border-radius:12px;margin-bottom:18px;display:block}
.cta{text-align:center}.cta h2{margin-bottom:14px}.cta p{color:var(--muted);margin:0 0 30px;font-size:19px}
#doors .lead{margin:-28px 0 36px;max-width:640px}.doors{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:20px}
.door{display:block;background:var(--card);border:1px solid var(--line);border-radius:18px;overflow:hidden;text-decoration:none;color:inherit;transition:transform .15s,box-shadow .15s}
.door:hover{transform:translateY(-2px);box-shadow:0 8px 24px rgba(40,30,10,.08)}.door img{width:100%;height:auto;aspect-ratio:3/2;object-fit:cover;display:block}
.door h3{margin:18px 22px 6px;font-size:21px}.door h3:after{content:" →";color:var(--acc)}.door p{margin:0 22px 22px;color:var(--muted)}
.faq{max-width:760px}details{border-bottom:1px solid var(--line);padding:20px 0}summary{cursor:pointer;font-weight:600;font-size:19px;list-style:none;display:flex;justify-content:space-between;gap:16px}
summary::-webkit-details-marker{display:none}summary:after{content:"+";font-weight:400;color:var(--muted);font-size:24px;line-height:1}details[open] summary:after{content:"–"}details p{color:var(--muted);margin:12px 0 0}
.author{display:grid;grid-template-columns:96px 1fr;gap:36px;max-width:860px}.author .ava{width:96px;height:96px;border-radius:50%;object-fit:cover;background:var(--acc-soft);display:flex;align-items:center;justify-content:center}
.author h2{margin-bottom:24px}.author p{font-size:20px;line-height:1.65;margin:0 0 18px;color:var(--ink)}.author .sign{font-size:16px;color:var(--muted);margin-top:26px}
.sci{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:40px;border-top:1px solid var(--line);padding-top:36px}.sci h3{font-size:19px;font-weight:600;margin:0 0 8px}.sci p{margin:0;color:var(--muted)}
@media(max-width:860px){.author{grid-template-columns:1fr;gap:20px}.author p{font-size:18px}}
footer{border-top:1px solid var(--line);padding:36px 0;font-size:15px;color:var(--muted)}footer .w{display:flex;gap:24px;flex-wrap:wrap;align-items:center}footer a{text-decoration:none}footer a:hover{color:var(--ink)}footer .sp{margin-left:auto}
.js .rv{opacity:0;transform:translateY(18px);transition:opacity .7s,transform .7s}.js .rv.in{opacity:1;transform:none}
@media(max-width:760px){.acts{flex-direction:column;align-items:stretch}.acts .btn{justify-content:center}}
:focus-visible{outline:3px solid #17120E;outline-offset:2px}.cta :focus-visible,.fin :focus-visible,.joy :focus-visible{outline-color:#FBF3E6}
@media(prefers-reduced-motion:reduce){.js .rv{opacity:1;transform:none;transition:none}html{scroll-behavior:auto}}
@media(max-width:860px){.hero{padding:48px 0 64px}.hero .w{grid-template-columns:1fr;gap:48px}section{padding:72px 0}h2{margin-bottom:32px}.lead{font-size:18px}}
body{background:radial-gradient(1100px 620px at 88% -8%,#FBDDB0 0,rgba(251,221,176,0) 62%),radial-gradient(900px 500px at -10% 30%,#F6E7CF 0,rgba(246,231,207,0) 60%),var(--bg) no-repeat}
.kick{color:var(--amber-ink);background:var(--amber-soft)}.steps .n{color:var(--amber-ink)}
.hero img{box-shadow:0 30px 70px -28px rgba(150,85,15,.55),0 0 0 6px rgba(255,250,241,.7)}
.btn{box-shadow:0 10px 24px -12px rgba(31,122,92,.7)}.btn.g{background:rgba(255,250,241,.75);box-shadow:inset 0 0 0 1px var(--line)}
.alt{background:linear-gradient(180deg,#FFF7EA,#FAEBD3);border-color:#F0DCBC}
.door,.card{box-shadow:0 14px 34px -22px rgba(120,70,10,.45)}.door{border-color:#F0DFC4}
.js .door.rv.in:hover,.door:hover{transform:translateY(-3px);box-shadow:0 22px 44px -18px rgba(232,163,61,.6)}.door h3:after{color:var(--amber)}
summary:after{color:var(--amber)}
.cta{background:linear-gradient(rgba(43,30,18,.55),rgba(43,30,18,.7)),url(/img/glavnaya.webp) center 40%/cover;color:#FFF7EA}@media(max-width:760px){.cta{background-image:linear-gradient(rgba(43,30,18,.55),rgba(43,30,18,.7)),url(/img/glavnaya-720.webp)}}.cta p{color:rgba(255,247,234,.88)}.cta .btn{background:var(--amber);color:#2B1A08}.cta .btn:hover{background:#F0B455}
footer{background:var(--card)}
.arch{position:relative;max-width:1240px;margin:8px auto 0;aspect-ratio:1200/640}
.arch-sky{position:absolute;inset:0;border-radius:32px;overflow:hidden;box-shadow:0 30px 70px -40px rgba(150,85,15,.55);
background:radial-gradient(40% 34% at 50% 34%,#FFF6DD 0,rgba(255,246,221,0) 70%),linear-gradient(180deg,#F2BE86 0,#F7D7AC 34%,#FBE9CF 64%,#FDF3E3 100%)}
.arch-sky:after{content:"";position:absolute;left:0;right:0;bottom:0;height:62%;background:url(/img/oblaka.webp) center bottom/cover;
-webkit-mask:linear-gradient(transparent,#000 45%);mask:linear-gradient(transparent,#000 45%);opacity:.95}
.arch-br{position:absolute;inset:0;width:100%;height:100%;pointer-events:none;overflow:visible}.isl-c{display:none}
.isl-c .bg,.arch-br .bg{fill:none;stroke:#FFD08A;stroke-width:26;opacity:.55;filter:blur(7px)}
.isl-c .pl,.arch-br .pl{fill:none;stroke:#D29550;stroke-width:11;stroke-dasharray:5 2.5}.isl-c .rp,.arch-br .rp{fill:none;stroke:#7A4E2A;stroke-width:1.6}
.arch-br .fly{fill:#FFF1C4;filter:drop-shadow(0 0 6px #FFC860)}
.isl{position:absolute;left:calc((var(--x) - var(--w)/2)*1%);top:calc(var(--y)*1%);width:calc(var(--w)*1%);text-decoration:none;color:inherit;display:block;z-index:1}
.isl-f{display:block;position:relative;animation:bob 7s ease-in-out infinite var(--d);transition:transform .35s}
.isl-p{display:block;position:relative;z-index:1;width:100%;height:auto;aspect-ratio:1/.8;object-fit:cover;-webkit-mask:radial-gradient(50% 50% at 50% 50%,#000 70%,transparent 100%);mask:radial-gradient(50% 50% at 50% 50%,#000 70%,transparent 100%)}
.isl-r{display:block;width:96%;margin:-20% 2% 0;position:relative;filter:drop-shadow(0 16px 14px rgba(90,50,10,.28))}
.isl-t{display:block;margin:6px -6% 0;text-align:center;background:rgba(255,250,241,.84);-webkit-backdrop-filter:blur(6px);backdrop-filter:blur(6px);border-radius:16px;padding:12px 14px;box-shadow:0 12px 30px -18px rgba(120,70,10,.5)}
.isl-t b{display:block;font:500 clamp(12px,.95vw,18px)/1.25 Unbounded,"Golos Text",sans-serif;margin:3px 0 4px}.isl-t b:after{content:" →";color:var(--amber)}
.isl-t>span{display:block;font-size:14px;line-height:1.45;color:var(--muted)}
.isl:hover .isl-f,.isl:focus-visible .isl-f{transform:translateY(-10px) scale(1.03)}.isl:hover .isl-p{filter:brightness(1.06) saturate(1.08)}
@keyframes bob{50%{translate:0 -7px}}
.hero.ih{position:relative;overflow:hidden;padding:56px 0 24px;background:radial-gradient(40% 30% at 50% 42%,#FFF6DD 0,rgba(255,246,221,0) 70%),linear-gradient(180deg,#F2BE86 0,#F7D7AC 30%,#FBE9CF 62%,#FBF3E6 100%)}
.hero.ih:after{content:"";position:absolute;left:0;right:0;bottom:0;height:42%;background:url(/img/oblaka.webp) center bottom/cover;-webkit-mask:linear-gradient(transparent,#000 40%,#000 80%,transparent);mask:linear-gradient(transparent,#000 40%,#000 80%,transparent);opacity:.9}
.hero.ih .w{display:block;position:relative;z-index:1}.ih-t{text-align:center}.ih h1{font-size:clamp(32px,4.6vw,56px)}.ih .lead{margin:18px auto 26px;max-width:640px}.ih .acts{justify-content:center}.ih h1+.acts{margin-top:28px}
.js .ih .w,.js .hero.ih:after{transition:opacity .7s}.js .ih.ld .w,.js .hero.ih.ld:after{opacity:0}
.ih-ld{display:none;position:absolute;left:0;right:0;top:0;height:min(100%,calc(100vh - 90px));align-items:center;justify-content:center;z-index:2;pointer-events:none}.js .ih.ld .ih-ld{display:flex}
.ih-ld svg{max-width:70vw;height:auto;overflow:visible}.ld-i{opacity:0;transform-box:fill-box;transform-origin:50% 100%;animation:ldI 3s ease-out infinite}
.ld-b{fill:none;stroke:#D29550;stroke-width:5;stroke-linecap:round;stroke-dasharray:1;stroke-dashoffset:1;animation:ldB 3s ease-in-out infinite}
@keyframes ldI{0%{opacity:0;transform:translateY(10px) scale(.7)}15%,82%{opacity:1;transform:none}100%{opacity:0;transform:none}}
@keyframes ldB{0%,8%{stroke-dashoffset:1;opacity:1}35%,82%{stroke-dashoffset:0;opacity:1}100%{stroke-dashoffset:0;opacity:0}}
.ih .arch{margin-top:12px}.ih .arch-sky{display:none}#doors{scroll-margin-top:70px}
@media(prefers-reduced-motion:reduce){.ld-i,.ld-b{animation:none;opacity:1;stroke-dashoffset:0}.isl-f{animation:none}.arch-br .fly{display:none}}
@media(max-width:1000px){.hero.ih{padding:36px 0 8px}.arch{aspect-ratio:auto;display:flex;flex-direction:column;max-width:580px;margin:0 auto;padding:8px 0 28px}
.arch-sky{border-radius:24px}.arch-br.pc{display:none}
.isl{position:relative;left:auto;top:auto;width:auto;display:flex;align-items:center;gap:6px}.isl.r{flex-direction:row-reverse}
.isl-f{width:44%;flex:none}.isl-t{flex:1;min-width:0;margin:0;padding:10px;text-align:left}
.isl-t b{font-size:clamp(11px,3.3vw,15px)}.isl-t>span{font-size:13px}
.isl-c{display:block;width:100%;height:84px;margin:-50px 0 -34px;position:relative;z-index:0}.isl-c.m{transform:scaleX(-1)}}"""


ICON = '<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Golos+Text:wght@400;500;600;700&family=Unbounded:wght@500&display=swap" media="print" onload="this.media=\'all\'"><link rel="icon" href="/favicon.ico" sizes="48x48"><link rel="icon" type="image/svg+xml" href="/favicon.svg">'  # постоянный адрес — иначе Google не покажет значок в выдаче


# 23.12 страницы, на которые с главной больше ничего не ведёт; третье поле — статья только на русском
FOOT = (("/svet", "Графики света", 0), ("/kak-sprosit", "Как спросить", 0), ("/pro-mir", "Мир JoyDAO", 0), ("/voprosy-dlya-pary", "100 вопросов для пары", 1), ("/bank-vremeni", "Банк времени", 1), ("/kak-sozdat-soobshchestvo", "Как создать сообщество", 1), ("/kak-naiti-ekoposelenie", "Как найти экопоселение", 1), ("/kak-naiti-druzei", "Как найти друзей", 1), ("/komu-mozhno-doveryat", "Кому можно доверять", 1))
OLD_SEO = {"JoyDAO — игры для друзей и пар, сад намерений и обмен без денег", "JoyDAO — сообщество обмена без денег и игры для друзей"}


def seo_head(lp: dict, path: str = "/") -> str:
    """Заголовок и всё для поиска и превью ссылок — общее у моря на главной (app/more.py) и прежней главной."""
    lp = norm(lp)
    L, off, seo = lp["links"], set(lp.get("off") or []), lp["seo"]
    if seo.get("title") in OLD_SEO:  # ponytail: старый заголовок из админки → новый под поиск, без ручной правки; своё из админки — как есть
        seo = {**seo, **default()["seo"]}
    title, desc, img = "О JoyDAO: зачем мы строим мосты доверия" if path != "/" else seo["title"] or lp["brand"], seo["desc"], absu(seo.get("img") or "/img/og-joydao2.jpg")
    # ponytail: имя сайта для поиска — всегда «JoyDAO» (бренд, не текст админки: поле «Название в шапке» там было «сообщество»)
    ld = [{"@context": "https://schema.org", "@type": "WebSite", "name": "JoyDAO", "alternateName": "joydao.org", "url": SITE + "/", "inLanguage": "ru"},
          {"@context": "https://schema.org", "@type": "Organization", "name": "JoyDAO", "slogan": "Мосты доверия", "description": desc,
           "url": SITE + "/", "logo": SITE + "/img/joydao-logo-512.png",
           "sameAs": [L[k] for k in ("channel", "chat") if L.get(k)] + ["https://t.me/" + config.BOT_USERNAME, "https://github.com/Altzet/joydao"]}]
    if "faq" not in off and lp["faq"].get("items"):
        ld.append({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": x["q"], "acceptedAnswer": {"@type": "Answer", "text": x["a"]}} for x in lp["faq"]["items"]]})
    head = (f'<title>{E(title)}</title><meta name="description" content="{E(desc)}">'
            f'<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc)}">'
            f'<link rel="canonical" href="{SITE}{path}"><meta property="og:url" content="{SITE}{path}"><meta property="og:type" content="website"><meta property="og:site_name" content="JoyDAO">'
            f'<meta property="og:locale" content="ru_RU"><meta name="twitter:card" content="{"summary_large_image" if img else "summary"}">'
            + (f'<meta property="og:image" content="{E(img)}">' if img else "")
            + (f'<meta name="google-site-verification" content="{E(seo["gsc"])}">' if seo.get("gsc") else "")
            + '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False).replace("</", "<\\/") + "</script>")
    return head


def render(lp: dict, path: str = "/") -> str:
    lp = norm(lp)
    L, off = lp["links"], set(lp.get("off") or [])
    # игра теперь и на сайте (вход через Telegram): ссылка на игру в Telegram ведёт на /nunu, своя ссылка из админки — как есть
    play = "/nunu?to=map" if L["play"].startswith(f"https://t.me/{config.BOT_USERNAME}/") else E(L["play"])
    parts = []
    for k in lp["order"]:
        if k in off:
            continue
        b = lp[k]
        if k == "hero" and "doors" not in off and lp["doors"].get("items"):
            # первый экран = слоган + острова-двери с мостами; блок «Двери» уже здесь
            kick = '<span class="kick">%s</span>' % E(b["kicker"]) if b.get("kicker") else ""
            lead = '<p class="lead">%s</p>' % _p(b["sub"]) if (b.get("sub") or "").strip() else ""  # пустое поле в админке — без абзаца
            two = '<a class="btn g" href="#how">%s</a>' % E(b["cta2"]) if b.get("cta2") and "how" not in off else ""
            parts.append(f'<section class="hero ih ld">{LOADER}<div class="w"><div class="rv ih-t">{kick}<h1>{_p(b["title"])}</h1>'
                         f'{lead}<div class="acts"><a class="btn" href="#doors">{E(b["cta"])} →</a>{two}</div></div>'
                         f'<div id="doors">{_islands(lp["doors"], play, True)}</div></div></section>{LOADER_JS}')
        elif k == "doors" and "hero" not in off:
            continue  # острова уже на первом экране
        elif k == "hero":
            pic = '<img src="%s" alt="" width="1100" height="825" fetchpriority="high">' % E(b.get("img") or HERO_IMG)  # картинка-настроение, смысл — в заголовке
            kick = '<span class="kick">%s</span>' % E(b["kicker"]) if b.get("kicker") else ""
            lead = '<p class="lead">%s</p>' % _p(b["sub"]) if (b.get("sub") or "").strip() else ""  # пустое поле в админке — без абзаца
            two = '<a class="btn g" href="#how">%s</a>' % E(b["cta2"]) if b.get("cta2") and "how" not in off else ""
            parts.append(f'<section class="hero"><div class="w"><div class="rv">{kick}<h1>{_p(b["title"])}</h1>'
                         f'{lead}<div class="acts"><a class="btn" href="{"#doors" if "doors" not in off and lp["doors"].get("items") else play}">{E(b["cta"])} →</a>'
                         f'{two}</div></div><div class="rv">{pic}</div></div></section>')
        elif k == "doors" and b["items"]:
            sub = '<p class="lead rv">%s</p>' % _p(b["sub"]) if b.get("sub") else ""
            parts.append(f'<section id="doors"><div class="w"><h2 class="rv">{E(b["title"])}</h2>{sub}{_islands(b, play)}</div></section>')
        elif k == "how" and b["items"]:
            parts.append(f'<section id="how"><div class="w"><h2 class="rv">{E(b["title"])}</h2><div class="steps">'
                         + "".join(f'<div class="rv"><div class="n">0{i + 1}</div><h3>{E(x["t"])}</h3><p>{_p(x["d"])}</p></div>'
                                   for i, x in enumerate(b["items"])) + "</div></div></section>")
        elif k == "start" and b["items"]:  # ponytail: тот же вид, что «Ценности» (.steps), плюс кнопка к мостам
            go = '<div class="acts rv"><a class="btn" href="#doors">Выбрать мост →</a></div>' if "doors" not in off and lp["doors"].get("items") else ""
            parts.append(f'<section id="start" class="alt"><div class="w"><h2 class="rv">{E(b["title"])}</h2><div class="steps">'
                         + "".join(f'<div class="rv"><div class="n">{i + 1}</div><h3>{E(x["t"])}</h3><p>{_p(x["d"])}</p></div>'
                                   for i, x in enumerate(b["items"])) + f"</div>{go}</div></section>")
        elif k == "features" and b["items"]:
            parts.append(f'<section id="features" class="alt"><div class="w"><h2 class="rv">{E(b["title"])}</h2><div class="cards">'
                         + "".join('<div class="card rv">%s<h3>%s</h3><p>%s</p>%s</div>' % (
                             '<img %s alt="%s" loading="lazy">' % (_src(x["img"], "(max-width:860px) 92vw, 400px"), E(x["t"])) if x.get("img") else "", E(x["t"]), _p(x["d"]),
                             '<a class="more" href="%s">Открыть</a>' % E(x["u"]) if x.get("u") else "")
                                   for x in b["items"]) + "</div></div></section>")
        elif k == "author" and b.get("text", "").strip():
            ph = '<img class="ava" src="%s" alt="Автор JoyDAO" loading="lazy" width="96" height="96">' % (E(b["img"]) + ("?w=240" if b["img"].startswith("/nunu/admin/up/") else "")) if b.get("img") else '<div class="ava">%s</div>' % LEAF
            parts.append(f'<section id="author"><div class="w author rv">{ph}<div><h2>{E(b["title"])}</h2>'
                         + "".join(f"<p>{E(x)}</p>" for x in b["text"].split("\n") if x.strip())
                         + (f'<p class="sign">{E(b["sign"])}</p>' if b.get("sign") else "")
                         + '<p class="sign"><a href="/ot-avtora">Письмо автора целиком</a> →</p></div></div></section>')
        elif k == "science" and b["items"]:
            parts.append(f'<section id="science"><div class="w"><h2 class="rv">{E(b["title"])}</h2><div class="sci">'
                         + "".join(f'<div class="rv"><h3>{E(x["t"])}</h3><p>{_p(x["d"])}</p></div>' for x in b["items"])
                         + "</div></div></section>")
        elif k == "cta":
            sub = "<p>%s</p>" % _p(b["sub"]) if b.get("sub") else ""
            parts.append(f'<section class="cta"><div class="w rv"><h2>{_p(b["title"])}</h2>{sub}'
                         + (f'<a class="btn" href="https://t.me/{config.BOT_USERNAME}/{config.NUNU_APP}?startapp=d-map-site" data-web="{play}">{E(b["btn"] or "На карту")} →</a>' if play.startswith("/") else  # 23.12: с сайта — в Telegram
                            f'<a class="btn" href="{play}">{E(b["btn"] or "На карту")} →</a>') + '</div></section>')
        elif k == "faq" and b["items"]:
            parts.append(f'<section id="faq" class="alt"><div class="w faq"><h2 class="rv">{E(b["title"])}</h2>'
                         + "".join(f'<details class="rv"><summary>{E(x["q"])}</summary><p>{_p(x["a"])}</p></details>' for x in b["items"])
                         + "</div></section>")
    foot = "".join(f'<a href="{E(L[k])}">{t}</a>' for k, t in (("channel", "Канал"), ("chat", "Чат")) if L.get(k)) + \
        ''.join(f'<a href="{E(u)}">{E(t)}</a>' for u, t in menu() if u != "/") + \
        "".join(f'<a {"data-ru " if ru else ""}href="{u}">{t}</a>' for u, t, ru in FOOT if u not in {m[0] for m in menu()})
    head = seo_head(lp, path)
    return f"""<!doctype html><html lang="ru"><head><meta charset="utf-8">{I18N}<meta name="viewport" content="width=device-width,initial-scale=1">
{head}
<meta name="theme-color" content="#FBF7EE">{ICON}<script>document.documentElement.className="js"</script><style>{CSS}{HEADER_CSS}</style></head><body>
{header("/")}
<main>{"".join(parts)}</main>
<style>html:not([lang=ru]) [data-ru]{{display:none}}</style><footer><div class="w"><span>{E(lp["footer"])}</span>{foot}<a class="sp" href="{play}">На карту →</a></div></footer>
<script>(()=>{{const o=new IntersectionObserver(es=>es.forEach(e=>{{if(e.isIntersecting){{e.target.classList.add("in");o.unobserve(e.target)}}}}),{{rootMargin:"0px 0px -8% 0px"}});
document.querySelectorAll(".rv").forEach(e=>o.observe(e))}})()</script>{tg_js()}</body></html>"""
