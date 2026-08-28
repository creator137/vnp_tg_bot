# VLESS VPN bot

Telegram bot for a small 3x-ui/Xray trial: one VLESS client per allowed Telegram
user, with a fixed expiry date, traffic quota, and IP limit.

## What it does

- keeps access behind an admin-managed whitelist;
- creates or recovers one 3x-ui client per Telegram account;
- returns the VLESS URL and a QR code;
- displays expiry and traffic remaining;
- disables and re-enables an existing client when access is revoked or restored.

## Setup

1. In 3x-ui, create and enable a VLESS inbound. Note its numeric ID.
2. Rotate the Telegram token and 3x-ui API token if they have ever been pasted into
   chat or logs.
3. Copy `.env.example` to `.env` and fill in the new secrets and inbound ID. The
   `XUI_BASE_URL` must include the panel's secret WebBasePath.
4. For a self-signed panel certificate, keep `XUI_VERIFY_TLS=false` during the test.
   Use a valid certificate and set it to `true` for production.
5. Start the bot:

```bash
docker compose up -d --build
docker compose logs -f bot
```

For local development with Python 3.11+:

```bash
python -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/python -m vpn_bot
```

On Windows, use `.venv\\Scripts\\python.exe` instead.

## Commands

- `/start`, `/profile` - create or display the caller's profile;
- `/qr` - send the first VLESS link as a QR code;
- `/admin_allow <telegram_id>` - allow a user and re-enable their existing profile;
- `/admin_revoke <telegram_id>` - remove access and disable their existing profile.

Admin IDs from `ADMIN_TG_IDS` are automatically whitelisted at startup.

To verify configuration without starting polling, run:

```bash
python scripts/smoke.py
```
