import asyncio
import logging

from aiogram import Bot, Dispatcher

from vpn_bot.config import Settings
from vpn_bot.db import Database
from vpn_bot.handlers import build_router
from vpn_bot.service import VPNService
from vpn_bot.xui import XUIClient


async def run() -> None:
    settings = Settings()  # type: ignore[call-arg]
    database = Database(settings.database_path)
    await database.connect(settings.admin_ids)

    bot = Bot(token=settings.bot_token)
    dispatcher = Dispatcher()
    try:
        async with XUIClient(
            settings.xui_base_url, settings.xui_api_token, settings.xui_verify_tls
        ) as xui:
            service = VPNService(settings, database, xui)
            dispatcher.include_router(build_router(settings, database, service))
            await bot.delete_webhook(drop_pending_updates=False)
            await dispatcher.start_polling(bot)
    finally:
        await bot.session.close()
        await database.close()


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    asyncio.run(run())


if __name__ == "__main__":
    main()

