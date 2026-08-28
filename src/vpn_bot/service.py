from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any

from vpn_bot.config import Settings
from vpn_bot.db import Database
from vpn_bot.models import Profile, ProfileView
from vpn_bot.xui import XUIClient


class AccessDeniedError(RuntimeError):
    pass


class ProvisioningError(RuntimeError):
    pass


class VPNService:
    def __init__(self, settings: Settings, db: Database, xui: XUIClient) -> None:
        self.settings = settings
        self.db = db
        self.xui = xui
        self._provision_lock = asyncio.Lock()

    async def ensure_profile(self, telegram_id: int) -> ProfileView:
        if not await self.db.is_allowed(telegram_id):
            raise AccessDeniedError

        async with self._provision_lock:
            profile = await self.db.get_profile(telegram_id)
            if profile is None:
                profile = await self._recover_profile(telegram_id)
            if profile is None:
                profile = await self._create_profile(telegram_id)
        return await self.get_profile_view(profile)

    async def get_profile_view(self, profile: Profile) -> ProfileView:
        traffic, links = await asyncio.gather(
            self.xui.get_traffic(profile.email), self.xui.get_links(profile.email)
        )
        used = _traffic_used(traffic)
        enabled = bool(traffic.get("enable", True))
        return ProfileView(profile=profile, used_bytes=used, links=links, enabled=enabled)

    async def set_user_allowed(self, telegram_id: int, allowed: bool) -> None:
        await self.db.set_allowed(telegram_id, allowed)
        profile = await self.db.get_profile(telegram_id)
        if profile is not None:
            await self.xui.set_enabled(profile.email, allowed)

    async def _recover_profile(self, telegram_id: int) -> Profile | None:
        candidates = await self.xui.get_clients_by_telegram_id(telegram_id)
        for item in candidates:
            client = item.get("client") if isinstance(item.get("client"), dict) else item
            inbound_ids = item.get("inboundIds", [])
            if self.settings.xui_inbound_id not in inbound_ids:
                continue
            profile = _profile_from_client(
                telegram_id, self.settings.xui_inbound_id, client, self.settings
            )
            if profile:
                await self.db.save_profile(profile)
                return profile
        return None

    async def _create_profile(self, telegram_id: int) -> Profile:
        inbound = await self.xui.get_inbound(self.settings.xui_inbound_id)
        if inbound.get("protocol") != "vless":
            raise ProvisioningError("Настроенный inbound не является VLESS")

        expires_at_ms = int(
            (datetime.now(UTC) + timedelta(days=self.settings.trial_days)).timestamp() * 1000
        )
        email = f"tg_{telegram_id}"
        existing = await self.xui.get_client(email)
        if existing:
            client = (
                existing.get("client")
                if isinstance(existing.get("client"), dict)
                else existing
            )
            if int(client.get("tgId") or 0) != telegram_id:
                raise ProvisioningError("Имя клиента уже занято в 3x-ui")
            profile = _profile_from_client(
                telegram_id, self.settings.xui_inbound_id, client, self.settings
            )
            if profile is None:
                raise ProvisioningError("Не удалось восстановить профиль из 3x-ui")
        else:
            await self.xui.add_client(
                email=email,
                telegram_id=telegram_id,
                inbound_id=self.settings.xui_inbound_id,
                total_bytes=self.settings.trial_total_bytes,
                expires_at_ms=expires_at_ms,
                limit_ip=self.settings.trial_limit_ip,
            )
            profile = Profile(
                telegram_id=telegram_id,
                email=email,
                inbound_id=self.settings.xui_inbound_id,
                expires_at_ms=expires_at_ms,
                total_bytes=self.settings.trial_total_bytes,
                limit_ip=self.settings.trial_limit_ip,
            )
        await self.db.save_profile(profile)
        return profile


def _profile_from_client(
    telegram_id: int, inbound_id: int, client: dict[str, Any], settings: Settings
) -> Profile | None:
    email = client.get("email")
    if not isinstance(email, str) or not email:
        return None
    return Profile(
        telegram_id=telegram_id,
        email=email,
        inbound_id=inbound_id,
        expires_at_ms=int(client.get("expiryTime") or 0),
        total_bytes=int(client.get("totalGB") or settings.trial_total_bytes),
        limit_ip=int(client.get("limitIp") or settings.trial_limit_ip),
    )


def _traffic_used(traffic: dict[str, Any]) -> int:
    if "usedTraffic" in traffic:
        return max(0, int(traffic.get("usedTraffic") or 0))
    return max(0, int(traffic.get("up") or 0) + int(traffic.get("down") or 0))
