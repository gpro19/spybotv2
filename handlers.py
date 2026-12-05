"""Handler Telegram: perintah, tombol, dan event keanggotaan grup."""
import logging

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ParseMode, Update
from telegram.ext import CallbackContext

import config
import db
import game
import ui

log = logging.getLogger(__name__)

GROUP_TYPES = ("group", "supergroup")


# --------------------------------------------------------------------------
# Utilitas
# --------------------------------------------------------------------------
def _reply(update: Update, text: str, markup=None):
    return game.call(
        update.effective_message.reply_text,
        text,
        parse_mode=ParseMode.HTML,
        reply_markup=markup,
        disable_web_page_preview=True,
    )


def _is_group(update: Update) -> bool:
    return update.effective_chat.type in GROUP_TYPES


def _require_group(update: Update) -> bool:
    if not _is_group(update):
        _reply(update, ui.GROUP_ONLY)
        return False
    return True


def _require_private(update: Update) -> bool:
    if update.effective_chat.type != "private":
        _reply(update, ui.PRIVATE_ONLY)
        return False
    return True


def _group_allowed(update: Update) -> bool:
    if config.ALLOWED_GROUP_IDS and update.effective_chat.id not in config.ALLOWED_GROUP_IDS:
        _reply(update, ui.NOT_ALLOWED)
        return False
    return True


def _touch_group(update: Update) -> None:
    chat = update.effective_chat
    if chat.type in GROUP_TYPES:
        db.register_group(chat.id, chat.title, chat.type)


# --------------------------------------------------------------------------
# Umum
# --------------------------------------------------------------------------
def cmd_start(update: Update, context: CallbackContext) -> None:
    args = context.args or []
    if args and args[0].startswith("join_"):
        if update.effective_chat.type != "private":
            _reply(update, "Tekan tombol Gabung dari pesan pendaftaran di grup.")
            return
        _reply(update, game.join(context, update.effective_user, args[0][5:]))
        return

    _touch_group(update)
    if _is_group(update):
        _reply(update, "Ketik /game untuk membuka pendaftaran, atau /help untuk panduan.")
        return

    name = update.effective_user.first_name or "Pemain"
    markup = InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("Tambahkan ke Grup", url=f"https://t.me/{context.bot.username}?startgroup=true")],
            [InlineKeyboardButton("Cara Bermain", callback_data="show_help")],
            [
                InlineKeyboardButton("Support", url=config.SUPPORT_URL),
                InlineKeyboardButton("Developer", url=config.DEV_URL),
            ],
        ]
    )
    _reply(update, ui.start_text(name), markup)


def cmd_help(update: Update, context: CallbackContext) -> None:
    _touch_group(update)
    _reply(update, ui.help_text())


def on_help_button(update: Update, context: CallbackContext) -> None:
    query = update.callback_query
    query.answer()
    game.send(context, query.message.chat_id, ui.help_text())


# --------------------------------------------------------------------------
# Permainan (grup)
# --------------------------------------------------------------------------
def cmd_game(update: Update, context: CallbackContext) -> None:
    if not _require_group(update) or not _group_allowed(update):
        return
    _touch_group(update)
    chat, user = update.effective_chat, update.effective_user
    result = game.open_lobby(context, chat.id, chat.title or "grup ini", user.id)
    if result == "lobby":
        _reply(update, ui.LOBBY_ALREADY)
    elif result == "running":
        _reply(update, ui.GAME_RUNNING)
    elif result == "error":
        _reply(update, "Gagal membuka pendaftaran. Pastikan bot bisa mengirim pesan di grup ini.")


def cmd_mulai(update: Update, context: CallbackContext) -> None:
    if not _require_group(update):
        return
    g = game.GAMES.get(update.effective_chat.id)
    if g is None or g.state != "lobby":
        _reply(update, ui.NO_LOBBY)
        return
    if not game.can_manage(context, g, update.effective_user.id):
        _reply(update, ui.NOT_MANAGER)
        return
    error = game.force_start(context, g)
    if error:
        _reply(update, error)


