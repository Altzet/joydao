"""Сайт (18.12): номера мостов на /pro-… — по главной, короткий H1 на /uchastok, перевод плана «если — то»."""
import json
import re
from pathlib import Path

from fastapi.testclient import TestClient


def test_bridge_numbers_follow_home():
    from app import landing, pause
    c = TestClient(pause.app)
    home = c.get("/o-joydao").text
    order = [k for k in re.findall(r'data-intro="([a-z]+)"', home)]  # острова главной по порядку (номер = место среди всех островов)
    isl = re.findall(r'<a class="isl[^"]*" (?:href="/pro-([a-z]+)"|href="[^"]*")', home)
    nums = {k: i + 1 for i, k in enumerate(isl) if k}
    assert order and nums == {k: landing.ISL_N[k] for k in nums}
    for k in ("ugadai", "blizhe", "sad", "obmen", "uchastok", "tech", "mir", "joy"):
        kick = re.findall(r'class="kick">Мост (\d+)<', c.get(f"/pro-{k}").text)
        assert kick == ([str(nums[k])] if k in nums else []), k  # нет среди островов главной — без номера


def test_uchastok_short_h1_keeps_seo():
    from app import pause
    s = TestClient(pause.app).get("/uchastok").text
    assert "<h1>Планировщик участка: чертёж и 3D</h1>" in s
    assert 'og:title" content="Планировщик дачного участка онлайн: чертёж в метрах и прогулка в 3D"' in s
    assert s.index('class="acts d3"') < s.index('class="demo3d"')  # кнопки — сразу под подзаголовком


def test_plan_templates_translated():
    for lang in ("en", "uk"):
        d = json.loads((Path(__file__).resolve().parent.parent / "static" / "i18n" / f"{lang}.json").read_text(encoding="utf-8"))
        assert d["Цель: {}."].count("{}") == 1 and d["Если {}, то: {}."].count("{}") == 2


def test_bottom_menu_is_the_app_menu():
    """23.12: нижнее меню — для приложения, «Карта» по центру; сайт — в «Ещё». На сайте и в игре одинаково."""
    from app import landing, pause
    t = landing.tabbar("/")
    bar, sheet = t.split('class="tb-sheet"')
    names = re.findall(r"</svg>([^<]+)</a>", bar)
    assert names == ["Сегодня", "Сад", "Карта", "Участок", "Ещё"]
    assert "Сайт JoyDAO</a>" in sheet and "Главная" not in t
    game = Path(pause.__file__).parent.parent.joinpath("static/nunu.html").read_text("utf-8")
    nav = game[game.index("const NAV=["):game.index("const MORE=")]
    assert [m for m in re.findall(r'\["\w+","([^"]+)"', nav)] == names


def test_name_button_opens_settings():
    """28.12: кнопка с аватаром и именем в шапке открывает настройки — в игре и на страницах сайта."""
    from app import landing, pause
    game = Path(pause.__file__).parent.parent.joinpath("static/nunu.html").read_text("utf-8")
    assert '<button class="me" data-n="settings"' in game and 'b.dataset.n==="settings")settings()' in game
    assert 'a.href="/nunu?to=settings"' in landing.ME_JS and 'get("to")==="settings"' in game


def test_name_dot_has_mood_colors():
    """28.12: огонёк у имени — цвета настроения; на сайте те же, что в игре."""
    from app import landing, pause
    game = Path(pause.__file__).parent.parent.joinpath("static/nunu.html").read_text("utf-8")
    mood = re.findall(r'"(#\w{6})"\]', re.search(r"const MOOD=(.*)", game)[1])
    assert len(mood) == 4 and mood == json.loads(re.search(r"var C=(\[[^]]+\])", landing.ME_JS)[1])
