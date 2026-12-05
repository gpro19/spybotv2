"""Logika permainan Who's The Spy.

Aturan konkurensi
-----------------
* Setiap grup punya satu objek `Game` dengan `RLock` sendiri.
* Handler Telegram dan job timer berjalan di thread berbeda, jadi semua
  perubahan state dilakukan sambil memegang `game.lock`.
* Urutan lock selalu `game.lock` lalu `REG_LOCK`, tidak pernah sebaliknya.
* Setiap fase punya `phase_id`. Job timer membawa `phase_id` saat dibuat dan
  diabaikan jika fase sudah berganti, sehingga timer usang tidak bisa
  mengganggu permainan berikutnya.
"""
import logging
import math
import random
import re
import secrets
import threading
import time
from collections import Counter
from html import escape
from typing import Dict, List, Optional, Tuple

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ParseMode
from telegram.error import BadRequest, NetworkError, RetryAfter, TelegramError

import config
import db
import ui
import words

log = logging.getLogger(__name__)

GAMES: Dict[int, "Game"] = {}
USER_GAME: Dict[int, int] = {}
JOIN_TOKENS: Dict[str, int] = {}
REG_LOCK = threading.RLock()

STATE_LABEL = {
    "lobby": "Pendaftaran",
    "starting": "Memulai",
    "describe": "Deskripsi",
    "discuss": "Diskusi",
    "vote": "Voting",
    "between": "Pergantian ronde",
}


class Player:
    __slots__ = ("id", "name", "role", "alive", "afk", "kicked")

    def __init__(self, uid: int, name: str):
        self.id = uid
        self.name = name
        self.role: Optional[str] = None
        self.alive = True
        self.afk = 0
        self.kicked = False


class Game:
    def __init__(self, chat_id: int, starter_id: int, title: str):
        self.chat_id = chat_id
        self.starter_id = starter_id
        self.title = title
        self.lock = threading.RLock()
        self.token = secrets.token_urlsafe(8)
        self.state = "lobby"
        self.players: List[Player] = []
        self.phase_id = 0
        self.jobs: list = []
        self.round = 0
        self.word: Optional[dict] = None
        self.descriptions: Dict[int, str] = {}
        self.votes: Dict[int, int] = {}
        self.candidate_ids: List[int] = []
        self.voter_ids: set = set()
        self.is_revote = False
        self.lobby_msg: Optional[int] = None
        self.status_msg: Optional[int] = None
        self.vote_msg: Optional[int] = None
        self.temp_msgs: List[int] = []
        self.lobby_markup = None
        self.describe_markup = None
        self.vote_markup = None


# --------------------------------------------------------------------------
# Pembungkus Telegram
# --------------------------------------------------------------------------
def call(fn, *args, **kwargs):
    """Panggil API Telegram dengan retry. Mengembalikan None jika gagal."""
    for attempt in range(3):
        try:
            return fn(*args, **kwargs)
        except RetryAfter as exc:
            time.sleep(min(exc.retry_after + 1, 15))
        except BadRequest as exc:  # harus sebelum NetworkError (subclass-nya)
            log.warning("BadRequest: %s", exc)
            return None
        except NetworkError as exc:
            log.warning("Network error (percobaan %s): %s", attempt + 1, exc)
            time.sleep(1 + attempt)
        except TelegramError as exc:
            log.warning("Telegram error: %s", exc)
            return None
    return None


def send(context, chat_id, text, markup=None):
    return call(
        context.bot.send_message,
        chat_id=chat_id,
        text=text,
        parse_mode=ParseMode.HTML,
        reply_markup=markup,
        disable_web_page_preview=True,
    )


def edit(context, chat_id, message_id, text, markup=None):
    if not message_id:
        return None
    return call(
        context.bot.edit_message_text,
        chat_id=chat_id,
        message_id=message_id,
        text=text,
        parse_mode=ParseMode.HTML,
        reply_markup=markup,
        disable_web_page_preview=True,
    )


def delete(context, chat_id, message_id):
    if message_id:
        call(context.bot.delete_message, chat_id=chat_id, message_id=message_id)


