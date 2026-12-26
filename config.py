import os
from urllib.parse import urlparse

from dotenv import load_dotenv

load_dotenv()


def required(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


BOT_TOKEN = required("BOT_TOKEN")
MMA_API_URL = required("MMA_API_URL").rstrip("/")
MMA_BOT_API_TOKEN = required("MMA_BOT_API_TOKEN")

parsed_url = urlparse(MMA_API_URL)
if parsed_url.scheme not in {"https", "http"} or not parsed_url.netloc:
    raise RuntimeError("MMA_API_URL must be a valid http(s) URL")

if parsed_url.scheme != "https" and parsed_url.hostname not in {
    "localhost", "127.0.0.1"
}:
    raise RuntimeError("MMA_API_URL must use HTTPS outside localhost")

CACHE_TTL_SECONDS = max(10, int(os.getenv("CACHE_TTL_SECONDS", "45")))
STALE_CACHE_TTL_SECONDS = max(
    CACHE_TTL_SECONDS, int(os.getenv("STALE_CACHE_TTL_SECONDS", "600"))
)
API_TIMEOUT_SECONDS = max(3, int(os.getenv("API_TIMEOUT_SECONDS", "12")))
TIMEZONE = os.getenv("BOT_TIMEZONE", "Asia/Tbilisi")
