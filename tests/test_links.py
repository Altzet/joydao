"""Перекрёстные ссылки (23.12): по теме в обе стороны, кнопки статей — в Telegram, языки графиков света."""
import re

from fastapi.testclient import TestClient

from app import i18n_web, landing, nunu, pages, pause


def test_related_links_open():
    c = TestClient(pause.app)
    for k, us in pages.REL.items():
        for u in us:
            assert u in pages.REL_T and u != "/" + k
    for u in {u for us in pages.REL.values() for u in us} | {u for u, _, _ in landing.FOOT}:
        assert c.get(u).status_code == 200, u
    for k in pages.PAGES:
        assert 'class="rel"' in c.get("/" + k).text, k
    for k in pages.INTRO:
        assert 'class="rel"' in c.get("/pro-" + k).text, k


def test_article_buttons_lead_to_telegram():
    t = TestClient(pause.app).get("/voprosy-dlya-pary").text
    assert re.search(r'href="https://t\.me/[^"]+startapp=d-blizhe-site-voprosy-dlya-pary" data-web="/blizhe"', t)
    for u in ("/voprosy-dlya-pary", "/uchastok", "/pro-uchastok", "/pro-sad", "/o-joydao"):  # 27.12: обхода через браузер нет
        assert "Открыть в браузере" not in TestClient(pause.app).get(u).text, u
    assert "obmen-login" in landing.TG_JS  # вошёл на сайте — мост открывается здесь же
    assert 'data-web="/nunu?startapp=plot"' in TestClient(pause.app).get("/uchastok").text
    m = TestClient(pause.app).get("/manifest").text
    assert '<a href="/pro-ugadai">' in m and '<a href="/ugadai">' not in m


def test_doors_known_everywhere():
    """Мост из ссылки Telegram знают и приложение (DGO), и счётчик «Откуда приходят»."""
    dgo = re.search(r"const DGO=\{(.*?)\};", open("static/nunu.html", encoding="utf-8").read())[1]
    for d in pages.TG_DOOR.values():
        assert re.search(rf"\b{d}:", dgo) and d in nunu.DOORS


def test_queue_links_keep_language_and_ru_only_hidden():
    s = '<html lang="ru"><head></head><a href="/svet/kyiv/1.1">1.1</a><a data-ru href="/bank-vremeni">Банк</a></html>'
    out = i18n_web.page(s, "uk", "/svet/kyiv")
    assert 'href="/uk/svet/kyiv/1.1"' in out and "/bank-vremeni" not in out
    assert "/bank-vremeni" in i18n_web.page(s, "ru", "/svet/kyiv")


def test_external_links_open_in_new_window():
    """28.12: правило пользователя. Обработчик стоит на каждой странице сайта."""
    c = TestClient(pause.app)
    for u in ("/", "/o-joydao", "/manifest", "/rules", "/opros", "/svet", "/mir", "/poselenie", "/obmen", "/predlozheniya", *("/" + k for k in pages.PAGES)):
        assert 'a.target="_blank"' in c.get(u).text, u


def test_kak_sprosit():
    """28.12: справочник «Как спросить» на трёх языках: у каждой темы и страны есть запрос, у /en/ нет русского текста."""
    from app import sprosit
    n = len(sprosit.T["ru"]["topics"]["rights"])
    for lang, t in sprosit.T.items():
        assert t.keys() == sprosit.T["ru"].keys() and tuple(t["topics"]) == sprosit.TOPICS, lang
        assert all(len(x) == n and all(x) for x in t["topics"].values()) and all(len(t[k]) == len(sprosit.T["ru"][k]) for k in ("ask", "w", "faq", "rules", "pairs", "ver")), lang
    for cc, c in sprosit.CC.items():
        assert tuple(c["q"]) == sprosit.TOPICS and set(sprosit.TOPICS) - {"people"} <= set(c["to"]), cc
        assert all(u.startswith("https://") or not u and tel for xs in c["to"].values() for _, u, tel in xs), cc
    cl = TestClient(pause.app)
    ru, uk, en = (cl.get(p + "/kak-sprosit").text for p in ("", "/uk", "/en"))
    assert "Как спросить, чтобы найти ответ" in ru and "Як запитати, щоб знайти відповідь" in uk and "How to ask so you find an answer" in en
    assert 'href="https://joydao.org/en/kak-sprosit"' in en and 'hreflang="uk"' in ru and "/uk/kak-sprosit<" in cl.get("/sitemap.xml").text
    main = re.sub(r"<script.*?</script>", "", en[en.index("<main"):], flags=re.S)
    assert not re.search("[А-Яа-я]", re.sub(r"<li>.*?</li>|<a [^>]*>[^<]*</a>", "", main)), re.findall("[А-Яа-я ]{3,}", main)
    m = re.sub(r"<script.*?</script>", "", uk[uk.index("<main"):uk.index('class="rel"')], flags=re.S)
    assert all(sprosit.html.escape(x) in m for r in sprosit.T["uk"]["faq"] for x in r)  # словарь сайта украинский текст не портит
    assert not re.search("[ыэъё]", re.sub(r'<ul class="kl">.*?</ul>|<[^>]*>', "", m))  # в списках — названия служб на языке страны
    assert all('href="/kak-sprosit"' in cl.get(p).text for p in ("/", "/komu-mozhno-doveryat", "/opros"))
