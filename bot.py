import logging
from datetime import datetime, timezone
from html import escape
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from aiogram import Bot, Dispatcher, F, types
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandStart

from api_client import GeoWarriorAPIError, GeoWarriorClient
from config import (
    API_TIMEOUT_SECONDS,
    BOT_TOKEN,
    CACHE_TTL_SECONDS,
    MMA_API_URL,
    MMA_BOT_API_TOKEN,
    STALE_CACHE_TTL_SECONDS,
    TIMEZONE,
)

logger = logging.getLogger(__name__)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
api = GeoWarriorClient(
    base_url=MMA_API_URL,
    token=MMA_BOT_API_TOKEN,
    cache_ttl=CACHE_TTL_SECONDS,
    stale_ttl=STALE_CACHE_TTL_SECONDS,
    timeout_seconds=API_TIMEOUT_SECONDS,
)

try:
    DISPLAY_TZ = ZoneInfo(TIMEZONE)
except ZoneInfoNotFoundError:
    logger.warning("Unknown timezone %s; falling back to UTC", TIMEZONE)
    DISPLAY_TZ = timezone.utc


def menu() -> types.InlineKeyboardMarkup:
    return types.InlineKeyboardMarkup(inline_keyboard=[
        [types.InlineKeyboardButton(text="📅 Upcoming & live", callback_data="events:upcoming")],
        [types.InlineKeyboardButton(text="🥊 Fight matchups", callback_data="fights")],
        [types.InlineKeyboardButton(text="📜 Completed events", callback_data="events:past")],
        [types.InlineKeyboardButton(text="🧠 Analysis status", callback_data="analysis")],
        [types.InlineKeyboardButton(text="🔄 Refresh data", callback_data="refresh")],
        [types.InlineKeyboardButton(text="👤 Profile", callback_data="profile")],
    ])


def clean(value: Any, limit: int = 120) -> str:
    if value is None:
        return ""
    text = " ".join(str(value).split())
    return escape(text[:limit])


def localized(value: Any, default: str = "Unknown") -> str:
    """Read a translated JSON object, preferring English then Georgian/Russian."""
    if isinstance(value, dict):
        return str(value.get("en") or value.get("ka") or value.get("ru") or default)
    return str(value) if value not in (None, "") else default


