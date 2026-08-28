from __future__ import annotations

from collections.abc import Mapping
from typing import Any
from urllib.parse import quote

import aiohttp


class XUIError(RuntimeError):
    pass


class XUIClient:
    def __init__(self, base_url: str, api_token: str, verify_tls: bool = True) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_token = api_token
        self.verify_tls = verify_tls
        self._session: aiohttp.ClientSession | None = None

    async def __aenter__(self) -> XUIClient:
        connector = aiohttp.TCPConnector(ssl=None if self.verify_tls else False)
        self._session = aiohttp.ClientSession(
            connector=connector,
            headers={"Authorization": f"Bearer {self.api_token}"},
            timeout=aiohttp.ClientTimeout(total=20),
        )
        return self

    async def __aexit__(self, *_: object) -> None:
        if self._session is not None:
            await self._session.close()
            self._session = None

    async def get_inbound(self, inbound_id: int) -> dict[str, Any]:
        obj = await self._request("GET", f"/panel/api/inbounds/get/{inbound_id}")
        if not isinstance(obj, dict):
            raise XUIError("3x-ui returned an invalid inbound")
        return obj

    async def add_client(
        self,
        *,
        email: str,
        telegram_id: int,
        inbound_id: int,
        total_bytes: int,
        expires_at_ms: int,
        limit_ip: int,
    ) -> None:
        await self._request(
            "POST",
            "/panel/api/clients/add",
            json={
                "client": {
                    "email": email,
                    "totalGB": total_bytes,
                    "expiryTime": expires_at_ms,
                    "tgId": telegram_id,
                    "limitIp": limit_ip,
                    "comment": "Created by Telegram trial bot",
                    "enable": True,
                },
                "inboundIds": [inbound_id],
            },
        )

    async def get_client(self, email: str) -> dict[str, Any] | None:
        try:
            obj = await self._request("GET", f"/panel/api/clients/get/{quote(email, safe='')}")
        except XUIError as exc:
            if "not found" in str(exc).lower():
                return None
            raise
        return obj if isinstance(obj, dict) else None

    async def get_clients_by_telegram_id(self, telegram_id: int) -> list[dict[str, Any]]:
        obj = await self._request("GET", f"/panel/api/clients/get/tgId/{telegram_id}")
        return [item for item in obj if isinstance(item, dict)] if isinstance(obj, list) else []

    async def get_links(self, email: str) -> tuple[str, ...]:
        obj = await self._request("GET", f"/panel/api/clients/links/{quote(email, safe='')}")
        if not isinstance(obj, list):
            return ()
        return tuple(link for link in obj if isinstance(link, str) and link.startswith("vless://"))

    async def get_traffic(self, email: str) -> dict[str, Any]:
        obj = await self._request("GET", f"/panel/api/clients/traffic/{quote(email, safe='')}")
        return obj if isinstance(obj, dict) else {}

    async def set_enabled(self, email: str, enabled: bool) -> None:
        data = await self.get_client(email)
        if not data:
            return
        client = data.get("client") if isinstance(data.get("client"), dict) else data
        payload = dict(client)
        payload["enable"] = enabled
        await self._request(
            "POST", f"/panel/api/clients/update/{quote(email, safe='')}", json=payload
        )

    async def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        if self._session is None:
            raise RuntimeError("XUIClient must be used as an async context manager")
        url = f"{self.base_url}/{path.lstrip('/')}"
        try:
            async with self._session.request(method, url, **kwargs) as response:
                try:
                    payload = await response.json(content_type=None)
                except (aiohttp.ContentTypeError, ValueError) as exc:
                    raise XUIError(
                        f"3x-ui returned HTTP {response.status} with invalid JSON"
                    ) from exc
        except (aiohttp.ClientError, TimeoutError) as exc:
            raise XUIError(f"cannot connect to 3x-ui: {exc}") from exc

        if response.status >= 400:
            raise XUIError(f"3x-ui returned HTTP {response.status}")
        if not isinstance(payload, Mapping):
            raise XUIError("3x-ui returned an invalid response")
        if payload.get("success") is False:
            message = str(payload.get("msg") or "request failed")
            raise XUIError(f"3x-ui: {message}")
        return payload.get("obj")
