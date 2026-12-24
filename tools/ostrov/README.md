# Рисунки острова (карта в static/nunu.html)

Сцена собирается в Blender (`pip install bpy==5.3.1`, Python 3.13), пути внутри скриптов — `/tmp/m`.

1. Пустой остров: `python isl.py stage=5 base=1 w=1400 h=1190 spp=32 os=16.8 tz=.35 out=/tmp/m/spr/base.png`
2. Предметы по одному, той же камерой: `python isl.py mode=spr stage=5 w=1400 h=1190 spp=28 os=16.8 tz=.35 items=house,mill` (без `items` — все)
3. Один лист: `python atlas.py` → `ostrov-1.webp` и `isl.json` (координаты для `ISL_S` в nunu.html)

Новый лист класть в `static/img` под новым именем: браузер держит картинки 7 дней.

## Островки «бутылка» и «позвать»

Сцена — `ostrovki.py`, её запускает `isl.py` (скопировать в `/tmp/m/dio.py`):
`python isl.py mode=dio stage=5 it=bottle w=720 h=600 spp=28 out=/tmp/m/bottle.png` (второй — `it=inv`).
Готовые картинки — `static/img/ostrovok-butylka.webp` и `ostrovok-prichal.webp`, на карту их ставит `artIslet` в nunu.html.
