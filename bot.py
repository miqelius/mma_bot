import asyncio
import logging
from datetime import datetime
from typing import Any

import aiohttp
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command

from config import BOT_TOKEN, MMA_API_URL, MMA_BOT_API_TOKEN

logger = logging.getLogger(__name__)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()


def get_main_menu():
    keyboard = [
        [types.InlineKeyboardButton(text="📅 Fight Center & Events", callback_data="upcoming_events")],
        [types.InlineKeyboardButton(text="🥊 Fight matchups", callback_data="matchups")],
        [types.InlineKeyboardButton(text="🧠 Analysis tools", callback_data="ai_scenarios")],
        [types.InlineKeyboardButton(text="📜 Completed events", callback_data="past_events")],
        [types.InlineKeyboardButton(text="👤 Profile", callback_data="profile")],
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=keyboard)


async def get_fight_data() -> dict[str, Any]:
    timeout = aiohttp.ClientTimeout(total=12)
    headers = {"Authorization": f"Bearer {MMA_BOT_API_TOKEN}"}
    async with aiohttp.ClientSession(timeout=timeout, headers=headers) as session:
        async with session.get(MMA_API_URL.rstrip("/") + "/api/mma/bot") as response:
            if response.status != 200:
                raise RuntimeError(f"GeoWarrior API returned HTTP {response.status}")
            payload = await response.json()
            if not isinstance(payload, dict):
                raise RuntimeError("GeoWarrior API returned an invalid response")
            return payload


def event_name(event: dict[str, Any]) -> str:
    value = event.get("name")
    if isinstance(value, dict):
        return str(value.get("en") or value.get("ka") or value.get("ru") or event.get("slug") or "MMA event")
    return str(value or event.get("slug") or "MMA event")


def event_date(event: dict[str, Any]) -> str:
    value = event.get("starts_at")
    if not value:
        return "Date TBA"
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return parsed.strftime("%Y-%m-%d %H:%M UTC")
    except ValueError:
        return str(value)


def event_lines(events: list[dict[str, Any]], status: str | None = None) -> str:
    selected = [item for item in events if status is None or item.get("status") == status]
    if not selected:
        return "No events found in GeoWarrior yet."
    lines = []
    for item in selected[:12]:
        place = " • ".join(str(x) for x in [item.get("location"), item.get("venue")] if x)
        line = f"• <b>{event_name(item)}</b>\n  {event_date(item)}"
        if place:
            line += f"\n  {place}"
        lines.append(line)
    return "\n\n".join(lines)


@dp.message(Command("start"))
async def start_cmd(message: types.Message):
    await message.answer(
        "🥊 <b>GeoWarrior MMA</b>\n\nLive event and fight information from the GeoWarrior Fight Center.",
        reply_markup=get_main_menu(),
        parse_mode="HTML",
    )


@dp.callback_query(F.data == "upcoming_events")
async def show_upcoming(callback: types.CallbackQuery):
    await callback.answer()
    try:
        payload = await get_fight_data()
        events = payload.get("events", [])
        text = "📅 <b>Upcoming & live events</b>\n\n" + event_lines(events)
        await callback.message.edit_text(text, reply_markup=get_main_menu(), parse_mode="HTML")
    except Exception:
        logger.exception("Could not load GeoWarrior events")
        await callback.message.edit_text("Fight data is temporarily unavailable. Please try again later.", reply_markup=get_main_menu())


@dp.callback_query(F.data == "matchups")
async def show_matchups(callback: types.CallbackQuery):
    await callback.answer()
    try:
        payload = await get_fight_data()
        bouts = payload.get("bouts", [])
        if not bouts:
            text = "🥊 No matchups have been published yet."
        else:
            lines = []
            for bout in bouts[:12]:
                title = f"{bout.get('fighter_a_name', 'Fighter A')} vs {bout.get('fighter_b_name', 'Fighter B')}"
                event = bout.get("event_name") or {}
                event_title = event.get("en") or event.get("ka") or "MMA" if isinstance(event, dict) else str(event)
                lines.append(f"• <b>{title}</b>\n  {event_title} • {bout.get('status', 'scheduled')}")
            text = "🥊 <b>Fight matchups</b>\n\n" + "\n\n".join(lines)
        await callback.message.edit_text(text, reply_markup=get_main_menu(), parse_mode="HTML")
    except Exception:
        logger.exception("Could not load GeoWarrior matchups")
        await callback.message.edit_text("Fight data is temporarily unavailable. Please try again later.", reply_markup=get_main_menu())


@dp.callback_query(F.data == "ai_scenarios")
async def show_analysis_status(callback: types.CallbackQuery):
    await callback.answer()
    await callback.message.edit_text(
        "🧠 <b>Analysis tools</b>\n\nNo predictive model is connected yet. GeoWarrior will not display made-up probabilities. Current tools focus on sourced fighter records and odds comparisons.",
        reply_markup=get_main_menu(),
        parse_mode="HTML",
    )


@dp.callback_query(F.data == "past_events")
async def show_past(callback: types.CallbackQuery):
    await callback.answer()
    try:
        payload = await get_fight_data()
        events = payload.get("events", [])
        text = "📜 <b>Completed events</b>\n\n" + event_lines(events, "completed")
        await callback.message.edit_text(text, reply_markup=get_main_menu(), parse_mode="HTML")
    except Exception:
        logger.exception("Could not load completed GeoWarrior events")
        await callback.message.edit_text("Fight history is temporarily unavailable.", reply_markup=get_main_menu())


@dp.callback_query(F.data == "profile")
async def profile_menu(callback: types.CallbackQuery):
    await callback.answer()
    await callback.message.edit_text(
        f"👤 <b>Telegram profile</b>\n🆔 ID: <code>{callback.from_user.id}</code>\n\nNo personal data is stored by this bot.",
        reply_markup=get_main_menu(),
        parse_mode="HTML",
    )


async def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
    logger.info("Starting GeoWarrior MMA Telegram bot...")
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
