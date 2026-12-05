"""Konfigurasi bot.

Semua nilai sensitif (token, URI database) dibaca dari environment variable.
Untuk pengembangan lokal, buat file `.env` (lihat `.env.example`). File itu
tidak boleh di-commit.
"""
import os


def _load_dotenv(path: str = ".env") -> None:
    """Pemuat .env sederhana, tanpa dependensi tambahan."""
    if not os.path.isfile(path):
        return
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv()


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


def _env_ids(name: str) -> frozenset:
    ids = set()
    for part in os.environ.get(name, "").replace(";", ",").split(","):
        part = part.strip()
        if part:
            try:
                ids.add(int(part))
            except ValueError:
                pass
    return frozenset(ids)


# --- Rahasia (wajib lewat environment variable) -----------------------------
BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()
MONGODB_URI = os.environ.get("MONGODB_URI", "").strip()
MONGODB_DB = os.environ.get("MONGODB_DB", "spy_game_bot").strip()

# --- Akses ------------------------------------------------------------------
# ID Telegram developer yang boleh memakai /broadcast dan /groups.
OWNER_IDS = _env_ids("OWNER_IDS")
# Kosong = bot boleh dipakai di semua grup. Isi untuk membatasi ke grup tertentu.
ALLOWED_GROUP_IDS = _env_ids("ALLOWED_GROUP_IDS")

# --- Tautan -----------------------------------------------------------------
SUPPORT_URL = os.environ.get("SUPPORT_URL", "https://t.me/DutabotSupport")
DEV_URL = os.environ.get("DEV_URL", "https://t.me/MzCoder")

# --- Server health check ----------------------------------------------------
PORT = _env_int("PORT", 8000)

# --- Aturan permainan -------------------------------------------------------
MIN_PLAYERS = _env_int("MIN_PLAYERS", 4)
MAX_PLAYERS = _env_int("MAX_PLAYERS", 10)
SPY_DOUBLE_FROM = _env_int("SPY_DOUBLE_FROM", 7)  # jumlah pemain untuk 2 spy

JOIN_SECONDS = _env_int("JOIN_SECONDS", 50)
DESCRIBE_SECONDS = _env_int("DESCRIBE_SECONDS", 40)
DISCUSS_SECONDS = _env_int("DISCUSS_SECONDS", 30)
VOTE_SECONDS = _env_int("VOTE_SECONDS", 40)

MAX_DESC_LEN = _env_int("MAX_DESC_LEN", 100)
AFK_LIMIT = _env_int("AFK_LIMIT", 2)  # ronde berturut-turut tanpa deskripsi
MAX_ROUNDS = _env_int("MAX_ROUNDS", 8)

# --- Poin -------------------------------------------------------------------
POINTS_SPY_WIN = 25
POINTS_WARGA_WIN = 20
POINTS_LOSE_ALIVE = 5
POINTS_LOSE_OUT = 3


def validate() -> None:
    """Hentikan program dengan pesan jelas jika konfigurasi wajib hilang."""
    if not BOT_TOKEN:
        raise SystemExit(
            "BOT_TOKEN belum diatur. Isi lewat environment variable atau file .env."
        )
    if MIN_PLAYERS < 3 or MAX_PLAYERS < MIN_PLAYERS:
        raise SystemExit("MIN_PLAYERS/MAX_PLAYERS tidak valid.")
