import asyncio

from aiogram import Bot

from vpn_bot.config import Settings
from vpn_bot.xui import XUIClient


async def main() -> None:
    settings = Settings()  # type: ignore[call-arg]
    async with XUIClient(
        settings.xui_base_url, settings.xui_api_token, settings.xui_verify_tls
    ) as xui:
        inbound = await xui.get_inbound(settings.xui_inbound_id)

    bot = Bot(settings.bot_token)
    try:
        identity = await bot.get_me()
    finally:
        await bot.session.close()

    print(
        f"XUI inbound={inbound.get('id')} protocol={inbound.get('protocol')} "
        f"remark={inbound.get('remark')}"
    )
    print(f"Telegram bot=@{identity.username} id={identity.id}")


if __name__ == "__main__":
    asyncio.run(main())
