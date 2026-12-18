"""Личная карточка-приглашение (18.12): фото, имя и ступень доверия того, кто зовёт, поверх картины «Построим мост?».
Друг в чате видит знакомого человека, а не общую рекламу. Рисует сервер (Pillow), шрифты бренда — static/fonts."""
from __future__ import annotations

import io
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent / "static"
W, H = 1200, 675
CREAM, INK, MUTED, ORANGE, GREEN = (251, 243, 230), (42, 31, 23), (91, 74, 60), (201, 122, 30), (31, 122, 90)
TX = {  # заголовок (имя — отдельно, не склоняем), вторая строка: обычное приглашение / в гости; что будет; слоган
    "ru": ("зовёт тебя", "на мост доверия", "в гости на участок", "Пара минут · вход через Telegram", "JoyDAO — мосты доверия", "Доверие «{}» · {} из {} дел"),
    "uk": ("кличе тебе", "на міст довіри", "в гості на ділянку", "Пара хвилин · вхід через Telegram", "JoyDAO — мости довіри", "Довіра «{}» · {} з {} справ"),
    "en": ("invites you", "to a bridge of trust", "to visit their plot", "A couple of minutes · sign in with Telegram", "JoyDAO — bridges of trust", "Trust: {} · {} of {} deeds"),
}


def _f(name: str, size: int, w: str) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(ROOT / "fonts" / name), size)
    try:
        f.set_variation_by_name(w)
    except Exception:  # Pillow без поддержки вариативных шрифтов — берём начертание по умолчанию
        pass
    return f


def _fit(d: ImageDraw.ImageDraw, t: str, name: str, size: int, w: str, maxw: int) -> ImageFont.FreeTypeFont:
    while size > 22 and d.textlength(t, font=_f(name, size, w)) > maxw:
        size -= 2
    return _f(name, size, w)


LIGHTS = ((214, 69, 54), (240, 176, 40), (46, 160, 90))  # светофор: красный → жёлтый → зелёный


def _light(f: float) -> tuple:
    """Цвет на шкале светофора, f от 0 до 1."""
    a, b, k = (LIGHTS[0], LIGHTS[1], f * 2) if f < .5 else (LIGHTS[1], LIGHTS[2], f * 2 - 1)
    return tuple(round(x + (y - x) * k) for x, y in zip(a, b))


def draw(name: str, lang: str = "ru", step: str = "", done: int = 0, total: int = 0,
         photo: bytes | None = None, plot: bool = False, lv: int = 0) -> bytes:
    """JPEG 1200×675. step — название ступени без значка («Мост»); пусто — строку доверия не рисуем."""
    t = TX.get(lang, TX["ru"])
    im = Image.open(ROOT / "img" / "priglashenie-ru.jpg").convert("RGB").resize((W, H))
    # слева — светлое поле под текст, плавно уходит в картину
    mask = Image.new("L", (W, 1))
    for x in range(W):
        mask.putpixel((x, 0), 255 if x < 600 else max(0, 255 - (x - 600) * 255 // 160))
    im.paste(Image.new("RGB", (W, H), CREAM), (0, 0), mask.resize((W, H)))
    d = ImageDraw.Draw(im)
    x0, av = 64, 150
    # фото (или первая буква имени) в белом круге
    circ = Image.new("L", (av, av))
    ImageDraw.Draw(circ).ellipse((0, 0, av - 1, av - 1), fill=255)
    pic = None
    if photo:
        try:
            pic = Image.open(io.BytesIO(photo)).convert("RGB")
            s = min(pic.size)
            pic = pic.crop(((pic.width - s) // 2, (pic.height - s) // 2, (pic.width + s) // 2, (pic.height + s) // 2)).resize((av, av))
        except Exception:
            pic = None
    if pic is None:
        pic = Image.new("RGB", (av, av), (200, 120, 50))
        g = ImageDraw.Draw(pic)
        for y in range(av):
            g.line((0, y, av, y), fill=(232 - y * 50 // av, 166 - y * 80 // av, 74 - y * 28 // av))
        ch = (name.strip()[:1] or "J").upper()
        g.text((av / 2, av / 2), ch, font=_f("Unbounded.ttf", 64, b"SemiBold"), fill="white", anchor="mm")
    d.ellipse((x0 - 6, 52, x0 + av + 6, 52 + av + 12), fill=(255, 255, 255))
    im.paste(pic, (x0, 58), circ)
    # заголовок: «Антон зовёт тебя / на мост доверия»
    name = name.strip() or "JoyDAO"
    if len(name) > 18:
        name = name[:17].rstrip() + "…"
    maxw = 640
    l1 = f"{name} {t[0]}"
    f1 = _fit(d, l1, "Unbounded.ttf", 50, b"SemiBold", maxw)
    l2 = t[2] if plot else t[1]
    f2 = _fit(d, l2, "Unbounded.ttf", 50, b"SemiBold", maxw)
    y = 250
    d.text((x0, y), l1, font=f1, fill=INK)
    y += f1.size + 14
    d.text((x0, y), l2, font=f2, fill=ORANGE)
    y += f2.size + 34
    if step and total:
        pill = t[5].format(step, done, total)
        fp = _f("Golos.ttf", 28, b"Medium")
        pw = d.textlength(pill, font=fp)
        # плашка + шкала светофора: градиент красный → зелёный, кружок — ступень (0…5)
        x1 = x0 + int(max(pw + 40, 360))
        d.rounded_rectangle((x0, y, x1, y + 80), radius=26, fill=(255, 255, 255))
        d.text((x0 + 20, y + 28), pill, font=fp, fill=INK, anchor="lm")
        tx0, tx1, ty = x0 + 20, x1 - 20, y + 60
        for x in range(tx0, tx1):
            d.line((x, ty - 4, x, ty + 4), fill=_light((x - tx0) / (tx1 - tx0)))
        f = max(0, min(lv, 5)) / 5
        cx = tx0 + 8 + f * (tx1 - tx0 - 16)
        d.ellipse((cx - 11, ty - 11, cx + 11, ty + 11), fill=(255, 255, 255), outline=_light(f), width=6)
        y += 104
    d.text((x0, y), t[3], font=_f("Golos.ttf", 28, b"Regular"), fill=MUTED)
    d.text((x0, H - 56), t[4], font=_f("Unbounded.ttf", 28, b"SemiBold"), fill=GREEN, anchor="ls")
    out = io.BytesIO()
    im.save(out, "JPEG", quality=88, optimize=True)
    return out.getvalue()


if __name__ == "__main__":  # проверка: python3 -m app.invite_card → /tmp/inv-*.jpg
    for i, kw in enumerate([dict(name="Антон", step="Мост", done=12, total=13, lv=3), dict(name="Олександра-Марія Коваленко", lang="uk", plot=True),
                            dict(name="Kate", lang="en", step="Footpath", done=1, total=1, lv=1)]):
        b = draw(**kw)
        assert b[:2] == b"\xff\xd8"
        Path(f"/tmp/inv-{i}.jpg").write_bytes(b)
