"""Entry point Who's The Spy bot."""
import logging
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from telegram import BotCommand, BotCommandScopeChat
from telegram.ext import (
    CallbackQueryHandler,
    ChatMemberHandler,
    CommandHandler,
    Filters,
    MessageHandler,
    Updater,
)

import broadcast
import config
import db
import handlers as h

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
log = logging.getLogger("bot")

PUBLIC_COMMANDS = [
    BotCommand("game", "Buka pendaftaran permainan"),
    BotCommand("mulai", "Mulai lebih awal"),
    BotCommand("cancel", "Batalkan permainan"),
    BotCommand("player", "Daftar pemain"),
    BotCommand("status", "Kondisi permainan"),
    BotCommand("leave", "Keluar dari pendaftaran"),
    BotCommand("kata", "Lihat kata rahasiamu"),
    BotCommand("leaderboard", "Peringkat global"),
    BotCommand("stats", "Statistik pribadi"),
    BotCommand("help", "Panduan bermain"),
]
OWNER_COMMANDS = [
    BotCommand("broadcast", "Kirim pesan ke semua grup"),
    BotCommand("groups", "Daftar grup tercatat"),
]


class _Health(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        body = b"Who's The Spy bot aktif."
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):  # diamkan log per-request
        pass


def _start_health_server() -> None:
    server = HTTPServer(("0.0.0.0", config.PORT), _Health)
    threading.Thread(target=server.serve_forever, daemon=True, name="health").start()
    log.info("Health check aktif di port %s", config.PORT)


def _seed_allowed_groups(bot) -> None:
    """Catat grup dari ALLOWED_GROUP_IDS agar langsung masuk daftar broadcast."""
    for chat_id in config.ALLOWED_GROUP_IDS:
        try:
            chat = bot.get_chat(chat_id)
            db.register_group(chat_id, chat.title, chat.type)
        except Exception as exc:  # bot belum ada di grup itu, dll.
            log.warning("Lewati grup %s: %s", chat_id, exc)


def _set_commands(bot) -> None:
    try:
        bot.set_my_commands(PUBLIC_COMMANDS)
        for owner_id in config.OWNER_IDS:
            bot.set_my_commands(PUBLIC_COMMANDS + OWNER_COMMANDS, scope=BotCommandScopeChat(owner_id))
    except Exception as exc:
        log.warning("Gagal mengatur daftar perintah: %s", exc)


def main() -> None:
    config.validate()
    db.init()

    updater = Updater(config.BOT_TOKEN, use_context=True)
    dp = updater.dispatcher

    # Perintah umum
    dp.add_handler(CommandHandler("start", h.cmd_start))
    dp.add_handler(CommandHandler("help", h.cmd_help))

    # Permainan
    dp.add_handler(CommandHandler("game", h.cmd_game))
    dp.add_handler(CommandHandler("mulai", h.cmd_mulai))
    dp.add_handler(CommandHandler("cancel", h.cmd_cancel))
    dp.add_handler(CommandHandler("player", h.cmd_player))
    dp.add_handler(CommandHandler("status", h.cmd_status))
    dp.add_handler(CommandHandler("leave", h.cmd_leave))
    dp.add_handler(CommandHandler("kata", h.cmd_kata))
    dp.add_handler(CommandHandler("leaderboard", h.cmd_leaderboard))
    dp.add_handler(CommandHandler("stats", h.cmd_stats))

    # Khusus developer
    if config.OWNER_IDS:
        owner = Filters.user(user_id=list(config.OWNER_IDS)) & Filters.chat_type.private
        dp.add_handler(CommandHandler("broadcast", broadcast.cmd_broadcast, filters=owner))
        dp.add_handler(CommandHandler("groups", broadcast.cmd_groups, filters=owner))
        dp.add_handler(CallbackQueryHandler(broadcast.on_broadcast_button, pattern=r"^bc_(send|cancel)_"))
    else:
        log.warning("OWNER_IDS kosong: /broadcast dan /groups tidak aktif.")

    # Tombol
    dp.add_handler(CallbackQueryHandler(h.on_vote, pattern=r"^vote_\d+$"))
    dp.add_handler(CallbackQueryHandler(h.on_leaderboard_button, pattern=r"^show_leaderboard$"))
    dp.add_handler(CallbackQueryHandler(h.on_help_button, pattern=r"^show_help$"))

    # Deskripsi dari chat pribadi
    dp.add_handler(MessageHandler(Filters.text & ~Filters.command & Filters.chat_type.private, h.on_private_text))

    # Keanggotaan grup
    dp.add_handler(ChatMemberHandler(h.on_my_chat_member, ChatMemberHandler.MY_CHAT_MEMBER))
    dp.add_handler(MessageHandler(Filters.status_update.migrate, h.on_migrate))

    dp.add_error_handler(h.on_error)

    _start_health_server()
    _set_commands(updater.bot)
    _seed_allowed_groups(updater.bot)

    updater.start_polling(
        drop_pending_updates=True,
        allowed_updates=["message", "callback_query", "my_chat_member"],
    )
    log.info("Bot berjalan sebagai @%s", updater.bot.username)
    updater.idle()


if __name__ == "__main__":
    main()
