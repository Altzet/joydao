"""24.12: JoyDAO Club убран отовсюду, в том числе из опубликованной раньше главной."""
import copy
from pathlib import Path

from app import landing, pause


def test_old_published_landing_loses_club():
    lp = copy.deepcopy(landing.default())
    lp["v"] = 3
    lp["links"]["chat"] = "https://t.me/joydao_club"
    lp["faq"]["items"][0]["a"] = "Свой ответ. Обсуждаем в клубе @joydao_club."
    n = landing.norm(lp)
    assert n["links"]["chat"] == "" and n["faq"]["items"][0]["a"] == "Свой ответ."
    assert "joydao_club" not in landing.render(lp) and "https://t.me/joydao\"" in landing.render(lp)
    n["links"]["chat"] = "https://t.me/joydao_club"  # вернуть чат можно в админке
    assert landing.norm(n)["links"]["chat"] == "https://t.me/joydao_club"


def test_no_club_in_texts():
    for f in ("app/pages.py", "app/rules.py", "app/pause.py", "static/nunu.html", "static/i18n/uk.json", "static/i18n/en.json"):
        assert "joydao_club" not in Path(f).read_text(encoding="utf-8"), f
    for lang in ("ru", "uk", "en"):
        urls = [b.url for row in pause.kb(lang).inline_keyboard for b in row if b.url]
        assert urls == [pause.GAME_URL, pause.CHANNEL_URL]
