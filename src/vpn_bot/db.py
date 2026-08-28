from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import aiosqlite

from vpn_bot.models import Profile


class Database:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._connection: aiosqlite.Connection | None = None

    async def connect(self, admin_ids: frozenset[int]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._connection = await aiosqlite.connect(self.path)
        self._connection.row_factory = aiosqlite.Row
        await self._connection.execute("PRAGMA foreign_keys = ON")
        await self._connection.execute("PRAGMA journal_mode = WAL")
        await self._connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                telegram_id INTEGER PRIMARY KEY,
                username TEXT,
                first_name TEXT,
                is_allowed INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS vpn_profiles (
                telegram_id INTEGER PRIMARY KEY REFERENCES users(telegram_id),
                xui_email TEXT NOT NULL UNIQUE,
                inbound_id INTEGER NOT NULL,
                expires_at_ms INTEGER NOT NULL,
                total_bytes INTEGER NOT NULL,
                limit_ip INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )
        now = _now()
        for telegram_id in admin_ids:
            await self._connection.execute(
                """
                INSERT INTO users (telegram_id, is_allowed, created_at, updated_at)
                VALUES (?, 1, ?, ?)
                ON CONFLICT(telegram_id) DO UPDATE SET
                    is_allowed = 1,
                    updated_at = excluded.updated_at
                """,
                (telegram_id, now, now),
            )
        await self._connection.commit()

    async def close(self) -> None:
        if self._connection is not None:
            await self._connection.close()
            self._connection = None

    @property
    def connection(self) -> aiosqlite.Connection:
        if self._connection is None:
            raise RuntimeError("database is not connected")
        return self._connection

    async def touch_user(
        self, telegram_id: int, username: str | None, first_name: str | None
    ) -> None:
        now = _now()
        await self.connection.execute(
            """
            INSERT INTO users (telegram_id, username, first_name, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(telegram_id) DO UPDATE SET
                username = excluded.username,
                first_name = excluded.first_name,
                updated_at = excluded.updated_at
            """,
            (telegram_id, username, first_name, now, now),
        )
        await self.connection.commit()

    async def is_allowed(self, telegram_id: int) -> bool:
        row = await self._fetchone(
            "SELECT is_allowed FROM users WHERE telegram_id = ?", (telegram_id,)
        )
        return bool(row and row["is_allowed"])

    async def set_allowed(self, telegram_id: int, allowed: bool) -> None:
        now = _now()
        await self.connection.execute(
            """
            INSERT INTO users (telegram_id, is_allowed, created_at, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(telegram_id) DO UPDATE SET
                is_allowed = excluded.is_allowed,
                updated_at = excluded.updated_at
            """,
            (telegram_id, int(allowed), now, now),
        )
        await self.connection.commit()

    async def get_profile(self, telegram_id: int) -> Profile | None:
        row = await self._fetchone(
            "SELECT * FROM vpn_profiles WHERE telegram_id = ?", (telegram_id,)
        )
        return _row_to_profile(row) if row else None

    async def save_profile(self, profile: Profile) -> None:
        now = _now()
        await self.connection.execute(
            """
            INSERT INTO vpn_profiles (
                telegram_id, xui_email, inbound_id, expires_at_ms,
                total_bytes, limit_ip, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(telegram_id) DO UPDATE SET
                xui_email = excluded.xui_email,
                inbound_id = excluded.inbound_id,
                expires_at_ms = excluded.expires_at_ms,
                total_bytes = excluded.total_bytes,
                limit_ip = excluded.limit_ip,
                updated_at = excluded.updated_at
            """,
            (
                profile.telegram_id,
                profile.email,
                profile.inbound_id,
                profile.expires_at_ms,
                profile.total_bytes,
                profile.limit_ip,
                now,
                now,
            ),
        )
        await self.connection.commit()

    async def _fetchone(self, sql: str, values: tuple[object, ...]) -> aiosqlite.Row | None:
        async with self.connection.execute(sql, values) as cursor:
            return await cursor.fetchone()


def _row_to_profile(row: aiosqlite.Row) -> Profile:
    return Profile(
        telegram_id=row["telegram_id"],
        email=row["xui_email"],
        inbound_id=row["inbound_id"],
        expires_at_ms=row["expires_at_ms"],
        total_bytes=row["total_bytes"],
        limit_ip=row["limit_ip"],
    )


def _now() -> str:
    return datetime.now(UTC).isoformat()
