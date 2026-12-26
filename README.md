# GeoWarrior MMA Telegram Bot

Aiogram Telegram client for the GeoWarrior Fight Center API. Events, matchups and odds data are read from the same backend as the GeoWarrior website; the bot no longer queries a separate Supabase events table.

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

Configure:
- `BOT_TOKEN`: Telegram bot token.
- `MMA_API_URL`: deployed GeoWarrior base URL, without a trailing slash.
- `MMA_BOT_API_TOKEN`: same secret configured as `MMA_BOT_API_TOKEN` in GeoWarrior's server environment.

Run with `python main.py`.

## Bot behavior

- Upcoming/live events from `GET /api/mma/bot`.
- Fight matchups from the same endpoint.
- Completed event list.
- Profile displays the Telegram numeric ID only; the bot does not store personal data.
- No fabricated AI probabilities. Analysis menu clearly says no predictive model is connected.

## Security

The API token is server-side only. Never put it in a web client or commit a real `.env`. The GeoWarrior endpoint checks a bearer token and returns read-only data. Do not reuse the Telegram bot token as the API token.

## Verification checklist

1. Apply GeoWarrior migration `003_mma_fight_center.sql`.
2. Set the same random API secret in GeoWarrior's `MMA_BOT_API_TOKEN` and this bot's `.env`.
3. Set `MMA_API_URL` to the deployed GeoWarrior domain.
4. Verify `GET /api/mma/bot` with an Authorization Bearer header.
5. Run the bot and test `/start`, events, matchups and completed events.

The bot has not been deployed or exercised against live credentials/data by this repository change.
