from pathlib import Path
import os

from dotenv import load_dotenv

APP_DIR = Path.home() / ".suyziss-telegram"
APP_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
try:
    APP_DIR.chmod(0o700)
except OSError:
    pass

SESSION_PATH = APP_DIR / "account"

load_dotenv()


def credentials():
    api_id = os.getenv("TG_API_ID", "").strip()
    api_hash = os.getenv("TG_API_HASH", "").strip()
    phone = os.getenv("TG_PHONE", "").strip()

    if not api_id or not api_hash:
        raise RuntimeError(
            "TG_API_ID/TG_API_HASH не заданы. Создай .env по примеру .env.example."
        )

    try:
        return int(api_id), api_hash, phone
    except ValueError as exc:
        raise RuntimeError("TG_API_ID должен быть числом.") from exc