def parse_date(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed
    except (TypeError, ValueError):
        return None


def display_date(value: Any) -> str:
    parsed = parse_date(value)
    if parsed is None:
        return "Date TBA"
    return parsed.astimezone(DISPLAY_TZ).strftime("%d %b %Y, %H:%M") + " (Tbilisi)"


def event_status(event: dict[str, Any]) -> str:
    return str(event.get("status") or "").strip().lower()


def is_upcoming_or_live(event: dict[str, Any]) -> bool:
    status = event_status(event)
    if status in {"live", "in_progress", "ongoing"}:
        return True
    if status in {
        "completed", "complete", "finished",
        "cancelled", "canceled", "postponed",
    }:
        return False
    starts = parse_date(event.get("starts_at"))
    return starts is None or starts >= datetime.now(timezone.utc)


def is_completed(event: dict[str, Any]) -> bool:
    status = event_status(event)
    if status in {"live", "in_progress", "ongoing", "cancelled", "canceled", "postponed"}:
        return False
    if status in {"completed", "complete", "finished"}:
        return True
    starts = parse_date(event.get("starts_at"))
    return starts is not None and starts < datetime.now(timezone.utc)


def event_title(event: dict[str, Any]) -> str:
    return clean(localized(event.get("name") or event.get("title") or event.get("slug")), 100)


def render_events(events: list[dict[str, Any]], past: bool = False) -> str:
    selected = [
        item for item in events
        if isinstance(item, dict)
        and (is_completed(item) if past else is_upcoming_or_live(item))
    ]

    selected.sort(
        key=lambda item: (
            0 if event_status(item) in {"live", "in_progress", "ongoing"} else 1,
            parse_date(item.get("starts_at")) or datetime.max.replace(tzinfo=timezone.utc),
        )
    )

    if not selected:
        return "No completed events published yet." if past else "No upcoming events published yet."

    lines: list[str] = []
    for event in selected[:10]:
        status = event_status(event).upper()
        badge = "🔴 LIVE" if status in {"LIVE", "IN_PROGRESS", "ONGOING"} else status
        location = clean(event.get("location") or event.get("venue"), 90)
        line = f"• <b>{event_title(event)}</b>\n  {display_date(event.get('starts_at'))}"
        if badge:
            line += f"\n  {clean(badge, 24)}"
        if location:
            line += f"\n  📍 {location}"
        lines.append(line)

    return "\n\n".join(lines)


def render_bouts(bouts: list[dict[str, Any]]) -> str:
    # A bout may remain marked "scheduled" after its parent event has ended.
    # Respect both statuses so old cards are not presented as upcoming matchups.
    excluded_statuses = {
        "completed", "complete", "finished",
        "cancelled", "canceled", "postponed",
    }
    active = [
        bout for bout in bouts
        if isinstance(bout, dict)
        and event_status(bout) not in excluded_statuses
        and str(bout.get("event_status") or "").strip().lower() not in excluded_statuses
    ]
    active.sort(key=lambda bout: event_status(bout) not in {"live", "in_progress", "ongoing"})

    lines = []
    for bout in active[:12]:
        fighter_a = clean(localized(bout.get("fighter_a_name") or "Fighter A"), 70)
        fighter_b = clean(localized(bout.get("fighter_b_name") or "Fighter B"), 70)
        event = clean(localized(bout.get("event_name") or "MMA event"), 90)
        status = clean(bout.get("status") or "scheduled", 24)
        weight_value = bout.get("weight_class")
        weight = clean(
            localized(weight_value, default="") if isinstance(weight_value, dict) else weight_value,
            40,
        )
        detail = f"  {event} • {status}"
        if weight:
            detail += f" • {weight}"
        lines.append(f"• <b>{fighter_a} vs {fighter_b}</b>\n{detail}")

    return "\n\n".join(lines) if lines else "No fight matchups published yet."


async def load_data(force: bool = False) -> tuple[dict[str, Any], str, int]:
    return await api.get_data(force_refresh=force)


def cache_note(source: str, age: int) -> str:
    if source == "fresh":
        return "\n\n<i>Updated just now.</i>"
    if source == "cached":
        return f"\n\n<i>Cached data · {age}s old.</i>"
    return f"\n\n⚠️ <i>API unavailable · showing saved data ({age}s old).</i>"


async def show(
    callback: types.CallbackQuery,
    heading: str,
    body: str,
    source: str = "",
    age: int = 0,
) -> None:
    if not isinstance(callback.message, types.Message):
        return
    text = heading + "\n\n" + body + (cache_note(source, age) if source else "")
    # Telegram hard limit is 4096 chars. Keep a safety margin.
    if len(text) > 3900:
        text = text[:3850] + "\n\n<i>Output shortened.</i>"
    try:
        await callback.message.edit_text(
            text, reply_markup=menu(), parse_mode="HTML", disable_web_page_preview=True
        )
    except TelegramBadRequest as exc:
        if "message is not modified" not in str(exc).lower():
            raise


@dp.message(CommandStart())
async def start(message: types.Message) -> None:
    await message.answer(
        "🥊 <b>GeoWarrior MMA</b>\n\n"
        "Events, fight cards and sourced MMA information from GeoWarrior.\n"
        "Choose a section below.",
        reply_markup=menu(),
        parse_mode="HTML",
    )


@dp.message(Command("help"))
async def help_command(message: types.Message) -> None:
    await message.answer(
        "<b>Commands</b>\n/start — open menu\n/help — show commands\n"
        "/events — upcoming and live events\n/fights — published matchups",
        parse_mode="HTML",
    )


@dp.message(Command("events"))
async def events_command(message: types.Message) -> None:
    try:
        payload, source, age = await load_data()
        await message.answer(
            "📅 <b>Upcoming & live events</b>\n\n"
            + render_events(payload["events"])
            + cache_note(source, age),
            parse_mode="HTML",
        )
    except GeoWarriorAPIError:
        await message.answer("Fight data is temporarily unavailable. Please try again later.")


@dp.message(Command("fights"))
async def fights_command(message: types.Message) -> None:
    try:
        payload, source, age = await load_data()
        await message.answer(
            "🥊 <b>Fight matchups</b>\n\n"
            + render_bouts(payload["bouts"])
            + cache_note(source, age),
            parse_mode="HTML",
        )
    except GeoWarriorAPIError:
        await message.answer("Fight data is temporarily unavailable. Please try again later.")


@dp.callback_query(F.data == "events:upcoming")
async def upcoming(callback: types.CallbackQuery) -> None:
    await callback.answer()
    try:
        payload, source, age = await load_data()
        await show(callback, "📅 <b>Upcoming & live events</b>", render_events(payload["events"]), source, age)
    except GeoWarriorAPIError:
        await show(callback, "📅 <b>Upcoming & live events</b>", "Fight data is temporarily unavailable.")


@dp.callback_query(F.data == "events:past")
async def past(callback: types.CallbackQuery) -> None:
    await callback.answer()
    try:
        payload, source, age = await load_data()
        await show(callback, "📜 <b>Completed events</b>", render_events(payload["events"], past=True), source, age)
    except GeoWarriorAPIError:
        await show(callback, "📜 <b>Completed events</b>", "Fight history is temporarily unavailable.")


@dp.callback_query(F.data == "fights")
async def fights(callback: types.CallbackQuery) -> None:
    await callback.answer()
    try:
        payload, source, age = await load_data()
        await show(callback, "🥊 <b>Fight matchups</b>", render_bouts(payload["bouts"]), source, age)
    except GeoWarriorAPIError:
        await show(callback, "🥊 <b>Fight matchups</b>", "Fight data is temporarily unavailable.")


@dp.callback_query(F.data == "refresh")
async def refresh(callback: types.CallbackQuery) -> None:
    await callback.answer("Refreshing GeoWarrior data…")
    try:
        payload, source, age = await load_data(force=True)
        await show(callback, "🔄 <b>Data refreshed</b>", render_events(payload["events"]), source, age)
    except GeoWarriorAPIError:
        await show(callback, "⚠️ <b>Refresh failed</b>", "GeoWarrior API is unavailable and no usable cache exists.")


@dp.callback_query(F.data == "analysis")
async def analysis(callback: types.CallbackQuery) -> None:
    await callback.answer()
    await show(
        callback,
        "🧠 <b>Analysis tools</b>",
        "No validated prediction model is connected yet.\n\n"
        "The bot will not invent win probabilities. Next planned features: "
        "fighter form, sourced records, and bookmaker odds comparison.",
    )


@dp.callback_query(F.data == "profile")
async def profile(callback: types.CallbackQuery) -> None:
    await callback.answer()
    user = callback.from_user
    username = f"@{clean(user.username, 50)}" if user.username else "Not set"
    await show(
        callback,
        "👤 <b>Telegram profile</b>",
        f"ID: <code>{user.id}</code>\nUsername: {username}\n\n"
        "This version does not save personal profile data.",
    )
