# Рисунки острова (карта в static/nunu.html)

Сцена собирается в Blender (`pip install bpy==5.3.1`, Python 3.13), пути внутри скриптов — `/tmp/m`.

1. Пустой остров: `python isl.py stage=5 base=1 w=1400 h=1190 spp=32 os=16.8 tz=.35 out=/tmp/m/spr/base.png`
2. Предметы по одному, той же камерой: `python isl.py mode=spr stage=5 w=1400 h=1190 spp=28 os=16.8 tz=.35 items=house,mill` (без `items` — все)
3. Один лист: `python atlas.py` → `ostrov-1.webp` и `isl.json` (координаты для `ISL_S` в nunu.html)

Новый лист класть в `static/img` под новым именем: браузер держит картинки 7 дней.

## Островки «бутылка», «позвать» и «базар»

Сцена — `ostrovki.py`, её запускает `isl.py` (скопировать в `/tmp/m/dio.py`):
`python isl.py mode=dio stage=5 it=bottle w=720 h=600 spp=28 out=/tmp/m/bottle.png` (остальные — `it=inv` и `it=bazar`).
Готовые картинки — `static/img/ostrovok-butylka.webp`, `ostrovok-prichal.webp` и `ostrovok-bazar.webp`, на карту их ставит `artIslet` в nunu.html.

## Виды сада (Настройки → «Вид сада»)

Сцена — `sad.py`, её тоже запускает `isl.py` (скопировать в `/tmp/m/dio.py`). Для каждого вида `v` (`meadow`, `island`, `dusk`, `plan`):
- пустой фон: `python isl.py mode=dio stage=5 v=meadow p=bg w=1080 h=720 spp=28 out=/tmp/m/sad/meadow-bg.png`
- все растения одним кадром: `… p=spr w=2700 h=765 out=/tmp/m/sad/meadow-spr.png`
- мост острова: `… v=island p=br w=1080 h=720 out=/tmp/m/sad/island-br.png`

Потом `python sad_list.py` из `/tmp/m` (рядом нужен `sad_nebo.py`): получаются `sad-<вид>-fon.webp`, `sad-<вид>.webp` и `sad.json` — координаты для `GSP` в nunu.html.
Место каждого растения считает `gardenScene` в nunu.html; камера, пруд и дорожка в `GSC` — те же, что в `sad.py`.

## Погода в сообщениях бота (`static/img/bot/sun|rain|snow|frost|wind.jpg`)

Сцена — `pogoda.py`, её тоже запускает `isl.py` (скопировать в `/tmp/m/dio.py`). Для каждого вида `v`:
`python isl.py mode=dio stage=5 v=sun w=1200 h=675 spp=40 out=/tmp/m/sun.png`, потом
`python pogoda_nebo.py sun /tmp/m/sun.png sun.jpg pogoda_znak.png` — небо, солнце, луна, дождь, снег и знак JoyDAO.

## Остальные картинки бота (`static/img/bot/*.jpg`)

Сцены — `sceny.py`, запуск тот же (скопировать в `/tmp/m/dio.py`, рядом нужен `Unbounded.ttf` из `static/fonts`). Виды `v`:
`most1`–`most4` (мосты по ступеням: канатный, подвесной, дощатый, каменный), `meet` (мост ещё не сошёлся), `mutual` (взаимная бутылка), `bottle`, `party` (вопросы), `guess` (открытые карточки), `joint` (общее дело), `deed` (дело на сегодня), `garden`, `help`, `visit`, `exchange`, `mood`, `note` (всё прочее).
Небо для `pogoda_nebo.py` — `sun`, `zakat` или `vecher`, у каждой сцены своё: словарь `SKYV` в начале `sceny.py`.
