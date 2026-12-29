"""Языки сайта и игры (static/i18n.js): словари целы, и у каждой русской фразы игры и обмена есть перевод.

Упал test_every_phrase_has_translation — в static/nunu.html или static/obmen.html появилась фраза без перевода:
добавь её в static/i18n/en.json и uk.json (ключ — русская фраза, {} — подставленное значение)."""
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CYR = re.compile("[А-Яа-яЁё]")
P = "\x00"


def _dict(lang):
    return json.loads((ROOT / "static" / "i18n" / f"{lang}.json").read_text(encoding="utf-8"))


def _phrases(src: str) -> set[str]:
    """Как их видит i18n.js: строки и шаблоны JS, текст между тегами; ${…} → {}."""
    out: set[str] = set()

    def add(t):
        t = re.sub(r"\s+", " ", html.unescape(t)).strip()
        if CYR.search(t):
            out.add(t)

    def split(t):
        for m in re.finditer(r'(?:placeholder|title|aria-label|alt)="([^"]*)"', t):
            for x in m.group(1).split(P):
                add(x)
        for seg in re.split(r"<[^<>]*>", t):
            if P in seg:
                add(seg.replace(P, "{}"))
            for x in seg.split(P):
                add(x)

    def tpl(s, i):
        buf = []
        while True:
            c = s[i]
            if c == "\\":
                buf.append(s[i + 1]); i += 2; continue
            if c == "`":
                return i + 1, "".join(buf)
            if c == "$" and s[i + 1] == "{":
                i = js(s, i + 2, True); buf.append(P); continue
            buf.append(c); i += 1

    def js(s, i, inner=False):
        depth, prev = 0, ";"
        while i < len(s):
            c = s[i]
            if c in "\"'":
                j, buf = i + 1, []
                while s[j] != c and s[j] != "\n":
                    buf.append(s[j:j + 2] if s[j] == "\\" else s[j]); j += 2 if s[j] == "\\" else 1
                try:
                    split(json.loads('"' + "".join(buf).replace('"', '\\"').replace("\\'", "'") + '"'))
                except ValueError:
                    split("".join(buf))
                i, prev = j + 1, "a"; continue
            if c == "`":
                i, t = tpl(s, i + 1); split(t); prev = "a"; continue
            if s.startswith("//", i):
                i = s.index("\n", i); continue
            if s.startswith("/*", i):
                i = s.index("*/", i) + 2; continue
            if c == "/" and prev in "(,=:[!&|?{};+-*%<>~^":  # регулярное выражение
                j, cls = i + 1, False
                while not (s[j] == "/" and not cls) and s[j] != "\n":
                    cls = True if s[j] == "[" else False if s[j] == "]" else cls
                    j += 2 if s[j] == "\\" else 1
                i, prev = j + 1, "a"; continue
            if c == "{":
                depth += 1
            elif c == "}":
                if depth == 0 and inner:
                    return i + 1
                depth -= 1
            if not c.isspace():
                prev = "a" if c.isalnum() or c in "_$)]" else c
            i += 1
        return i

    pos = 0
    for m in re.finditer(r"<script[^>]*>(.*?)</script>", src, re.S):
        split(re.sub(r"<style.*?</style>", "", src[pos:m.start()], flags=re.S))
        js(m.group(1), 0)
        pos = m.end()
    split(re.sub(r"<style.*?</style>", "", src[pos:], flags=re.S))
    return out


def test_dictionaries_match():
    en, uk = _dict("en"), _dict("uk")
    assert en.keys() == uk.keys()
    for d in (en, uk):
        bad = [k for k, v in d.items() if not v or v.count("{}") != k.count("{}")]
        assert not bad, bad[:5]


def test_every_phrase_has_translation():
    en = _dict("en")
    for f in ("nunu.html", "obmen.html"):
        missing = sorted(p for p in _phrases((ROOT / "static" / f).read_text(encoding="utf-8")) if p not in en)
        assert not missing, f"{f}: нет перевода для {missing[:10]}"


def test_pages_load_translator(monkeypatch):
    from fastapi.testclient import TestClient
    from app import pause
    c = TestClient(pause.app)
    js = c.get("/i18n.js")
    assert js.status_code == 200 and "I18N_SET" in js.text and 'window.I18N_V||""' not in js.text
    assert c.get("/i18n/en.js").text.startswith("I18N_SET({")
    assert c.get("/i18n/xx.js").text == "I18N_SET({})"
    for path in ("/manifest", "/ot-avtora", "/uchastok", "/nunu", "/obmen", "/nope"):
        assert '<script src="/i18n.js"></script>' in c.get(path).text, path
    assert 'data-lang="uk"' in c.get("/manifest").text  # переключатель в шапке сайта


def test_bot_language():
    from app import pause
    assert [pause.lang_of(x) for x in (None, "ru", "uk", "en-US", "de", "be")] == ["ru", "ru", "uk", "en", "en", "ru"]
    assert pause.TEXTS.keys() == pause.BTN.keys() == {"ru", "uk", "en"}


