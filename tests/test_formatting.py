from vpn_bot.formatting import format_bytes, format_profile
from vpn_bot.models import Profile, ProfileView


def test_format_bytes() -> None:
    assert format_bytes(0) == "0.0 Б"
    assert format_bytes(100 * 1024**3) == "100.0 ГБ"


def test_profile_never_shows_negative_remaining() -> None:
    profile = Profile(
        telegram_id=1,
        email="tg_1",
        inbound_id=2,
        expires_at_ms=1_893_456_000_000,
        total_bytes=100,
        limit_ip=3,
    )
    view = ProfileView(profile=profile, used_bytes=150, links=(), enabled=True)

    assert view.remaining_bytes == 0
    assert "Осталось: 0.0 Б" in format_profile(view)

