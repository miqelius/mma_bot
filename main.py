import asyncio
import logging

from bot import api, bot, dp


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    await api.start()
    try:
        # Polling cannot run while a webhook is configured; preserve queued updates.
        await bot.delete_webhook(drop_pending_updates=False)
        logging.getLogger(__name__).info("GeoWarrior MMA bot is starting")
        # Keep pending updates; dropping them on every restart can lose messages.
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await api.close()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
