import asyncio
import logging
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from config import BOT_TOKEN
from database import supabase

# Initialize logger for proper error tracking
logger = logging.getLogger(__name__)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

def get_main_menu():
    kb = [
        [types.InlineKeyboardButton(text="📅 Upcoming Events & Forecasts", callback_data="upcoming_events")],
        [types.InlineKeyboardButton(text="🧠 AI Live Analysis (3 Scenarios)", callback_data="ai_scenarios")],
        [types.InlineKeyboardButton(text="📜 Past Fights History", callback_data="past_events")],
        [types.InlineKeyboardButton(text="👤 Profile & Statistics", callback_data="profile")]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)

@dp.message(Command("start"))
async def start_cmd(message: types.Message):
    user_data = {"id": message.from_user.id, "username": message.from_user.username}
    try:
        supabase.table("users").upsert(user_data).execute()
    except Exception as e:
        logger.error(f"Database error on /start: {e}")
    await message.answer("🥊 **MMA Intelligence Bot**\n\nSelect a section:", reply_markup=get_main_menu(), parse_mode="Markdown")

@dp.callback_query(F.data == "upcoming_events")
async def show_upcoming(callback: types.CallbackQuery):
    try:
        response = supabase.table("events").select("*").eq("status", "scheduled").execute()
        events = response.data
        if not events:
            await callback.message.edit_text("📅 No upcoming events found.", reply_markup=get_main_menu())
            return
        text = "📅 **Upcoming Events:**\n\n"
        for e in events:
            text += f"🔹 **{e.get('name')}** - {e.get('event_date')}\n"
        await callback.message.edit_text(text, reply_markup=get_main_menu(), parse_mode="Markdown")
    except Exception as e:
        logger.error(f"Error fetching upcoming events: {e}")
        await callback.message.edit_text("Error fetching data.", reply_markup=get_main_menu())

@dp.callback_query(F.data == "ai_scenarios")
async def ai_scenarios_menu(callback: types.CallbackQuery):
    kb = [
        [types.InlineKeyboardButton(text="⚡ Scenario 1: Knockout (KO/TKO)", callback_data="scen_1")],
        [types.InlineKeyboardButton(text="🥋 Scenario 2: Submission", callback_data="scen_2")],
        [types.InlineKeyboardButton(text="⚖️ Scenario 3: Decision (DEC)", callback_data="scen_3")],
        [types.InlineKeyboardButton(text="⬅️ Back to Menu", callback_data="back_home")]
    ]
    await callback.message.edit_text("🧠 **AI Live Agent: 3 Scenarios**\n\nSelect a scenario:", reply_markup=types.InlineKeyboardMarkup(inline_keyboard=kb), parse_mode="Markdown")

@dp.callback_query(F.data.startswith("scen_"))
async def handle_scenario(callback: types.CallbackQuery):
    scen_id = callback.data.split("_")[1]
    if scen_id == "1":
        analysis = "⚡ **Scenario 1: Knockout**\nProbability: **65%**."
    elif scen_id == "2":
        analysis = "🥋 **Scenario 2: Submission**\nProbability: **40%**."
    else:
        analysis = "⚖️ **Scenario 3: Decision**\nProbability: **75%**."
    kb = [[types.InlineKeyboardButton(text="⬅️ Back", callback_data="ai_scenarios")]]
    await callback.message.edit_text(analysis, reply_markup=types.InlineKeyboardMarkup(inline_keyboard=kb), parse_mode="Markdown")

@dp.callback_query(F.data == "past_events")
async def show_past(callback: types.CallbackQuery):
    try:
        response = supabase.table("events").select("*").eq("status", "completed").execute()
        events = response.data
        if not events:
            await callback.message.edit_text("📜 History is empty.", reply_markup=get_main_menu())
            return
        text = "📜 **Past Fights:**\n\n"
        for e in events:
            text += f"🏆 **{e.get('name')}** - Winner: {e.get('winner_name', 'N/A')}\n"
        await callback.message.edit_text(text, reply_markup=get_main_menu(), parse_mode="Markdown")
    except Exception as e:
        logger.error(f"Error fetching past events: {e}")
        await callback.message.edit_text("Error.", reply_markup=get_main_menu())

@dp.callback_query(F.data == "profile")
async def profile_menu(callback: types.CallbackQuery):
    kb = [[types.InlineKeyboardButton(text="⬅️ Back", callback_data="back_home")]]
    await callback.message.edit_text(f"👤 **Cabinet**\n🆔 ID: `{callback.from_user.id}`", reply_markup=types.InlineKeyboardMarkup(inline_keyboard=kb), parse_mode="Markdown")

@dp.callback_query(F.data == "back_home")
async def back_home(callback: types.CallbackQuery):
    await callback.message.edit_text("🥊 **MMA Intelligence Bot**\n\nSelect menu:", reply_markup=get_main_menu(), parse_mode="Markdown")

async def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
    logger.info("Starting MMA Intelligence Bot...")
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
