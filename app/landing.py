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
# кнопка становится «← К мостам», ссылки t.me открывает Telegram, чужие сайты — браузер.
# Языки: русский — исходный; украинский и английский переводит static/i18n.js прямо в браузере.
I18N = '<script src="/i18n.js"></script>'
LANGS = '<span class="langs" translate="no">' + " · ".join(
    f'<a href="?lang={l}" data-lang="{l}">{l.upper()}</a>' for l in ("ru", "uk", "en")) + "</span>"
MENU = (("/", "Главная"), ("/obmen", "Обмен"), ("/uchastok", "Участок"), ("/esli-to", "Х → У"), ("/manifest", "Манифест"), ("/ot-avtora", "От автора"))
HEADER_CSS = """.site{position:sticky;top:0;z-index:9;background:var(--card,#FFFDF8);border-bottom:1px solid var(--line,#E8DEC8);font-family:inherit}
.site .sw{margin:0 auto;padding:10px clamp(16px,3vw,48px);display:flex;align-items:center;flex-wrap:wrap;gap:6px 16px}
.site .logo{display:flex;align-items:center;gap:8px;text-decoration:none;color:var(--ink,#1F2A24);font:500 16px Unbounded,"Golos Text",sans-serif;white-space:nowrap}.site .logo span{color:var(--acc,#1D7A5C)}
header.site nav{display:flex;gap:2px;margin-left:auto;overflow-x:auto;scrollbar-width:none}
.site nav a{padding:8px 11px;border-radius:10px;text-decoration:none;color:var(--muted,#5E655C);font-size:15px;white-space:nowrap}
.site nav a:hover{color:var(--ink,#1F2A24)}.site nav a[aria-current=page]{color:var(--acc,#1D7A5C);background:var(--acc-soft,#E3F1EA);font-weight:600}
.site .play{display:inline-flex;align-items:center;min-height:40px;padding:0 16px;border-radius:12px;background:var(--acc,#1D7A5C);color:var(--acc-fg,#fff);
text-decoration:none;font-weight:600;font-size:15px;white-space:nowrap}
.site .langs{font-size:13px;color:var(--muted,#5E655C);white-space:nowrap}.site .langs a{color:inherit;text-decoration:none;padding:4px 2px}
.site .langs a:hover,.site .langs a[aria-current]{color:var(--ink,#1F2A24)}.site .langs a[aria-current]{font-weight:600}
@media(max-width:860px){header.site nav{order:3;width:calc(100% + 16px);margin:0 -8px;flex-wrap:wrap;overflow:visible}.site nav a{padding:6px 9px;font-size:14px}.site .play{margin-left:auto}}"""
LOGO = ('<svg width="30" height="30" viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="8" fill="#86C3D4"/>'
        '<ellipse cx="12" cy="20" rx="8" ry="4" fill="#F3E8CF"/><ellipse cx="12" cy="18.5" rx="6" ry="2.8" fill="#A9D872"/>'
        '<path d="M12 18v-5M12 14c-2 0-3-1-3-2.5 2 0 3 1 3 2.5zM12 14c2 0 3-1 3-2.5-2 0-3 1-3 2.5z" stroke="#2E7D5B" stroke-width="1.2" fill="none"/>'
        '<path d="M18.5 18.5q3.5-2.5 6.5-1" stroke="#BA7517" stroke-width="1.6" fill="none"/><ellipse cx="26" cy="19.5" rx="3" ry="1.6" fill="#F3E8CF"/></svg>')
