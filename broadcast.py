"""Broadcast dari developer ke semua grup aktif.

Alur:
1. Developer mengirim `/broadcast teks` di chat pribadi, atau membalas pesan
   apa pun dengan `/broadcast` (teks, foto, video, dll).
2. Bot menampilkan pratinjau persis seperti yang akan diterima grup, lalu
   meminta konfirmasi lewat tombol.
3. Setelah dikonfirmasi, pengiriman berjalan di thread terpisah dengan jeda
   antar pesan, menangani grup yang bot-nya dikeluarkan atau yang berpindah
   ke supergroup, lalu developer menerima laporan akhir.
"""
import logging
import secrets
import threading
import time
from typing import Dict

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ParseMode, Update
from telegram.error import BadRequest, ChatMigrated, RetryAfter, TelegramError, Unauthorized
from telegram.ext import CallbackContext

import config
import db
import ui
from game import call

log = logging.getLogger(__name__)

PENDING: Dict[str, dict] = {}
PENDING_TTL = 600  # detik
SEND_DELAY = 0.06  # jeda antar grup, jauh di bawah batas Telegram
_pending_lock = threading.Lock()


def _purge_expired() -> None:
    now = time.time()
    with _pending_lock:
        for key in [k for k, v in PENDING.items() if now - v["created"] > PENDING_TTL]:
            del PENDING[key]


def _html(update: Update, text: str, markup=None):
    return call(
        update.effective_message.reply_text,
        text,
        parse_mode=ParseMode.HTML,
        reply_markup=markup,
        disable_web_page_preview=True,
    )


# --------------------------------------------------------------------------
# /broadcast
# --------------------------------------------------------------------------
def cmd_broadcast(update: Update, context: CallbackContext) -> None:
    msg = update.effective_message
    owner_id = update.effective_user.id

    payload = None
    replied = msg.reply_to_message
    if replied is not None:
        payload = {"mode": "copy", "from_chat": replied.chat_id, "message_id": replied.message_id}
    else:
        parts = (msg.text_html or "").split(None, 1)
        body = parts[1].strip() if len(parts) > 1 else ""
        if body:
            payload = {"mode": "text", "html": body}

    if payload is None:
        _html(update, ui.BC_USAGE)
        return

    if not db.enabled():
        _html(update, ui.DB_OFF)
        return

    total = len(db.active_groups())
    if total == 0:
        _html(update, ui.BC_NO_GROUPS)
        return

    # Pratinjau: dikirim dengan cara yang sama seperti ke grup.
    if not _deliver(context.bot, owner_id, payload):
        _html(update, ui.BC_PREVIEW_FAIL)
        return

    key = secrets.token_urlsafe(6)
    _purge_expired()
    with _pending_lock:
        PENDING[key] = {"owner": owner_id, "payload": payload, "created": time.time()}

    markup = InlineKeyboardMarkup(
        [[
            InlineKeyboardButton(f"Kirim ke {total} grup", callback_data=f"bc_send_{key}"),
            InlineKeyboardButton("Batal", callback_data=f"bc_cancel_{key}"),
        ]]
    )
    _html(update, ui.bc_confirm(total), markup)


def on_broadcast_button(update: Update, context: CallbackContext) -> None:
    query = update.callback_query
    if query.from_user.id not in config.OWNER_IDS:
        query.answer("Tidak diizinkan.", show_alert=True)
        return

    try:
        _, action, key = query.data.split("_", 2)  # bc_send_<key> / bc_cancel_<key>
    except ValueError:
        query.answer()
        return
    _purge_expired()
    with _pending_lock:
        job = PENDING.pop(key, None)

    if job is None or job["owner"] != query.from_user.id:
        query.answer()
        call(query.edit_message_text, ui.BC_EXPIRED, parse_mode=ParseMode.HTML)
        return

    if action == "cancel":
        query.answer()
        call(query.edit_message_text, ui.BC_CANCELLED, parse_mode=ParseMode.HTML)
        return

    query.answer("Memulai pengiriman.")
    groups = db.active_groups()
    status = call(
        query.edit_message_text,
        ui.bc_progress(0, len(groups)),
        parse_mode=ParseMode.HTML,
    )
    thread = threading.Thread(
        target=_run_broadcast,
        args=(context.bot, query.from_user.id, job["payload"], groups, status),
        daemon=True,
        name="broadcast",
    )
    thread.start()