def strip_buttons(context, chat_id, message_id):
    if message_id:
        call(context.bot.edit_message_reply_markup, chat_id=chat_id, message_id=message_id, reply_markup=None)


# --------------------------------------------------------------------------
# Utilitas state
# --------------------------------------------------------------------------
def _alive(g: Game) -> List[Player]:
    return [p for p in g.players if p.alive]


def _find(g: Game, uid: int) -> Optional[Player]:
    return next((p for p in g.players if p.id == uid), None)


def _counts(g: Game) -> Tuple[int, int]:
    spies = sum(1 for p in g.players if p.alive and p.role == "spy")
    wargas = sum(1 for p in g.players if p.alive and p.role == "warga")
    return spies, wargas


def _new_phase(g: Game) -> None:
    g.phase_id += 1
    for job in g.jobs:
        try:
            job.schedule_removal()
        except Exception:  # job sudah selesai
            pass
    g.jobs = []


def _release_user(g: Game, uid: int) -> None:
    with REG_LOCK:
        if USER_GAME.get(uid) == g.chat_id:
            del USER_GAME[uid]


def remove_game(g: Game) -> None:
    _new_phase(g)
    g.state = "over"
    with REG_LOCK:
        if GAMES.get(g.chat_id) is g:
            del GAMES[g.chat_id]
        JOIN_TOKENS.pop(g.token, None)
        for p in g.players:
            if USER_GAME.get(p.id) == g.chat_id:
                del USER_GAME[p.id]


def _schedule(context, g: Game, delay: float, fn) -> None:
    job = context.job_queue.run_once(_job_runner, delay, context=(g.chat_id, g.phase_id, fn))
    g.jobs.append(job)


def _job_runner(context) -> None:
    chat_id, phase_id, fn = context.job.context
    g = GAMES.get(chat_id)
    if g is None:
        return
    with g.lock:
        if GAMES.get(chat_id) is not g or g.phase_id != phase_id or g.state == "over":
            return
        try:
            fn(context, g)
        except Exception:
            log.exception("Error pada fase %s di chat %s", fn.__name__, chat_id)
            send(context, chat_id, "<b>Terjadi kesalahan.</b> Permainan dihentikan. Mulai lagi dengan /game.")
            remove_game(g)


def _join_markup(context, g: Game) -> InlineKeyboardMarkup:
    url = f"https://t.me/{context.bot.username}?start=join_{g.token}"
    return InlineKeyboardMarkup([[InlineKeyboardButton("Gabung Permainan", url=url)]])


def is_group_admin(context, chat_id: int, user_id: int) -> bool:
    member = call(context.bot.get_chat_member, chat_id=chat_id, user_id=user_id)
    return bool(member and member.status in ("administrator", "creator"))


def can_manage(context, g: Game, user_id: int) -> bool:
    if user_id == g.starter_id or user_id in config.OWNER_IDS:
        return True
    return is_group_admin(context, g.chat_id, user_id)


# --------------------------------------------------------------------------
# Pendaftaran
# --------------------------------------------------------------------------
def open_lobby(context, chat_id: int, title: str, user_id: int) -> str:
    """Return: 'ok', 'lobby', 'running', atau 'error'."""
    with REG_LOCK:
        existing = GAMES.get(chat_id)
        if existing is not None:
            return "lobby" if existing.state == "lobby" else "running"
        g = Game(chat_id, user_id, title)
        GAMES[chat_id] = g
        JOIN_TOKENS[g.token] = chat_id

    with g.lock:
        g.lobby_markup = _join_markup(context, g)
        msg = send(context, chat_id, ui.lobby([]), g.lobby_markup)
        if msg is None:
            remove_game(g)
            return "error"
        g.lobby_msg = msg.message_id
        warn_at = max(config.JOIN_SECONDS - 15, 1)
        _schedule(context, g, warn_at, _lobby_warning)
        _schedule(context, g, config.JOIN_SECONDS, _lobby_end)
    return "ok"


def _lobby_warning(context, g: Game) -> None:
    if g.state != "lobby":
        return
    msg = send(context, g.chat_id, ui.join_warning(15))
    if msg:
        g.temp_msgs.append(msg.message_id)


