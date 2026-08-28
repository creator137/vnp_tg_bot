from datetime import UTC, datetime

from vpn_bot.models import ProfileView


def format_bytes(value: int) -> str:
    value = max(0, value)
    units = ("Б", "КБ", "МБ", "ГБ", "ТБ")
    amount = float(value)
    for unit in units:
        if amount < 1024 or unit == units[-1]:
            return f"{amount:.1f} {unit}"
        amount /= 1024
    raise AssertionError("unreachable")


def format_profile(view: ProfileView) -> str:
    expires = datetime.fromtimestamp(view.profile.expires_at_ms / 1000, UTC)
    status = "активен" if view.enabled else "отключен"
    return (
        f"Ваш VPN-профиль: {status}\n\n"
        f"Действует до: {expires:%d.%m.%Y %H:%M} UTC\n"
        f"Использовано: {format_bytes(view.used_bytes)}\n"
        f"Осталось: {format_bytes(view.remaining_bytes)} из "
        f"{format_bytes(view.profile.total_bytes)}\n"
        f"Лимит IP/устройств: {view.profile.limit_ip}"
    )
