<p align="center"><img src="docs/cover.jpg" alt="JoyDAO — мосты доверия" width="720"></p>

# JoyDAO — мосты доверия

**Сайт: [joydao.org](https://joydao.org)** · Telegram: [@JOYDAO_bot](https://t.me/JOYDAO_bot) · канал [@joydao](https://t.me/joydao) · чат [@joydao_club](https://t.me/joydao_club)

JoyDAO — площадка в Telegram и на сайте [joydao.org](https://joydao.org), где люди лучше понимают друг друга, сажают сад намерений и делятся достатком без денег. Путь JoyDAO — от дефицита к изобилию: понимаем друг друга, делимся достатком, строим жизнь на ресурсах.

Это репозиторий с открытым кодом сайта и бота JoyDAO.

## Мосты JoyDAO

- 🤝 **Взаимопонимание с другом.** Ты отвечаешь за друга, друг за тебя, потом каждый открывает карточки о себе. Поняли друг друга — мост крепнет: канатный → подвесной → дощатый → каменный.
- 💞 **Узнай ближе.** Вопросы для пары, от лёгких к личным: отвечаете друг за друга и открываете ответы.
- 🌱 **Сад намерений.** Маленькое дело в формате «если…, то…» — бот напомнит в нужный день и час, сделанное распускается в саду. [Как составить план](https://joydao.org/esli-to).
- 🔄 **Обмен.** Урожай, вещи, умения: дарю, меняю или «часами» (банк времени). Сначала с друзьями по мостам, потом со всеми. [joydao.org/obmen](https://joydao.org/obmen).
- 🏡 **Участок мечты.** Чертёж участка в метрах со спутником, солнцем и тенями, прогулка в 3D. [joydao.org/uchastok](https://joydao.org/uchastok).
- 🗺 **Мост доверия.** Опрос о доверии к профессиям с картой стран. [joydao.org/opros](https://joydao.org/opros).

Ещё: погодное семя, большая цель, компания по одной ссылке, «Бутылка в море» (мост с незнакомцем, только если хотят оба). Ценности и правила — в [манифесте](https://joydao.org/manifest) и [своде правил](https://joydao.org/rules).

Вход — через Telegram: ни паролей, ни кодов. Многое открыто и гостю на сайте.

*English below.*

## На чём стоит

Каждое решение в JoyDAO опирается на исследование. Где опоры нет, мы так и пишем: гипотеза.

| Что в JoyDAO | Опора |
|---|---|
| Вопросы от лёгких к личным | Aron et al., 1997 — близость растёт от постепенной взаимной откровенности |
| «Кто я, по-твоему?» | Carlson (мета-восприятие); Boothby et al., 2018 — мы плохо угадываем, как нас видят другие |
| Стадии моста | Hall, 2018 — дружба крепнет от времени, проведённого вместе |
| Дело «если…, то…» | Gollwitzer & Sheeran, 2006 — намерения реализации |
| Мост можно починить | Silverman & Barasch, 2023 |
| Мост вместо счёта | соревнование отдаляет, совместное дело сближает |
| Обмен сначала по мостам, правила общие и открытые | Ostrom, 1990 — общими ресурсами устойчиво управляют сообщества с понятными границами и своими правилами |
| «Часами» — час за час | банки времени (Cahn, 2000); ⚠ гипотеза, что приживётся у нас |

JoyDAO — компас, а не рентген: она показывает, куда ты смотришь, и не ставит диагнозов.

## Почему код открыт

- **Вход только через Telegram.** Каждый запрос проверяется подписью `initData` (сервер: [app/nunu.py](app/nunu.py)).
- **Видно только своё.** На карте только твои мосты; аватарок нет.
- **Незнакомцы — только по взаимному желанию.** Пожаловаться можно кнопкой ⚑; [правила](https://joydao.org/rules) принимаешь перед входом.
- **Никакой рекламы и продажи данных.**

## Запуск

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env        # впишите BOT_TOKEN и WEBAPP_URL
.venv/bin/python -m app.main
```

Тесты: `pip install pytest httpx && BOT_TOKEN=1:t python -m pytest -q tests/test_nunu.py tests/test_nunu_server.py tests/test_pause.py`.
Сервер: systemd-юнит и скрипт установки (nginx + certbot) — в [deploy/](deploy/).

```
static/nunu.html   игра: один файл, vanilla JS, рисованный SVG
app/nunu.py        API игры: состояние и синхронизация, партии, мосты, гости, бутылки, напоминания, уклон участка, спутник
app/nunu_wx.py     погодные семена (прогноз Open-Meteo)
app/nunu_subs.py   ситуации участников: проверка ИИ, опрос в канале, итог
app/obmen.py       обмен изобилием /obmen: предложения, отклики, вход через Telegram на сайте
static/obmen.html  страница обмена (на сайте и вкладкой в игре)
app/nunu_reports.py жалобы ⚑
app/nunu_admin.py  админка /nunu/admin: ситуации, карточки, дела, лендинг, версии
app/landing.py, app/pages.py, app/rules.py   сайт: лендинг, SEO-страницы, правила
app/pause.py       бот JoyDAO: профиль, кнопка приложения, запуск фоновых задач
app/main.py        точка входа
tests/             pytest
```

Старый JoyDao (портрет по дате рождения, совместимость, знакомства, JOY energy и монета на TON) не удалён: включается `LEGACY=1`, описание — в [docs/LEGACY.md](docs/LEGACY.md).

---

## English

**JoyDAO — bridges of trust.** Website: [joydao.org](https://joydao.org) · Telegram: [@JOYDAO_bot](https://t.me/JOYDAO_bot)

JoyDAO is a platform in Telegram and at [joydao.org](https://joydao.org) where people understand each other better, grow a garden of intentions and share what they have without money. Our path is from scarcity to abundance.

- 🤝 **Understanding a friend:** answer about yourself, your friend tries to understand you, and back. Understand each other and the bridge gets stronger: rope → suspension → planks → stone.
- 💞 **Closer:** questions for couples, from light to personal.
- 🌱 **Garden of intentions:** small *if–then* plans; the bot reminds you at the hour you pick; what you did blooms in your garden.
- 🔄 **Sharing:** harvest, things, skills — as a gift, a swap, or in "hours" (a time bank). First with friends, then everyone.
- 🏡 **Dream plot:** a to-scale map of your land with satellite view, sun and shadows; walk it in 3D.
- 🗺 **Bridge of trust:** a survey on trust in professions, with a world map.

Every design decision is backed by research (Aron 1997, Gollwitzer & Sheeran 2006, Hall 2018, and others); anything without support is labelled a hypothesis.

▶ [Open in Telegram](https://t.me/JOYDAO_bot/mosty) · [Website](https://joydao.org) · [Sharing](https://joydao.org/obmen) · Interface in Russian, Ukrainian and English.

Stack: Python, aiogram 3, FastAPI, SQLite, and a single-file vanilla JS Mini App with hand-drawn SVG.

## License

[AGPL-3.0](LICENSE). You may use, study and modify the code. If you run a modified version as a service, you must publish your changes too.