# --------------------------------------------------------------------------
# Pengiriman
# --------------------------------------------------------------------------
def _deliver(bot, chat_id: int, payload: dict) -> bool:
    """Kirim satu pesan broadcast. Melempar error Telegram agar bisa ditangani pemanggil."""
    try:
        _deliver_raw(bot, chat_id, payload)
        return True
    except TelegramError as exc:
        log.warning("Pengiriman ke %s gagal: %s", chat_id, exc)
        return False


def _deliver_raw(bot, chat_id: int, payload: dict) -> None:
    if payload["mode"] == "copy":
        bot.copy_message(
            chat_id=chat_id,
            from_chat_id=payload["from_chat"],
            message_id=payload["message_id"],
        )
    else:
        bot.send_message(
            chat_id=chat_id,
            text=payload["html"],
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=True,
        )


def _run_broadcast(bot, owner_id: int, payload: dict, groups: list, status_msg) -> None:
    started = time.time()
    total = len(groups)
    sent = failed = deactivated = 0
    failed_titles = []

    def label(group: dict) -> str:
        return str(group.get("title") or group["chat_id"])

    for index, group in enumerate(groups, 1):
        chat_id = group["chat_id"]
        retried = False
        while True:
            try:
                _deliver_raw(bot, chat_id, payload)
                sent += 1
                break
            except ChatMigrated as exc:
                db.migrate_group(chat_id, exc.new_chat_id)
                chat_id = exc.new_chat_id
                if retried:
                    failed += 1
                    failed_titles.append(label(group))
                    break
                retried = True
            except RetryAfter as exc:
                time.sleep(min(exc.retry_after + 1, 30))
                if retried:
                    failed += 1
                    failed_titles.append(label(group))
                    break
                retried = True
            except Unauthorized as exc:
                # Bot dikeluarkan atau diblokir.
                db.deactivate_group(chat_id, str(exc)[:120])
                deactivated += 1
                break
            except BadRequest as exc:
                if "chat not found" in str(exc).lower():
                    db.deactivate_group(chat_id, "chat not found")
                    deactivated += 1
                else:
                    failed += 1
                    failed_titles.append(label(group))
                    log.warning("Broadcast ke %s gagal: %s", chat_id, exc)
                break
            except TelegramError as exc:
                failed += 1
                failed_titles.append(label(group))
                log.warning("Broadcast ke %s gagal: %s", chat_id, exc)
                break

        if status_msg is not None and index % 25 == 0 and index < total:
            call(
                bot.edit_message_text,
                chat_id=owner_id,
                message_id=status_msg.message_id,
                text=ui.bc_progress(index, total),
                parse_mode=ParseMode.HTML,
            )
        time.sleep(SEND_DELAY)

    report = ui.bc_report(sent, failed, deactivated, total, time.time() - started, failed_titles)
    if status_msg is not None:
        edited = call(
            bot.edit_message_text,
            chat_id=owner_id,
            message_id=status_msg.message_id,
            text=report,
            parse_mode=ParseMode.HTML,
        )
        if edited is not None:
            return
    call(bot.send_message, chat_id=owner_id, text=report, parse_mode=ParseMode.HTML)


# --------------------------------------------------------------------------
# /groups
# --------------------------------------------------------------------------
def cmd_groups(update: Update, context: CallbackContext) -> None:
    if not db.enabled():
        _html(update, ui.DB_OFF)
        return
    counts = db.group_counts()
    rows = db.active_groups()
    _html(update, ui.groups_overview(counts["active"], counts["inactive"], rows))
