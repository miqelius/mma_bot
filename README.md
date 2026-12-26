# GeoWarrior MMA Telegram Bot

Aiogram 3 client for the GeoWarrior Fight Center API. The bot reads event and bout data from the same backend as the website; it does not maintain a second fight database.

## Setup

```bash
git clone https://github.com/miqelius/mma_bot.git
cd mma_bot
git checkout feature/geowarrior-api-integration
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

Configure these values in the local `.env` file:

- `BOT_TOKEN`: Telegram bot token from BotFather.
- `MMA_API_URL`: deployed GeoWarrior base URL, without a trailing slash.
- `MMA_BOT_API_TOKEN`: separate random secret; it must match the server-side `MMA_BOT_API_TOKEN` configured in GeoWarrior.
- `CACHE_TTL_SECONDS`: in-memory cache lifetime (default 45 seconds).
- `STALE_CACHE_TTL_SECONDS`: maximum age for last-known-good data during API outages (default 600 seconds).
- `API_TIMEOUT_SECONDS`: HTTP request timeout (default 12 seconds).
- `BOT_TIMEZONE`: event display timezone (default `Asia/Tbilisi`).

Run locally:

```bash
python main.py
```


## Deploy (Render / Railway)

The bot uses Telegram long polling, so deploy it as a **background worker** (not a web service) using the included `Dockerfile`. Configure all variables from `.env.example` in the service settings and run exactly **one instance**; two polling instances using the same Telegram bot token will conflict.

The Telegram bot and GeoWarrior API must both be reachable over HTTPS. Keep `MMA_BOT_API_TOKEN` private and set the same value only in the GeoWarrior server environment and the bot worker environment.

## Features

- Upcoming and live events, with past events in a separate view.
- Published fight matchups.
- `/start`, `/help`, `/events`, and `/fights` commands.
- Manual refresh button.
- Cache freshness indicator.
- In-memory TTL cache, a shared HTTP session, retries for temporary network errors, and stale-if-error fallback.
- HTML escaping for API-sourced text.
- No fabricated AI win probabilities.

## Cache behavior

The bot normally reuses the last successful API response for 45 seconds. If GeoWarrior is temporarily unavailable, it can serve the last successful response for up to 10 minutes and clearly labels it as stale. Cache is in process memory: it resets when the bot restarts and is not shared across multiple bot instances. If the bot is scaled to multiple instances, move caching to Redis or another shared cache.

## Security

- Never commit `.env` or real tokens.
- Keep `MMA_BOT_API_TOKEN` server-side only; never expose it in website JavaScript.
- Use a separate random API secret; do not reuse the Telegram bot token.
- The bot currently does not persist Telegram user profiles or favorites.

## Tests

```bash
BOT_TOKEN='123456:TEST_TOKEN' \
MMA_API_URL='https://example.com' \
MMA_BOT_API_TOKEN='test-api-token' \
python -m unittest discover -s tests -v
```

CI compiles the Python files and runs the unit tests. Live integration still requires the GeoWarrior migration, matching server/bot API secrets, a deployed API endpoint, and a real Telegram bot token.