def _lobby_end(context, g: Game) -> None:
    if g.state != "lobby":
        return
    for mid in g.temp_msgs:
        delete(context, g.chat_id, mid)
    g.temp_msgs = []
    names = [p.name for p in g.players]
    edit(context, g.chat_id, g.lobby_msg, ui.lobby(names, note="Pendaftaran ditutup."), None)
    if len(g.players) < config.MIN_PLAYERS:
        send(context, g.chat_id, ui.lobby_cancelled(len(g.players)))
        remove_game(g)
        return
    _start_game(context, g)


_JOIN_INVALID = "Link bergabung tidak valid atau pendaftaran sudah ditutup."


def join(context, user, token: str) -> str:
    """Proses permintaan bergabung dari deep link. Mengembalikan teks balasan (HTML)."""
    with REG_LOCK:
        chat_id = JOIN_TOKENS.get(token)
        g = GAMES.get(chat_id) if chat_id is not None else None
    if g is None:
        return _JOIN_INVALID

    with g.lock:
        if GAMES.get(g.chat_id) is not g or g.state != "lobby":
            return _JOIN_INVALID
        if _find(g, user.id):
            return "Kamu sudah terdaftar di permainan ini."
        with REG_LOCK:
            other = USER_GAME.get(user.id)
            if other is not None and other != g.chat_id and other in GAMES:
                return "Kamu sedang berada di permainan lain. Selesaikan dulu permainan itu."
        if len(g.players) >= config.MAX_PLAYERS:
            return f"Pemain sudah penuh ({config.MAX_PLAYERS}/{config.MAX_PLAYERS})."

        member = call(context.bot.get_chat_member, chat_id=g.chat_id, user_id=user.id)
        if member is None:
            return "Gagal memverifikasi keanggotaan grup. Coba tekan tombol Gabung lagi."
        is_member = member.status in ("member", "administrator", "creator") or (
            member.status == "restricted" and getattr(member, "is_member", False)
        )
        if not is_member:
            return "Kamu harus menjadi anggota grup ini untuk bergabung."

        g.players.append(Player(user.id, user.first_name or user.full_name or "Pemain"))
        with REG_LOCK:
            USER_GAME[user.id] = g.chat_id
        edit(context, g.chat_id, g.lobby_msg, ui.lobby([p.name for p in g.players]), g.lobby_markup)

        if len(g.players) >= config.MAX_PLAYERS:
            _new_phase(g)
            _schedule(context, g, 1.5, _lobby_end)

        return (
            f"Kamu terdaftar di <b>{escape(g.title)}</b>.\n"
            f"Pemain saat ini: {len(g.players)}/{config.MAX_PLAYERS}.\n\n"
            "Kembali ke grup dan tunggu permainan dimulai."
        )


def leave(context, user_id: int) -> str:
    with REG_LOCK:
        chat_id = USER_GAME.get(user_id)
        g = GAMES.get(chat_id) if chat_id is not None else None
    if g is None:
        return ui.NOT_IN_GAME
    with g.lock:
        if g.state != "lobby":
            return "Permainan sudah dimulai, kamu tidak bisa keluar sekarang."
        p = _find(g, user_id)
        if not p:
            return ui.NOT_IN_GAME
        g.players.remove(p)
        _release_user(g, user_id)
        edit(context, g.chat_id, g.lobby_msg, ui.lobby([x.name for x in g.players]), g.lobby_markup)
        return "Kamu keluar dari pendaftaran."


def force_start(context, g: Game) -> Optional[str]:
    """Mulai lebih awal. Mengembalikan teks error, atau None jika berhasil."""
    with g.lock:
        if GAMES.get(g.chat_id) is not g or g.state != "lobby":
            return ui.NO_LOBBY
        if len(g.players) < config.MIN_PLAYERS:
            return f"Pemain belum cukup ({len(g.players)}/{config.MIN_PLAYERS})."
        _new_phase(g)
        _schedule(context, g, 0.5, _lobby_end)
    return None


