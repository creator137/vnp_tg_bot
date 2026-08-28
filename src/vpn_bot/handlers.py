from __future__ import annotations

import asyncio
from io import BytesIO

import qrcode
from aiogram import F, Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

from vpn_bot.config import Settings
from vpn_bot.db import Database
from vpn_bot.formatting import format_profile
from vpn_bot.service import AccessDeniedError, ProvisioningError, VPNService
from vpn_bot.xui import XUIError


def build_router(settings: Settings, db: Database, service: VPNService) -> Router:
    router = Router()
    profile_keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Показать ключ", callback_data="profile:key"),
                InlineKeyboardButton(text="QR-код", callback_data="profile:qr"),
            ],
            [InlineKeyboardButton(text="Обновить статистику", callback_data="profile:refresh")],
        ]
    )

    async def remember(message: Message) -> None:
        if message.from_user:
            await db.touch_user(
                message.from_user.id, message.from_user.username, message.from_user.first_name
            )

    async def load_view(message: Message):
        if not message.from_user:
            return None
        await remember(message)
        try:
            return await service.ensure_profile(message.from_user.id)
        except AccessDeniedError:
            await message.answer(
                f"Доступ пока не выдан. Отправьте администратору ваш Telegram ID: "
                f"{message.from_user.id}"
            )
        except (XUIError, ProvisioningError) as exc:
            await message.answer(
                "Не удалось получить VPN-профиль. Администратор уже может проверить ошибку."
            )
            raise RuntimeError(f"profile request failed for {message.from_user.id}: {exc}") from exc
        return None

    @router.message(CommandStart())
    @router.message(Command("profile"))
    async def profile_handler(message: Message) -> None:
        view = await load_view(message)
        if view:
            await message.answer(format_profile(view), reply_markup=profile_keyboard)

    @router.message(Command("qr"))
    async def qr_handler(message: Message) -> None:
        view = await load_view(message)
        if view:
            await _send_qr(message, view.links)

    @router.callback_query(F.data.startswith("profile:"))
    async def profile_callback(callback: CallbackQuery) -> None:
        await callback.answer()
        if not callback.message or not callback.from_user:
            return
        try:
            view = await service.ensure_profile(callback.from_user.id)
            action = callback.data.split(":", 1)[1] if callback.data else "refresh"
            if action == "key":
                await _send_links(callback.message, view.links)
            elif action == "qr":
                await _send_qr(callback.message, view.links)
            else:
                await callback.message.edit_text(
                    format_profile(view), reply_markup=profile_keyboard
                )
        except AccessDeniedError:
            await callback.message.answer("Доступ к боту отозван.")
        except (XUIError, ProvisioningError) as exc:
            await callback.message.answer("Панель временно недоступна. Попробуйте немного позже.")
            raise RuntimeError(f"callback failed for {callback.from_user.id}: {exc}") from exc

    @router.message(Command("admin_allow"))
    async def admin_allow(message: Message, command: CommandObject) -> None:
        await _admin_set_access(message, command, settings, service, True)

    @router.message(Command("admin_revoke"))
    async def admin_revoke(message: Message, command: CommandObject) -> None:
        await _admin_set_access(message, command, settings, service, False)

    return router


async def _admin_set_access(
    message: Message,
    command: CommandObject,
    settings: Settings,
    service: VPNService,
    allowed: bool,
) -> None:
    if not message.from_user or message.from_user.id not in settings.admin_ids:
        await message.answer("Команда доступна только администратору.")
        return
    try:
        telegram_id = int(command.args or "")
        if telegram_id <= 0:
            raise ValueError
    except ValueError:
        await message.answer("Укажите числовой Telegram ID после команды.")
        return

    try:
        await service.set_user_allowed(telegram_id, allowed)
    except XUIError as exc:
        await message.answer("Whitelist обновлён, но профиль в 3x-ui переключить не удалось.")
        raise RuntimeError(f"could not update 3x-ui client for {telegram_id}: {exc}") from exc
    action = "разрешён" if allowed else "отозван"
    await message.answer(f"Доступ для {telegram_id}: {action}.")


async def _send_links(message: Message, links: tuple[str, ...]) -> None:
    if not links:
        await message.answer("3x-ui не вернул VLESS-ссылку. Проверьте настройки inbound.")
        return
    await message.answer("Ваш VLESS-ключ:")
    for link in links:
        await message.answer(link, parse_mode=None)


async def _send_qr(message: Message, links: tuple[str, ...]) -> None:
    if not links:
        await message.answer("Для этого профиля пока нет VLESS-ссылки.")
        return
    data = await asyncio.to_thread(_make_qr, links[0])
    await message.answer_photo(
        BufferedInputFile(data, filename="vless-profile.png"),
        caption="QR-код первого VLESS-профиля",
    )


def _make_qr(value: str) -> bytes:
    image = qrcode.make(value)
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()
