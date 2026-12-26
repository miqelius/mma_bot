import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
MMA_API_URL = os.getenv("MMA_API_URL")
MMA_BOT_API_TOKEN = os.getenv("MMA_BOT_API_TOKEN")

missing = [name for name, value in {
    "BOT_TOKEN": BOT_TOKEN,
    "MMA_API_URL": MMA_API_URL,
    "MMA_BOT_API_TOKEN": MMA_BOT_API_TOKEN,
}.items() if not value]

if missing:
    raise ValueError("Missing required .env settings: " + ", ".join(missing))