# --------------------------------------------------------------------------
# Mulai permainan
# --------------------------------------------------------------------------
def _start_game(context, g: Game) -> None:
    g.state = "starting"
    _new_phase(g)

    unreachable = [
        p for p in g.players
        if call(context.bot.send_chat_action, chat_id=p.id, action="typing") is not True
    ]
    if unreachable:
        send(context, g.chat_id, ui.cannot_reach(p.name for p in unreachable))
        remove_game(g)
        return

    n_spy = 2 if len(g.players) >= config.SPY_DOUBLE_FROM else 1
    order = random.sample(g.players, len(g.players))
    for i, p in enumerate(order):
        p.role = "spy" if i < n_spy else "warga"
    g.word = words.pick_word()

    failed = [p for p in g.players if not _send_word(context, g, p)]
    if failed:
        send(context, g.chat_id, ui.cannot_reach(p.name for p in failed))
        remove_game(g)
        return

    db.count_game(g.chat_id)
    spies, wargas = _counts(g)
    send(context, g.chat_id, ui.players_started(spies, wargas))
    _begin_round(context, g)


def _send_word(context, g: Game, p: Player) -> bool:
    msg = call(
        context.bot.send_message,
        chat_id=p.id,
        text=ui.role_dm(g.word[p.role]),
        parse_mode=ParseMode.HTML,
        api_kwargs={"protect_content": True},
    )
    return msg is not None


def word_for(user_id: int) -> Optional[str]:
    """Teks pesan kata rahasia untuk /kata, atau None jika tidak sedang bermain."""
    with REG_LOCK:
        chat_id = USER_GAME.get(user_id)
        g = GAMES.get(chat_id) if chat_id is not None else None
    if g is None:
        return None
    with g.lock:
        p = _find(g, user_id)
        if not p or not p.alive or g.word is None or p.role is None:
            return None
        return ui.role_dm(g.word[p.role])


# --------------------------------------------------------------------------
# Ronde dan fase deskripsi
# --------------------------------------------------------------------------
def _begin_round(context, g: Game) -> None:
    g.round += 1
    if g.round > config.MAX_ROUNDS:
        _finish(context, g, "spy", note="Batas ronde tercapai, Spy bertahan sampai akhir.")
        return

    g.state = "describe"
    _new_phase(g)
    g.descriptions = {}
    g.votes = {}
    spies, wargas = _counts(g)
    g.describe_markup = InlineKeyboardMarkup(
        [[InlineKeyboardButton("Buka chat bot", url=f"https://t.me/{context.bot.username}")]]
    )
    msg = send(
        context,
        g.chat_id,
        ui.describe_start(g.round, spies, wargas, 0, len(_alive(g))),
        g.describe_markup,
    )
    g.status_msg = msg.message_id if msg else None
    _schedule(context, g, config.DESCRIBE_SECONDS, _end_describe)


def _violates(text: str, forbidden: List[str]) -> bool:
    low = text.lower()
    for word in forbidden:
        if re.search(r"(?<!\w)" + re.escape(word.lower()) + r"(?!\w)", low):
            return True
    return False


def submit_description(context, user_id: int, text: str) -> str:
    """Dipanggil dari chat pribadi. Mengembalikan teks balasan (HTML)."""
    with REG_LOCK:
        chat_id = USER_GAME.get(user_id)
        g = GAMES.get(chat_id) if chat_id is not None else None
    if g is None:
        return ui.NOT_IN_GAME

    with g.lock:
        if GAMES.get(g.chat_id) is not g:
            return ui.NOT_IN_GAME
        p = _find(g, user_id)
        if p is None or not p.alive:
            return ui.DESC_ELIMINATED
        if g.state != "describe":
            return ui.DESC_NOT_PHASE

        text = " ".join(text.split())
        if not text:
            return ui.DESC_EMPTY
        if len(text) > config.MAX_DESC_LEN:
            return ui.desc_too_long()
        # Peringatan sengaja tidak menyebut kata yang terdeteksi,
        # agar tidak membocorkan kata pemain lain.
        if _violates(text, g.word["kelompok"]):
            return ui.DESC_FORBIDDEN

        is_new = user_id not in g.descriptions
        g.descriptions[user_id] = text
        alive = _alive(g)

        if is_new:
            spies, wargas = _counts(g)
            edit(
                context,
                g.chat_id,
                g.status_msg,
                ui.describe_start(g.round, spies, wargas, len(g.descriptions), len(alive)),
                g.describe_markup,
            )
        if all(a.id in g.descriptions for a in alive):
            _new_phase(g)
            _schedule(context, g, 1.5, _end_describe)
        return ui.DESC_SAVED


