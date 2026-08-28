from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Profile:
    telegram_id: int
    email: str
    inbound_id: int
    expires_at_ms: int
    total_bytes: int
    limit_ip: int


@dataclass(frozen=True, slots=True)
class ProfileView:
    profile: Profile
    used_bytes: int
    links: tuple[str, ...]
    enabled: bool

    @property
    def remaining_bytes(self) -> int:
        return max(0, self.profile.total_bytes - self.used_bytes)

