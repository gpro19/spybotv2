"""Akses MongoDB: leaderboard pemain dan registri grup (untuk broadcast).

Jika database tidak tersedia, bot tetap berjalan; fitur yang butuh database
menjadi nonaktif dan error hanya dicatat di log.
"""
import logging
from datetime import datetime, timezone
from typing import List, Optional

from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.errors import DuplicateKeyError, PyMongoError

import config

log = logging.getLogger(__name__)

_players = None
_groups = None


def _now() -> datetime:
    return datetime.now(timezone.utc)


def init() -> bool:
    global _players, _groups
    if not config.MONGODB_URI:
        log.warning("MONGODB_URI kosong: leaderboard dan broadcast dinonaktifkan.")
        return False
    try:
        client = MongoClient(config.MONGODB_URI, serverSelectionTimeoutMS=5000)
        client.admin.command("ping")
        database = client[config.MONGODB_DB]
        _players = database["leaderboard"]
        _groups = database["groups"]
    except PyMongoError as exc:
        log.error("Koneksi MongoDB gagal: %s", exc)
        _players = _groups = None
        return False

    for collection, keys, unique in (
        (_players, [("user_id", ASCENDING)], True),
        (_players, [("total_points", DESCENDING)], False),
        (_groups, [("chat_id", ASCENDING)], True),
        (_groups, [("active", ASCENDING)], False),
    ):
        try:
            collection.create_index(keys, unique=unique)
        except PyMongoError as exc:
            log.warning("Gagal membuat index %s: %s", keys, exc)
    log.info("MongoDB terhubung.")
    return True


def enabled() -> bool:
    return _players is not None and _groups is not None


# --------------------------------------------------------------------------
# Pemain
# --------------------------------------------------------------------------
def add_result(user_id: int, name: str, points: int, won: bool, role: str) -> bool:
    """Catat hasil satu game untuk satu pemain (atomik)."""
    if _players is None:
        return False
    inc = {
        "total_points": points,
        "games_played": 1,
        "games_won" if won else "games_lost": 1,
        f"{role}_games": 1,
    }
    if won:
        inc[f"{role}_wins"] = 1
    try:
        _players.update_one(
            {"user_id": user_id},
            {"$set": {"username": name, "last_updated": _now()}, "$inc": inc},
            upsert=True,
        )
        return True
    except PyMongoError as exc:
        log.error("Gagal menyimpan hasil %s: %s", user_id, exc)
        return False


def _win_rate(doc: dict) -> float:
    played = doc.get("games_played", 0)
    return round(doc.get("games_won", 0) / played * 100, 1) if played else 0.0


def top_players(limit: int = 10) -> List[dict]:
    if _players is None:
        return []
    try:
        rows = list(_players.find({}).sort("total_points", DESCENDING).limit(limit))
    except PyMongoError as exc:
        log.error("Gagal membaca leaderboard: %s", exc)
        return []
    for row in rows:
        row["win_rate"] = _win_rate(row)
    return rows


def player_stats(user_id: int) -> Optional[dict]:
    if _players is None:
        return None
    try:
        doc = _players.find_one({"user_id": user_id})
        if not doc:
            return None
        doc["win_rate"] = _win_rate(doc)
        doc["rank"] = (
            _players.count_documents({"total_points": {"$gt": doc.get("total_points", 0)}}) + 1
        )
        return doc
    except PyMongoError as exc:
        log.error("Gagal membaca statistik %s: %s", user_id, exc)
        return None


# --------------------------------------------------------------------------
# Grup
# --------------------------------------------------------------------------
def register_group(chat_id: int, title: Optional[str], chat_type: str = "supergroup") -> None:
    """Catat grup, atau aktifkan kembali jika sebelumnya nonaktif."""
    if _groups is None:
        return
    update = {
        "$set": {"active": True, "last_seen": _now(), "type": chat_type},
        "$setOnInsert": {"added_at": _now()},
        "$unset": {"inactive_reason": ""},
    }
    if title:
        update["$set"]["title"] = title
    try:
        _groups.update_one({"chat_id": chat_id}, update, upsert=True)
    except PyMongoError as exc:
        log.error("Gagal mencatat grup %s: %s", chat_id, exc)


def deactivate_group(chat_id: int, reason: str = "") -> None:
    if _groups is None:
        return
    try:
        _groups.update_one(
            {"chat_id": chat_id},
            {"$set": {"active": False, "inactive_reason": reason, "last_seen": _now()}},
        )
    except PyMongoError as exc:
        log.error("Gagal menonaktifkan grup %s: %s", chat_id, exc)


def migrate_group(old_id: int, new_id: int) -> None:
    """Grup berubah menjadi supergroup dan mendapat chat_id baru."""
    if _groups is None or old_id == new_id:
        return
    try:
        _groups.update_one({"chat_id": old_id}, {"$set": {"chat_id": new_id, "active": True}})
    except DuplicateKeyError:
        _groups.delete_one({"chat_id": old_id})
    except PyMongoError as exc:
        log.error("Gagal migrasi grup %s -> %s: %s", old_id, new_id, exc)


def count_game(chat_id: int) -> None:
    if _groups is None:
        return
    try:
        _groups.update_one({"chat_id": chat_id}, {"$inc": {"games_played": 1}})
    except PyMongoError:
        pass


def active_groups() -> List[dict]:
    if _groups is None:
        return []
    try:
        return list(_groups.find({"active": True}))
    except PyMongoError as exc:
        log.error("Gagal membaca daftar grup: %s", exc)
        return []


def group_counts() -> dict:
    if _groups is None:
        return {"active": 0, "inactive": 0}
    try:
        return {
            "active": _groups.count_documents({"active": True}),
            "inactive": _groups.count_documents({"active": False}),
        }
    except PyMongoError:
        return {"active": 0, "inactive": 0}
