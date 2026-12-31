"""Точка входа: python -m app.main — бот JoyDAO, сайт и фоновые задачи (app/pause.py)."""
import asyncio
import logging

from . import pause

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    try:
        asyncio.run(pause.main())
    except KeyboardInterrupt:
        print("Остановлено.")