TG_JS = """<script>(function(){var d;try{d=JSON.parse(sessionStorage.getItem("__telegram__initParams")||"{}").tgWebAppData}catch(e){}
if(!d&&!/tgWebAppData/.test(location.hash))return;
document.querySelectorAll('a[href^="https://t.me/%(bot)s/"],a[href="/nunu"]').forEach(function(a){a.href="/nunu";if(a.classList.contains("play"))a.textContent="← К мостам"});
function go(){if(!window.Telegram)return;var W=Telegram.WebApp;W.ready();if(document.body.dataset.back!=="own")try{W.BackButton.show();W.BackButton.onClick(function(){history.length>1?history.back():location.href="/nunu"})}catch(e){}
document.addEventListener("click",function(e){var a=e.target.closest&&e.target.closest("a[href]");if(!a||a.origin===location.origin)return;e.preventDefault();
/^https:\/\/t\.me\//.test(a.href)?W.openTelegramLink(a.href):W.openLink(a.href)},true)}
if(window.Telegram&&Telegram.WebApp)go();else{var s=document.createElement("script");s.src="https://telegram.org/js/telegram-web-app.js";s.onload=go;document.head.appendChild(s)}})()</script>"""


def _brand(b: str) -> str:
    """«JoyDAO · X»: «· X» цветом действия, как в брендбуке."""
    a, sep, c = b.partition(" · ")
    return html.escape(a) + (f"<span> · {html.escape(c)}</span>" if sep else "")


def header(cur: str, brand: str = "JoyDAO") -> str:
    """Шапка с меню: одна на весь сайт, текущая страница отмечена."""
    nav = "".join(f'<a href="{u}"{" aria-current=page" if u == cur else ""}>{t}</a>' for u, t in MENU)
    return (f'<header class="site"><div class="sw"><a class="logo" href="/">{LOGO}{_brand(brand)}</a>'
            f'<nav aria-label="Разделы сайта">{nav}</nav>{LANGS}<a class="play" href="/nunu">Мосты</a></div></header>')


def tg_js() -> str:
    """В конец body любой страницы: поведение внутри Telegram."""
    return TG_JS % {"bot": config.BOT_USERNAME}


def absu(u: str) -> str:
    return SITE + u if u.startswith("/") else u


BLOCKS = {"hero": "Первый экран", "doors": "Двери", "how": "Ценности", "author": "От автора", "features": "Инструменты",
          "science": "Куда мы идём", "cta": "Призыв", "faq": "Вопросы"}