def _end_describe(context, g: Game) -> None:
    alive = _alive(g)
    entries = []
    for p in alive:
        text = g.descriptions.get(p.id)
        p.afk = 0 if text else p.afk + 1
        entries.append((p.name, text))

    strip_buttons(context, g.chat_id, g.status_msg)
    send(context, g.chat_id, ui.descriptions(g.round, entries))

    kicked = [p for p in alive if p.afk >= config.AFK_LIMIT]
    for p in kicked:
        p.alive = False
        p.kicked = True
        _release_user(g, p.id)
    if kicked:
        send(context, g.chat_id, ui.kicked(p.name for p in kicked))

    if _check_end(context, g):
        return

    if config.DISCUSS_SECONDS > 0:
        g.state = "discuss"
        _new_phase(g)
        send(context, g.chat_id, ui.discuss(config.DISCUSS_SECONDS))
        _schedule(context, g, config.DISCUSS_SECONDS, _start_vote)
    else:
        _begin_vote(context, g, None)


# --------------------------------------------------------------------------
# Voting
# --------------------------------------------------------------------------
def _start_vote(context, g: Game) -> None:
    _begin_vote(context, g, None)


def _begin_vote(context, g: Game, candidates: Optional[set]) -> None:
    g.state = "vote"
    _new_phase(g)
    g.votes = {}
    g.is_revote = bool(candidates)

    alive = _alive(g)
    if candidates:
        cands = [p for p in alive if p.id in candidates]
        voters = [p for p in alive if p.id not in candidates]
    else:
        cands, voters = alive, alive
    g.candidate_ids = [p.id for p in cands]
    g.voter_ids = {p.id for p in voters}

    g.vote_markup = InlineKeyboardMarkup(
        [[InlineKeyboardButton(p.name[:40], callback_data=f"vote_{p.id}")] for p in cands]
    )
    msg = send(context, g.chat_id, ui.vote_prompt(g.round, 0, len(voters), g.is_revote), g.vote_markup)
    g.vote_msg = msg.message_id if msg else None
    _schedule(context, g, config.VOTE_SECONDS, _end_vote)


def cast_vote(context, chat_id: int, voter_id: int, target_id: int) -> Tuple[str, bool]:
    """Return (teks untuk popup, tampilkan sebagai alert)."""
    g = GAMES.get(chat_id)
    if g is None:
        return "Permainan tidak ditemukan.", True
    with g.lock:
        if GAMES.get(chat_id) is not g or g.state != "vote":
            return "Voting sudah ditutup.", False
        if voter_id not in g.voter_ids:
            if g.is_revote and voter_id in g.candidate_ids:
                return "Kamu termasuk kandidat pada voting ulang ini, jadi tidak ikut memilih.", True
            return "Hanya pemain yang masih bermain yang bisa memilih.", True
        if target_id not in g.candidate_ids:
            return "Pemain itu bukan kandidat.", False
        if voter_id == target_id:
            return "Kamu tidak bisa memilih dirimu sendiri.", False

        is_new = voter_id not in g.votes
        g.votes[voter_id] = target_id
        target = _find(g, target_id)

        if is_new:
            edit(
                context,
                g.chat_id,
                g.vote_msg,
                ui.vote_prompt(g.round, len(g.votes), len(g.voter_ids), g.is_revote),
                g.vote_markup,
            )
        if len(g.votes) >= len(g.voter_ids):
            _new_phase(g)
            _schedule(context, g, 1.5, _end_vote)
        return f"Pilihanmu: {target.name}.", False


