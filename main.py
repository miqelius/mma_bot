import asyncio
import logging
from bot import bot, dp

async def main():
    logging.basicConfig(level=logging.INFO)
    print("🚀 MMA Intelligence Bot started with clean architecture...")
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