def test_landing_defaults_translated():
    """Тексты главной по умолчанию (app/landing.py) — с переводом."""
    from app import landing
    en = _dict("en")
    missing = sorted(p for p in _phrases(landing.render(landing.default())) if p not in en)
    assert not missing, f"главная: нет перевода для {missing}"


def test_site_in_other_languages():
    """/en/…, /uk/… — страницы сайта, переведённые на сервере: язык, canonical, hreflang, ссылки внутри сайта."""
    from fastapi.testclient import TestClient
    from app import pause
    c = TestClient(pause.app)
    s = c.get("/en/uchastok").text
    assert '<html lang="en"' in s and 'href="https://joydao.org/en/uchastok"' in s and "garden plot planner" in s
    assert 'hreflang="uk" href="https://joydao.org/uk/uchastok"' in s and 'href="/en/manifest"' in s
    assert 'href="/uchastok" data-lang="ru"' in s  # переключатель ведёт на русскую версию
    assert "Розуміння" in c.get("/uk/ugadai").text and "<title>Understanding" in c.get("/en/ugadai").text
    assert 'hreflang="en"' in c.get("/").text and "/en/pro-sad" in c.get("/sitemap.xml").text
    assert c.get("/en/nunu").status_code == 404


def test_stati_i_svet_uk(monkeypatch):
    """19.12: статьи «100 вопросов для пары», «Банк времени»; графики света на /uk/svet/<место>/<очередь>."""
    from datetime import datetime, timedelta
    from fastapi.testclient import TestClient
    from app import pause, svet
    now = datetime.now(svet.KYIV)
    monkeypatch.setattr(svet, "schedule", lambda reg: ({"1.1": [(now, now + timedelta(hours=2))]}, {"1.1": {now.date()}}))
    cl = TestClient(pause.app)
    v = cl.get("/voprosy-dlya-pary").text
    assert v.count("<li>") >= 100 and 'translate="no"' in v and "бесплатн" not in v
    assert "Банк времени" in cl.get("/bank-vremeni").text
    k = cl.get("/kak-sozdat-soobshchestvo").text  # 28.12: статья о сообществе взаимопомощи
    assert "семь шагов" in k and 'href="/predlozheniya"' in k and 'translate="no"' in k and "/kak-sozdat-soobshchestvo<" in cl.get("/sitemap.xml").text
    assert all('href="/kak-sozdat-soobshchestvo"' in cl.get(p).text for p in ("/", "/bank-vremeni", "/pro-mir", "/manifest"))
    assert 'href="/kak-sozdat-soobshchestvo"' not in cl.get("/uk/").text + cl.get("/en/pro-mir").text
    e = cl.get("/kak-naiti-ekoposelenie").text  # 28.12: статья о поиске экопоселения
    assert "<table>" in e and 'href="/poselenie"' in e and "/kak-naiti-ekoposelenie<" in cl.get("/sitemap.xml").text
    assert all('href="/kak-naiti-ekoposelenie"' in cl.get(p).text for p in ("/", "/kak-sozdat-soobshchestvo", "/pro-mir", "/uchastok"))
    assert 'href="/kak-naiti-ekoposelenie"' not in cl.get("/uk/").text + cl.get("/uk/uchastok").text
    for u, near in (("/kak-naiti-druzei", ("/pro-ugadai", "/kak-sozdat-soobshchestvo")), ("/komu-mozhno-doveryat", ("/opros", "/pro-joy"))):  # 28.12: друзья и доверие
        assert "Вопросы" in cl.get(u).text and u + "<" in cl.get("/sitemap.xml").text
        assert all(f'href="{u}"' in cl.get(p).text for p in ("/", *near))
        assert f'href="{u}"' not in cl.get("/uk/").text + cl.get("/uk/opros").text
    u = cl.get("/uk/svet/kyiv/1.1").text
    assert "Графік відключень світла: черга 1.1, Київ" in u and 'hreflang="uk"' in u and 'href="/uk/svet/kyiv/1.1"' in u
    uk = svet.MONTHS[now.month - 1]  # 29.12: дата в заголовке и у дней
    assert f"<title>Графік відключень світла {now.day} {uk}: черга 1.1, Київ" in u and f"<h2>Сьогодні, {now.day} {uk}</h2>" in u
    assert "Надіслати сусідові" in u and f"<title>Power outage schedules {now.day} {now:%B} — Kyiv" in cl.get("/en/svet/kyiv").text
    assert cl.get("/uk/svet/nema").status_code == 404
    from app import i18n_web
    assert i18n_web.localized("/svet/chernivtsi/12") and not i18n_web.localized("/svet/chernivtsi/123")  # у Черновцов очереди без точки
    sm = cl.get("/sitemap.xml").text
    assert all(x in sm for x in ("/voprosy-dlya-pary<", "/bank-vremeni<", "/uk/svet/kyiv<")) and "/uk/bank-vremeni" not in sm
