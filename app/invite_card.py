"""Личная карточка-приглашение (18.12): фото, имя и счёт дел того, кто зовёт, поверх картины с друзьями на мосту.
Друг в чате видит знакомого человека, а не общую рекламу. Рисует сервер (Pillow), шрифты бренда — static/fonts."""
from __future__ import annotations

import io
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent / "static"
W, H, SHIFT = 1200, 675, 60
CREAM, INK, MUTED, ORANGE, GREEN = (251, 243, 230), (42, 31, 23), (91, 74, 60), (201, 122, 30), (31, 122, 90)
TX = {  # обычное приглашение: две строки заголовка (имя — отдельно, не склоняем) и подпись; то же для «в гости»; слоган; счёт дел; если имени нет
    "ru": (("приглашает", "в JoyDAO", "Сообщество для друзей"), ("зовёт тебя", "в гости на участок", "Пара минут · вход через Telegram"),
           "JoyDAO — мосты доверия", "Сделано {} из {} дел", "Друг"),
    "uk": (("запрошує", "у JoyDAO", "Спільнота для друзів"), ("кличе тебе", "в гості на ділянку", "Пара хвилин · вхід через Telegram"),
           "JoyDAO — мости довіри", "Зроблено {} з {} справ", "Друг"),
    "en": (("invites you", "to JoyDAO", "A community for friends"), ("invites you", "to visit their plot", "A couple of minutes · sign in with Telegram"),
           "JoyDAO — bridges of trust", "{} of {} deeds done", "A friend"),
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


def draw(name: str, lang: str = "ru", done: int = 0, total: int = 0,
         photo: bytes | None = None, plot: bool = False) -> bytes:
    """JPEG 1200×675. total — сколько дел с отметкой; ноль — строку доверия не рисуем."""
    usual, visit, slogan, deeds, friend = TX.get(lang, TX["ru"])
    verb, where, note = visit if plot else usual
    name = name.strip() or friend
    # друзья на картине справа; сдвиг вправо — чтобы первая фигура вышла из-под текста
    im = Image.new("RGB", (W, H), CREAM)
    im.paste(Image.open(ROOT / "img" / "priglashenie-druzya.jpg").convert("RGB").resize((W, H)), (SHIFT, 0))
    # слева — светлое поле под текст, плавно уходит в картину
    mask = Image.new("L", (W, 1))
    for x in range(W):
        mask.putpixel((x, 0), 255 if x < 540 else max(0, 255 - (x - 540) * 255 // 150))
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
        ch = name[0].upper()
        g.text((av / 2, av / 2), ch, font=_f("Unbounded.ttf", 64, b"SemiBold"), fill="white", anchor="mm")
    d.ellipse((x0 - 6, 52, x0 + av + 6, 52 + av + 12), fill=(255, 255, 255))
    im.paste(pic, (x0, 58), circ)
    # заголовок: «Антон приглашает / в JoyDAO»
    if len(name) > 18:
        name = name[:17].rstrip() + "…"
    maxw = 600
    l1 = f"{name} {verb}"
    f1 = _fit(d, l1, "Unbounded.ttf", 50, b"SemiBold", maxw)
    f2 = _fit(d, where, "Unbounded.ttf", 50, b"SemiBold", maxw)
    y = 250
    d.text((x0, y), l1, font=f1, fill=INK)
    y += f1.size + 14
    d.text((x0, y), where, font=f2, fill=ORANGE)
    y += f2.size + 34
    if total:
        pill = deeds.format(done, total)
        fp = _f("Golos.ttf", 28, b"Medium")
        pw = d.textlength(pill, font=fp)
        # плашка + шкала светофора: градиент красный → зелёный, кружок — доля сделанных дел
        x1 = x0 + int(max(pw + 40, 360))
        d.rounded_rectangle((x0, y, x1, y + 80), radius=26, fill=(255, 255, 255))
        d.text((x0 + 20, y + 28), pill, font=fp, fill=INK, anchor="lm")
        tx0, tx1, ty = x0 + 20, x1 - 20, y + 60
        for x in range(tx0, tx1):
            d.line((x, ty - 4, x, ty + 4), fill=_light((x - tx0) / (tx1 - tx0)))
        f = max(0, min(done / total, 1))
        cx = tx0 + 8 + f * (tx1 - tx0 - 16)
        d.ellipse((cx - 11, ty - 11, cx + 11, ty + 11), fill=(255, 255, 255), outline=_light(f), width=6)
        y += 104
    d.text((x0, y), note, font=_f("Golos.ttf", 28, b"Regular"), fill=MUTED)
    d.text((x0, H - 56), slogan, font=_f("Unbounded.ttf", 28, b"SemiBold"), fill=GREEN, anchor="ls")
    out = io.BytesIO()
    im.save(out, "JPEG", quality=88, optimize=True)
    return out.getvalue()


if __name__ == "__main__":  # проверка: python3 -m app.invite_card → /tmp/inv-*.jpg
    for i, kw in enumerate([dict(name="Антон", done=12, total=13), dict(name="Олександра-Марія Коваленко", lang="uk", plot=True),
                            dict(name="Kate", lang="en", done=1, total=1)]):
        b = draw(**kw)
        assert b[:2] == b"\xff\xd8"
        Path(f"/tmp/inv-{i}.jpg").write_bytes(b)