def cmd_cancel(update: Update, context: CallbackContext) -> None:
    if not _require_group(update):
        return
    g = game.GAMES.get(update.effective_chat.id)
    if g is None:
        _reply(update, ui.NO_GAME)
        return
    user = update.effective_user
    if not game.can_manage(context, g, user.id):
        _reply(update, ui.NOT_MANAGER)
        return
    game.cancel_game(context, g, user.first_name or "admin")


def cmd_player(update: Update, context: CallbackContext) -> None:
    if not _require_group(update):
        return
    g = game.GAMES.get(update.effective_chat.id)
    if g is None:
        _reply(update, ui.NO_GAME)
        return
    names = game.player_names(g)
    _reply(update, ui.player_list(names) if names else "Belum ada pemain yang bergabung.")


def cmd_status(update: Update, context: CallbackContext) -> None:
    if not _require_group(update):
        return
    g = game.GAMES.get(update.effective_chat.id)
    if g is None:
        _reply(update, ui.NO_GAME)
        return
    _reply(update, game.status_text(g))


def cmd_leave(update: Update, context: CallbackContext) -> None:
    _reply(update, game.leave(context, update.effective_user.id))


# --------------------------------------------------------------------------
# Chat pribadi
# --------------------------------------------------------------------------
def cmd_kata(update: Update, context: CallbackContext) -> None:
    if not _require_private(update):
        return
    text = game.word_for(update.effective_user.id)
    if text is None:
        _reply(update, ui.NOT_IN_GAME)
        return
    game.call(
        update.effective_message.reply_text,
        text,
        parse_mode=ParseMode.HTML,
        api_kwargs={"protect_content": True},
    )


def on_private_text(update: Update, context: CallbackContext) -> None:
    text = update.effective_message.text or ""
    _reply(update, game.submit_description(context, update.effective_user.id, text))


# --------------------------------------------------------------------------
# Voting dan leaderboard
# --------------------------------------------------------------------------
def on_vote(update: Update, context: CallbackContext) -> None:
    query = update.callback_query
    try:
        target_id = int(query.data.split("_", 1)[1])
    except (ValueError, IndexError):
        query.answer()
        return
    text, alert = game.cast_vote(context, query.message.chat_id, query.from_user.id, target_id)
    game.call(query.answer, text=text, show_alert=alert)


def _send_leaderboard(context: CallbackContext, chat_id: int) -> None:
    rows = db.top_players(10)
    game.send(context, chat_id, ui.leaderboard(rows) if rows else ui.LEADERBOARD_EMPTY)


def cmd_leaderboard(update: Update, context: CallbackContext) -> None:
    _send_leaderboard(context, update.effective_chat.id)


def on_leaderboard_button(update: Update, context: CallbackContext) -> None:
    query = update.callback_query
    query.answer()
    _send_leaderboard(context, query.message.chat_id)


def cmd_stats(update: Update, context: CallbackContext) -> None:
    if not db.enabled():
        _reply(update, ui.DB_OFF)
        return
    stats = db.player_stats(update.effective_user.id)
    _reply(update, ui.stats(stats) if stats else ui.NO_STATS)


# --------------------------------------------------------------------------
# Event keanggotaan grup
# --------------------------------------------------------------------------
def on_my_chat_member(update: Update, context: CallbackContext) -> None:
    event = update.my_chat_member
    chat = event.chat
    if chat.type not in GROUP_TYPES:
        return
    status = event.new_chat_member.status
    if status in ("member", "administrator"):
        db.register_group(chat.id, chat.title, chat.type)
        if event.old_chat_member.status in ("left", "kicked"):
            game.send(context, chat.id, ui.group_welcome())
    elif status in ("left", "kicked"):
        db.deactivate_group(chat.id, status)
        g = game.GAMES.get(chat.id)
        if g is not None:
            with g.lock:
                game.remove_game(g)


def on_migrate(update: Update, context: CallbackContext) -> None:
    message = update.effective_message
    if message.migrate_to_chat_id:
        db.migrate_group(message.chat_id, message.migrate_to_chat_id)
        log.info("Grup %s pindah ke %s", message.chat_id, message.migrate_to_chat_id)


def on_error(update, context: CallbackContext) -> None:
    log.error("Error saat memproses update", exc_info=context.error)
