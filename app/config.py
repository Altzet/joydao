"""Конфигурация из переменных окружения (.env)."""
import os
from pathlib import Path

# Простая загрузка .env без зависимостей
_env = Path(__file__).parent.parent / ".env"
if _env.exists():
    for line in _env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, _, v = line.partition("=")
            os.environ.setdefault(k.strip(), v.strip())

BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
WEBAPP_URL = os.environ.get("WEBAPP_URL", "")   # https://ваш-домен (для кнопки Mini App)
HOST = os.environ.get("HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT", "8080"))
# Сколько анкет отдавать в ленту за раз (лучшие по созвучию). Дневного лимита нет.
FEED_LIMIT = int(os.environ.get("FEED_LIMIT", "100"))
ADMIN_CHAT_ID = os.environ.get("ADMIN_CHAT_ID", "")  # чат премодерации (опционально)

# --- Агент-контентщик канала ---
NUNU_ADMIN_KEY = os.environ.get("NUNU_ADMIN_KEY", "")  # комната администратора /nunu/admin; пусто — выключена
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-haiku-4-5-20251001")
CHANNEL_ID = os.environ.get("CHANNEL_ID", "")        # @joydao — куда публиковать
POST_HOUR = int(os.environ.get("POST_HOUR", "8"))    # час поста по времени сервера (UTC)
MAILING_HOUR = int(os.environ.get("MAILING_HOUR", "6"))  # час рассылки «энергия дня» (UTC, 6 = 9 МСК)
BOT_USERNAME = os.environ.get("BOT_USERNAME", "JOYDAO_bot")
# 17.12: предупреждения о свете — отдельный бот (app/svet.py). Пусто — свет живёт в @JOYDAO_bot, как раньше
SVET_BOT_TOKEN = os.environ.get("SVET_BOT_TOKEN", "")
SVET_BOT_USERNAME = os.environ.get("SVET_BOT_USERNAME", "")
COMMUNITY_CHAT_URL = os.environ.get("COMMUNITY_CHAT_URL", "https://t.me/joydao_club")  # общий чат сообщества

NUNU_APP = os.environ.get("NUNU_APP", "mosty")  # короткое имя Mini App в @BotFather: с 04.12 «mosty» (t.me/JOYDAO_bot/mosty); старое «nunu» тоже открывает игру
LEGACY = os.environ.get("LEGACY", "") == "1"  # 1 — старый JoyDao (знакомства, нумерология, рассылки); иначе бот JoyDAO, см. app/pause.py

if not BOT_TOKEN:
    raise RuntimeError("Укажите BOT_TOKEN в файле .env (см. .env.example)")
AUTO_PUBLISH = os.environ.get("AUTO_PUBLISH", "") == "1"  # 1 — утренний пост сразу в канал, без черновика