def _end_vote(context, g: Game) -> None:
    tally = Counter(g.votes.values())
    cast, eligible = len(g.votes), len(g.voter_ids)

    rows = sorted(
        ((_find(g, pid).name, tally.get(pid, 0)) for pid in g.candidate_ids),
        key=lambda r: -r[1],
    )
    edit(context, g.chat_id, g.vote_msg, ui.vote_result(rows, cast, eligible), None)

    quorum = math.ceil(eligible / 2)
    if cast < quorum:
        send(context, g.chat_id, ui.no_elimination("Kuorum suara tidak tercapai."))
        _next_round(context, g)
        return

    top = max(tally.values())
    tied = [pid for pid, count in tally.items() if count == top]

    if len(tied) > 1:
        send(context, g.chat_id, ui.tie(_find(g, pid).name for pid in tied))
        if g.is_revote:
            send(context, g.chat_id, ui.no_elimination("Hasil masih seri."))
            _next_round(context, g)
            return
        others = [p for p in _alive(g) if p.id not in tied]
        if not others:
            send(context, g.chat_id, ui.no_elimination("Semua pemain mendapat suara yang sama."))
            _next_round(context, g)
            return
        _begin_vote(context, g, set(tied))
        return

    target = _find(g, tied[0])
    target.alive = False
    _release_user(g, target.id)
    send(context, g.chat_id, ui.eliminated(target.name, target.role))
    if _check_end(context, g):
        return
    _next_round(context, g)


def _next_round(context, g: Game) -> None:
    g.state = "between"
    _new_phase(g)
    _schedule(context, g, 2, _begin_round)


# --------------------------------------------------------------------------
# Akhir permainan
# --------------------------------------------------------------------------
def _winner(g: Game) -> Optional[str]:
    spies, wargas = _counts(g)
    if spies == 0:
        return "warga"
    if spies >= wargas:
        return "spy"
    return None


def _check_end(context, g: Game) -> bool:
    winner = _winner(g)
    if winner is None:
        return False
    _finish(context, g, winner)
    return True


def _finish(context, g: Game, winner: str, note: Optional[str] = None) -> None:
    winners, losers, awards = [], [], []
    for p in g.players:
        if p.kicked:
            points, won = 0, False
            losers.append((p.name, p.role, 0))
        elif p.role == winner:
            points = config.POINTS_SPY_WIN if p.role == "spy" else config.POINTS_WARGA_WIN
            won = True
            winners.append((p.name, p.role, points))
        else:
            points = config.POINTS_LOSE_ALIVE if p.alive else config.POINTS_LOSE_OUT
            won = False
            losers.append((p.name, p.role, points))
        awards.append((p, points, won))

    markup = None
    if db.enabled():
        markup = InlineKeyboardMarkup([[InlineKeyboardButton("Lihat Leaderboard", callback_data="show_leaderboard")]])
    send(
        context,
        g.chat_id,
        ui.final(winner, winners, losers, g.word["warga"], g.word["spy"], note),
        markup,
    )

    players = list(awards)
    remove_game(g)
    for p, points, won in players:
        db.add_result(p.id, p.name, points, won, p.role)


def cancel_game(context, g: Game, by_name: str) -> None:
    with g.lock:
        if GAMES.get(g.chat_id) is not g:
            return
        if g.state == "lobby":
            strip_buttons(context, g.chat_id, g.lobby_msg)
            for mid in g.temp_msgs:
                delete(context, g.chat_id, mid)
        else:
            strip_buttons(context, g.chat_id, g.vote_msg)
            strip_buttons(context, g.chat_id, g.status_msg)
        send(context, g.chat_id, ui.cancelled(by_name))
        remove_game(g)


# --------------------------------------------------------------------------
# Informasi
# --------------------------------------------------------------------------
def status_text(g: Game) -> str:
    with g.lock:
        if g.state == "lobby":
            return ui.player_list([p.name for p in g.players]) if g.players else "Belum ada pemain."
        return ui.status(
            STATE_LABEL.get(g.state, g.state),
            g.round,
            [p.name for p in g.players if p.alive],
            [p.name for p in g.players if not p.alive],
        )


def player_names(g: Game) -> List[str]:
    with g.lock:
        return [p.name for p in g.players]