def default() -> dict:
    ch = config.CHANNEL_ID.lstrip("@") if config.CHANNEL_ID.startswith("@") else "joydao"
    return {
        "brand": "JoyDAO",
        "seo": {"title": "JoyDAO — сообщество, где ценность создают люди",
                "desc": "JoyDAO — сообщество людей, которые строят мосты доверия и делятся излишками без денег. Попробуй сразу: Угадай друга, Узнай ближе, Сад намерений, Обмен. Наша цель — экономика на ресурсах."},
        "links": {"play": f"https://t.me/{config.BOT_USERNAME}/{config.NUNU_APP}", "channel": f"https://t.me/{ch}",
                  "chat": config.COMMUNITY_CHAT_URL},
        "order": ["hero", "doors", "how", "features", "author", "science", "faq", "cta"],
        "off": [],
        "hero": {"kicker": "Сообщество JoyDAO", "title": "Ценность создают\nлюди",
                 "sub": "Мы меряем ценность доверием и настоящим делом. Строим мосты между людьми, делимся излишками без денег и вместе идём к экономике, где важны реальные ресурсы.",
                 "cta": "Присоединиться", "cta2": "Во что мы верим", "img": ""},
        "doors": {"title": "Попробуй сразу", "sub": "Открой дверь и начни сразу. Результат сохранишь потом, одним входом через Telegram.", "items": [
            {"t": "Угадай друга", "d": "Ответь на вопросы о себе и угадай ответы друзей. Игра для компании и группового чата.", "img": "/img/dver-drug.webp", "u": "/ugadai"},
            {"t": "Узнай ближе", "d": "Вопросы для двоих: о себе и о том, как ответит близкий человек. Сравните и поговорите.", "img": "/img/dver-para.webp", "u": "/blizhe"},
            {"t": "Сад намерений", "d": "Посади намерение на неделю и вырасти его делами, в своём темпе.", "img": "/img/dver-sad.webp", "u": "/sad"},
            {"t": "Обмен", "d": "Урожай, вещи и умения: отдай излишки и найди нужное у соседей и друзей.", "img": "/img/dver-obmen.webp", "u": "/obmen"}]},
        "how": {"title": "Во что мы верим", "items": [
            {"t": "Доверие впереди сделки", "d": "Сначала мост, потом обмен. Доверие растёт понемногу: из сдержанных слов и дел, сделанных вместе."},
            {"t": "Ценность создают дела", "d": "Время, руки, умения, урожай и излишки — вот настоящее богатство. Час жизни одного человека равен часу другого."},
            {"t": "Решения — на науке", "d": "Лучший ответ рождается из проверки: исследования, данные, опыт. Где опоры мало, честно говорим «гипотеза» и проверяем её."},
            {"t": "Каждый ценен", "d": "Мы видим в людях людей. У каждого есть что дать, и каждый здесь нужен."}]},
        "author": {"title": "От автора", "text": "Мне близка идея, что большие изменения начинаются с малого. Одного честного разговора. Одного выполненного обещания. Одного посаженного дерева. Одного поступка, который делает чей-то день лучше.\n\nJoyDAO — это эксперимент, который развивается вместе с людьми. Мне хочется, чтобы он стал местом, где виртуальное помогает настоящему. Где знакомство может перерасти в дружбу, намерение — в поступок, а маленькое действие — в большое изменение.",
                   "sign": "С теплом, автор JoyDAO", "img": ""},
        "features": {"title": "Наши инструменты", "items": [
            {"t": "Мосты", "d": "У каждого свой остров. Отвечайте на вопросы друг друга, делайте общие дела, и между островами растут мосты доверия, а в саду — ваши намерения.", "img": "", "u": "/nunu"},
            {"t": "Участок", "d": "Если твоя цель — свой дом и земля, нарисуй участок поверх снимка со спутника и пройдись по нему в 3D.", "img": "", "u": "/uchastok"},
            {"t": "Х → У", "d": "План «если — то»: заранее реши, что сделаешь, когда появится помеха. Так намерение доходит до дела.", "img": "", "u": "/esli-to"}]},
        "science": {"title": "Куда мы идём", "items": [
            {"t": "Сегодня", "d": "Делимся излишками своего участка и меняемся с друзьями по мостам доверия."},
            {"t": "Завтра", "d": "Общая база, к которой подключаются сообщества, готовые делиться излишками и своей продукцией."},
            {"t": "Цель — РОЭ", "d": "Ресурсо-ориентированная экономика: ценность меряют реальными ресурсами — что есть, сколько, где и кому нужно. Решения принимаем по данным и научному методу."}]},
        "cta": {"title": "Начни с одного моста", "sub": "Позови друга, положите первые доски и поделитесь тем, что есть в избытке. В Telegram или на сайте, без установки.", "btn": "Присоединиться"},
        "faq": {"title": "Вопросы", "items": [
            {"q": "Что такое JoyDAO?", "a": "Сообщество людей, которые решают вместе и держатся на истинных ценностях: доверии, честном труде и том, что выросло своими руками. ДАО — значит, правила открыты и общие для всех."},
            {"q": "Как устроен обмен без денег?", "a": "Делишься тем, что есть в избытке: дарю, меняю или часами. Сначала с друзьями по мостам, потом с их друзьями, потом со всеми. Ценность вещи определяют два человека, которые ею меняются."},
            {"q": "Как принимаются решения?", "a": "Научным подходом: исследования, данные, проверка. Каждую идею проверяем, гипотезу честно называем гипотезой. Обсуждаем в клубе @joydao_club."},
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
        e.append("Лендинг, «Двери»: текст до 300 знаков")
    for k, mx in (("doors", 6), ("how", 6), ("features", 8), ("science", 6), ("faq", 20)):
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


def _p(s: str) -> str:
    return "<br>".join(E(x) for x in s.split("\n"))


LEAF = '<svg viewBox="0 0 40 40" width="40" height="40" aria-hidden="true"><path d="M20 34V18" stroke="#1D7A5C" stroke-width="2.5" stroke-linecap="round"/><path d="M20 22c0-7 5-11 12-11 0 7-5 11-12 11zM20 26c0-5-4-8-10-8 0 5 4 8 10 8z" fill="#1D7A5C"/></svg>'

GROW = """<div class="grow" aria-hidden="true"><svg viewBox="0 0 360 380" width="100%">
<defs><filter id="hwc" x="-15%" y="-15%" width="130%" height="130%"><feTurbulence type="fractalNoise" baseFrequency=".04" numOctaves="3" seed="5"/><feDisplacementMap in="SourceGraphic" scale="7"/><feGaussianBlur stdDeviation=".6"/></filter>
<radialGradient id="hgl" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="#F6C86A" stop-opacity=".55"/><stop offset="1" stop-color="#F6C86A" stop-opacity="0"/></radialGradient>
<radialGradient id="hcr" cx=".38" cy=".3" r=".75"><stop offset="0" stop-color="#7CC28A"/><stop offset=".55" stop-color="#2E8F6E"/><stop offset="1" stop-color="#16614A"/></radialGradient></defs>
<circle cx="200" cy="120" r="130" fill="url(#hgl)"/>
<ellipse cx="180" cy="330" rx="150" ry="22" fill="#F3E8CF" filter="url(#hwc)"/>
<ellipse class="g0" cx="180" cy="322" rx="10" ry="6" fill="#8A5A2B"/>
<path class="g1" d="M180 322 C180 270 176 220 180 150" stroke="#5A3F28" stroke-width="7" fill="none" stroke-linecap="round"/>
<path class="g2" d="M180 250 C150 238 130 220 118 196" stroke="#5A3F28" stroke-width="4" fill="none" stroke-linecap="round"/>
<path class="g2" d="M179 210 C206 196 226 178 238 150" stroke="#5A3F28" stroke-width="4" fill="none" stroke-linecap="round"/>
<g class="g3"><g filter="url(#hwc)"><circle cx="180" cy="128" r="46" fill="url(#hcr)"/><circle cx="124" cy="182" r="31" fill="url(#hcr)"/><circle cx="238" cy="138" r="34" fill="url(#hcr)"/>
<circle cx="150" cy="110" r="28" fill="url(#hcr)"/><circle cx="212" cy="98" r="26" fill="url(#hcr)"/><circle cx="104" cy="168" r="18" fill="url(#hcr)"/><circle cx="262" cy="160" r="18" fill="url(#hcr)"/></g>
<g opacity=".55" filter="url(#hwc)"><circle cx="160" cy="100" r="14" fill="#B6E3A0"/><circle cx="214" cy="90" r="10" fill="#B6E3A0"/><circle cx="118" cy="172" r="9" fill="#B6E3A0"/><circle cx="230" cy="126" r="11" fill="#B6E3A0"/></g></g>
<g class="g4"><circle cx="160" cy="140" r="7" fill="#E0709A"/><circle cx="214" cy="128" r="7" fill="#F2B544"/><circle cx="128" cy="190" r="6" fill="#F2B544"/><circle cx="244" cy="148" r="6" fill="#E0709A"/><circle cx="190" cy="104" r="5" fill="#E0709A"/>
<circle cx="96" cy="120" r="2.2" fill="#F6D27A"/><circle cx="276" cy="110" r="2" fill="#F6D27A"/><circle cx="300" cy="190" r="1.8" fill="#F6D27A"/><circle cx="70" cy="210" r="2" fill="#F6D27A"/></g>
<g class="lbl" font-family="Golos Text,system-ui,sans-serif" font-size="13" fill="#5E655C">
<text class="l0" x="200" y="330">доверие</text><text class="l1" x="190" y="262">общее дело</text><text class="l2" x="80" y="232">обмен</text><text class="l3" x="262" y="96">урожай</text></g></svg></div>"""

PHONE = """<div class="phone" aria-hidden="true"><div class="scr"><div class="ph-top"><b>JoyDAO</b><span>4 / 10</span></div>
<div class="ph-bar"><i style="width:40%"></i></div><div class="ph-c">Друзья</div>
<div class="ph-q">Ночь, костёр в горах, гитара по кругу. Доходит до тебя: «Давай, твоя очередь!»</div>
<div class="ph-o">Спою, как умею</div><div class="ph-o on">Передам гитару дальше</div><div class="ph-o">Попрошу научить аккорд</div>
<div class="ph-b">Дальше</div></div></div>"""

CSS = """*{box-sizing:border-box}html{scroll-behavior:smooth}
:root{--bg:#FBF7EE;--card:#FFFDF8;--ink:#1F2A24;--muted:#5E655C;--line:#E8DEC8;--acc:#1D7A5C;--acc-h:#17654C;--acc-fg:#fff;--acc-soft:#E3F1EA}
body{margin:0;font:17px/1.6 "Golos Text",system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:var(--ink);background:var(--bg);-webkit-font-smoothing:antialiased}
a{color:inherit}.w{margin:0 auto;padding:0 clamp(24px,4vw,64px)}
h1,h2{font-family:Unbounded,"Golos Text",system-ui,sans-serif;font-weight:500}
.btn{display:inline-flex;align-items:center;gap:8px;background:var(--acc);color:var(--acc-fg);text-decoration:none;font-weight:600;font-size:16px;padding:14px 22px;border-radius:12px;transition:transform .15s,background .15s}
.btn:hover{background:var(--acc-h);transform:translateY(-1px)}.btn.sm{font-size:14px;padding:9px 16px;border-radius:10px}.btn.g{background:transparent;color:var(--ink);box-shadow:inset 0 0 0 1px var(--line)}.btn.g:hover{background:var(--card)}
.hero{padding:84px 0 96px}.hero .w{display:grid;grid-template-columns:1.15fr .85fr;gap:56px;align-items:center}
.kick{display:inline-block;font-size:13px;font-weight:600;color:var(--acc);background:var(--acc-soft);border-radius:99px;padding:5px 12px;margin-bottom:22px}
h1{font-size:clamp(36px,5.4vw,60px);line-height:1.08;letter-spacing:-.02em;margin:0}
.lead{font-size:19px;color:var(--muted);max-width:540px;margin:24px 0 34px}.acts{display:flex;gap:12px;flex-wrap:wrap}
.hero img{width:100%;border-radius:22px;display:block}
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
.grow{max-width:420px;margin:0 auto}@media(max-width:860px){.grow{max-width:300px}}.grow .g1{stroke-dasharray:200;stroke-dashoffset:200;animation:gd 1.2s .3s ease-out forwards}
.grow .g2{stroke-dasharray:120;stroke-dashoffset:120;animation:gd .8s 1.3s ease-out forwards}.grow .g3,.grow .g4{transform-box:fill-box;transform-origin:center bottom;transform:scale(0);animation:gs .7s 1.9s cubic-bezier(.3,1.4,.5,1) forwards}
.grow .g4{animation-delay:2.6s}.grow .lbl text{opacity:0;animation:gf .5s forwards}.grow .l0{animation-delay:.2s}.grow .l1{animation-delay:1s}.grow .l2{animation-delay:1.7s}.grow .l3{animation-delay:2.4s}
@keyframes gd{to{stroke-dashoffset:0}}@keyframes gs{to{transform:scale(1)}}@keyframes gf{to{opacity:1}}
.author{display:grid;grid-template-columns:96px 1fr;gap:36px;max-width:860px}.author .ava{width:96px;height:96px;border-radius:50%;object-fit:cover;background:var(--acc-soft);display:flex;align-items:center;justify-content:center}
.author h2{margin-bottom:24px}.author p{font-size:20px;line-height:1.65;margin:0 0 18px;color:var(--ink)}.author .sign{font-size:16px;color:var(--muted);margin-top:26px}
.sci{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:40px;border-top:1px solid var(--line);padding-top:36px}.sci h3{font-size:19px;font-weight:600;margin:0 0 8px}.sci p{margin:0;color:var(--muted)}
@media(prefers-reduced-motion:reduce){.grow *{animation:none!important;stroke-dashoffset:0!important;transform:none!important;opacity:1!important}}
@media(max-width:860px){.author{grid-template-columns:1fr;gap:20px}.author p{font-size:18px}}
footer{border-top:1px solid var(--line);padding:36px 0;font-size:15px;color:var(--muted)}footer .w{display:flex;gap:24px;flex-wrap:wrap;align-items:center}footer a{text-decoration:none}footer a:hover{color:var(--ink)}footer .sp{margin-left:auto}
.js .rv{opacity:0;transform:translateY(18px);transition:opacity .7s,transform .7s}.js .rv.in{opacity:1;transform:none}
@media(prefers-reduced-motion:reduce){.js .rv{opacity:1;transform:none;transition:none}html{scroll-behavior:auto}}
@media(max-width:860px){.hero{padding:48px 0 64px}.hero .w{grid-template-columns:1fr;gap:48px}section{padding:72px 0}h2{margin-bottom:32px}.lead{font-size:18px}}"""


ICON = '<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Golos+Text:wght@400;500;600;700&family=Unbounded:wght@500&display=swap"><link rel="icon" href="/favicon.ico" sizes="48x48"><link rel="icon" type="image/svg+xml" href="/favicon.svg">'  # постоянный адрес — иначе Google не покажет значок в выдаче


def render(lp: dict) -> str:
    lp = norm(lp)
    L, off = lp["links"], set(lp.get("off") or [])
    # игра теперь и на сайте (вход через Telegram): ссылка на игру в Telegram ведёт на /nunu, своя ссылка из админки — как есть
    play = "/nunu" if L["play"].startswith(f"https://t.me/{config.BOT_USERNAME}/") else E(L["play"])
    parts = []
    for k in lp["order"]:
        if k in off:
            continue
        b = lp[k]
        if k == "hero":
            pic = '<img src="%s" alt="%s">' % (E(b["img"]), E(b["title"].replace("\n", " "))) if b.get("img") else GROW
            kick = '<span class="kick">%s</span>' % E(b["kicker"]) if b.get("kicker") else ""
            two = '<a class="btn g" href="#how">%s</a>' % E(b["cta2"]) if b.get("cta2") and "how" not in off else ""
            parts.append(f'<section class="hero"><div class="w"><div class="rv">{kick}<h1>{_p(b["title"])}</h1>'
                         f'<p class="lead">{_p(b["sub"])}</p><div class="acts"><a class="btn" href="{"#doors" if "doors" not in off and lp["doors"].get("items") else play}">{E(b["cta"])} →</a>'
                         f'{two}</div></div><div class="rv">{pic}</div></div></section>')
        elif k == "doors" and b["items"]:
            sub = '<p class="lead rv">%s</p>' % _p(b["sub"]) if b.get("sub") else ""
            parts.append(f'<section id="doors"><div class="w"><h2 class="rv">{E(b["title"])}</h2>{sub}<div class="doors">'
                         + "".join('<a class="door rv" href="%s">%s<h3>%s</h3><p>%s</p></a>' % (
                             E(x.get("u") or play), '<img src="%s" alt="" loading="lazy" width="840" height="560">' % E(x["img"]) if x.get("img") else "",
                             E(x["t"]), _p(x["d"])) for x in b["items"]) + "</div></div></section>")
        elif k == "how" and b["items"]:
            parts.append(f'<section id="how"><div class="w"><h2 class="rv">{E(b["title"])}</h2><div class="steps">'
                         + "".join(f'<div class="rv"><div class="n">0{i + 1}</div><h3>{E(x["t"])}</h3><p>{_p(x["d"])}</p></div>'
                                   for i, x in enumerate(b["items"])) + "</div></div></section>")
        elif k == "features" and b["items"]:
            parts.append(f'<section id="features" class="alt"><div class="w"><h2 class="rv">{E(b["title"])}</h2><div class="cards">'
                         + "".join('<div class="card rv">%s<h3>%s</h3><p>%s</p>%s</div>' % (
                             '<img src="%s" alt="%s" loading="lazy">' % (E(x["img"]), E(x["t"])) if x.get("img") else "", E(x["t"]), _p(x["d"]),
                             '<a class="more" href="%s">Открыть</a>' % E(x["u"]) if x.get("u") else "")
                                   for x in b["items"]) + "</div></div></section>")
        elif k == "author" and b.get("text", "").strip():
            ph = '<img class="ava" src="%s" alt="Автор JoyDAO">' % E(b["img"]) if b.get("img") else '<div class="ava">%s</div>' % LEAF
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
                         f'<a class="btn" href="{play}">{E(b["btn"] or "К мостам")} →</a></div></section>')
        elif k == "faq" and b["items"]:
            parts.append(f'<section id="faq" class="alt"><div class="w faq"><h2 class="rv">{E(b["title"])}</h2>'
                         + "".join(f'<details class="rv"><summary>{E(x["q"])}</summary><p>{_p(x["a"])}</p></details>' for x in b["items"])
                         + "</div></section>")
    foot = "".join(f'<a href="{E(L[k])}">{t}</a>' for k, t in (("channel", "Канал"), ("chat", "Чат")) if L.get(k)) + \
        ''.join(f'<a href="{u}">{t}</a>' for u, t in MENU[1:])
    seo = lp["seo"]
    title, desc, img = seo["title"] or lp["brand"], seo["desc"], absu(seo.get("img") or "/og.png")
    ld = [{"@context": "https://schema.org", "@type": "WebSite", "name": lp["brand"], "url": SITE + "/", "inLanguage": "ru"},
          {"@context": "https://schema.org", "@type": "Organization", "name": lp["brand"], "description": desc, "url": SITE + "/",
           "logo": SITE + "/favicon.svg", "sameAs": [L[k] for k in ("channel", "chat") if L.get(k)]}]
    if "faq" not in off and lp["faq"].get("items"):
        ld.append({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": x["q"], "acceptedAnswer": {"@type": "Answer", "text": x["a"]}} for x in lp["faq"]["items"]]})
    head = (f'<link rel="canonical" href="{SITE}/"><meta property="og:url" content="{SITE}/"><meta property="og:site_name" content="{E(lp["brand"])}">'
            f'<meta property="og:locale" content="ru_RU"><meta name="twitter:card" content="{"summary_large_image" if img else "summary"}">'
            + (f'<meta property="og:image" content="{E(img)}">' if img else "")
            + (f'<meta name="google-site-verification" content="{E(seo["gsc"])}">' if seo.get("gsc") else "")
            + '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False).replace("</", "<\\/") + "</script>")
    return f"""<!doctype html><html lang="ru"><head><meta charset="utf-8">{I18N}<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(title)}</title><meta name="description" content="{E(desc)}">
<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc)}">{head}<meta property="og:type" content="website">
<meta name="theme-color" content="#FBF7EE">{ICON}<script>document.documentElement.className="js"</script><style>{CSS}{HEADER_CSS}</style></head><body>
{header("/")}
<main>{"".join(parts)}</main>
<footer><div class="w"><span>{E(lp["footer"])}</span>{foot}<a class="sp" href="{play}">К мостам →</a></div></footer>
<script>(()=>{{const o=new IntersectionObserver(es=>es.forEach(e=>{{if(e.isIntersecting){{e.target.classList.add("in");o.unobserve(e.target)}}}}),{{rootMargin:"0px 0px -8% 0px"}});
document.querySelectorAll(".rv").forEach(e=>o.observe(e))}})()</script>{tg_js()}</body></html>"""
