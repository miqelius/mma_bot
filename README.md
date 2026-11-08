# MMA Telegram Menu Bot

Supabase-ში შენახული MMA ღონისძიებების წამკითხველი ბოტის პროტოტიპი.

## Implemented behavior

- `/start` attempts to upsert the Telegram user into `users`, then shows the menu.
- Upcoming/history callbacks query `events` with `status=scheduled` or `status=completed`.
- Profile shows the Telegram user ID.
- The three scenario buttons return fixed strings and percentages. They do not run inference, use fight inputs, or calculate probabilities.

## Local setup

```bash
git clone https://github.com/miqelius/mma_bot.git
cd mma_bot
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

```bash
cp .env.example .env
# Configure your own Telegram token and server-side Supabase credentials.
python main.py
```

`config.py` loads `.env` and requires `BOT_TOKEN`, `SUPABASE_URL` and `SUPABASE_KEY`. Never put a privileged Supabase key in frontend code or commit it.

## Database contract observed in source

| Table | Fields referenced by the bot |
| --- | --- |
| `users` | `id` (Telegram numeric ID, used by upsert), `username` |
| `events` | `name`, `event_date`, `status`, `winner_name` |

No schema migration or RLS policy is included. These are fields used by the code, not a complete verified schema. Configure permissions for the intended server-side access before testing; an existing hosted database was not inspected.

## Manual check

With your own test tables, send `/start`, check the user upsert, then inspect scheduled/completed event lists. An empty events table should produce an empty-state message. Scenario values remain the same for every user.

## Limits

Synchronous database requests run inside async handlers. The bot has no event import, prediction model, payment, user statistics, or automatic news ingestion. Startup deletes the webhook and drops pending updates; do not run against an existing bot unless that behavior is intended. No automated tests are included.

## Source map

`main.py`: polling entrypoint. `bot.py`: menu and callbacks. `config.py`: settings. `database.py`: Supabase client.

## Verification scope

Documentation was checked against the default-branch source on 2026-11-08. Source inspection and Python syntax checks do not establish a working deployment. External services, credentials, and live data were not exercised.
