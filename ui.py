"""Semua teks yang dikirim bot. Parse mode: HTML.

Semua input pengguna (nama, deskripsi) di-escape di sini, sehingga karakter
seperti * _ [ < > tidak lagi merusak pesan.
"""
from html import escape as e
from typing import Iterable, List, Optional, Tuple

import config

LINE = "──────────────────"

ROLE_LABEL = {"spy": "Spy", "warga": "Warga"}

# --- Pesan singkat ----------------------------------------------------------
GROUP_ONLY = "Perintah ini hanya bisa dipakai di grup."
PRIVATE_ONLY = "Perintah ini hanya bisa dipakai di chat pribadi dengan bot."
NOT_ALLOWED = "Bot ini belum dibuka untuk grup ini."
LOBBY_ALREADY = "Pendaftaran sudah dibuka. Tekan tombol Gabung pada pesan pendaftaran."
GAME_RUNNING = "Permainan sedang berjalan. Tunggu sampai selesai."
NO_LOBBY = "Tidak ada pendaftaran yang sedang dibuka."
NO_GAME = "Tidak ada permainan yang sedang berjalan."
NOT_MANAGER = "Hanya admin grup atau pembuat permainan yang bisa melakukan ini."
NOT_IN_GAME = "Kamu tidak sedang berada di permainan mana pun."
LEADERBOARD_EMPTY = "Leaderboard belum tersedia atau belum ada data."
DB_OFF = "Fitur ini membutuhkan database dan sedang tidak aktif."


def start_text(name: str) -> str:
    return (
        "<b>Who's The Spy</b>\n"
        f"Halo, {e(name)}.\n\n"
        "Bot ini menjadi host permainan tebak spy di grup Telegram. "
        "Setiap pemain menerima kata rahasia lewat pesan pribadi. "
        "Sebagian kecil pemain mendapat kata yang berbeda, dan mereka tidak tahu itu.\n\n"
        "Tambahkan bot ke grup, lalu ketik /game untuk memulai."
    )


def help_text() -> str:
    return (
        "<b>Cara Bermain</b>\n"
        f"{LINE}\n"
        "<b>1. Bergabung</b>\n"
        "Ketik /game di grup, lalu tekan tombol Gabung dan buka chat bot.\n\n"
        "<b>2. Peran</b>\n"
        "Warga mendapat kata yang sama. Spy mendapat kata yang mirip tapi berbeda, "
        "dan tidak diberi tahu bahwa dirinya spy.\n\n"
        "<b>3. Tiap ronde</b>\n"
        f"Deskripsi: kirim petunjuk singkat tentang katamu ke chat bot ({config.DESCRIBE_SECONDS} detik).\n"
        f"Diskusi: bahas deskripsi semua pemain di grup ({config.DISCUSS_SECONDS} detik).\n"
        f"Voting: pilih siapa yang dicurigai ({config.VOTE_SECONDS} detik). "
        "Pilihan boleh diganti sebelum waktu habis.\n\n"
        "<b>4. Kemenangan</b>\n"
        "Warga menang jika semua spy tersingkir. "
        "Spy menang jika jumlahnya sama dengan atau melebihi warga yang tersisa.\n\n"
        f"{LINE}\n"
        "<b>Perintah</b>\n"
        "/game - buka pendaftaran\n"
        "/mulai - mulai lebih awal (admin atau pembuat)\n"
        "/cancel - batalkan permainan (admin atau pembuat)\n"
        "/player - daftar pemain\n"
        "/status - kondisi permainan saat ini\n"
        "/leave - keluar sebelum permainan dimulai\n"
        "/kata - lihat kembali kata rahasiamu (chat pribadi)\n"
        "/leaderboard - peringkat global\n"
        "/stats - statistik pribadi\n\n"
        f"{LINE}\n"
        "<b>Aturan</b>\n"
        f"Pemain: {config.MIN_PLAYERS} sampai {config.MAX_PLAYERS}. "
        f"Spy: 1 orang, atau 2 orang jika pemain {config.SPY_DOUBLE_FROM} ke atas.\n"
        f"Deskripsi maksimal {config.MAX_DESC_LEN} karakter dan tidak boleh memuat kata kunci.\n"
        f"Tidak mengirim deskripsi {config.AFK_LIMIT} ronde berturut-turut membuat pemain dikeluarkan.\n\n"
        "<b>Poin</b>\n"
        f"Tim spy menang: +{config.POINTS_SPY_WIN}\n"
        f"Tim warga menang: +{config.POINTS_WARGA_WIN}\n"
        f"Kalah, masih bertahan: +{config.POINTS_LOSE_ALIVE}\n"
        f"Kalah, tereliminasi: +{config.POINTS_LOSE_OUT}\n"
        "Pemain yang dikeluarkan karena tidak aktif tidak mendapat poin."
    )


# --- Pendaftaran ------------------------------------------------------------
def lobby(names: List[str], note: Optional[str] = None) -> str:
    rows = "\n".join(f"{i}. {e(n)}" for i, n in enumerate(names, 1)) or "<i>Belum ada pemain</i>"
    text = (
        "<b>PERMAINAN BARU</b>\n"
        f"{LINE}\n"
        f"Waktu pendaftaran: {config.JOIN_SECONDS} detik\n"
        f"Pemain: {len(names)}/{config.MAX_PLAYERS} (minimal {config.MIN_PLAYERS})\n\n"
        f"<b>Daftar pemain</b>\n{rows}\n"
    )
    if note:
        text += f"\n{LINE}\n{e(note)}"
    else:
        text += f"\n{LINE}\nTekan tombol di bawah untuk bergabung."
    return text


def join_warning(seconds: int) -> str:
    return f"Pendaftaran ditutup dalam <b>{seconds} detik</b>."


def lobby_cancelled(count: int) -> str:
    return (
        "<b>Pendaftaran ditutup</b>\n"
        f"Pemain terdaftar {count}, minimal {config.MIN_PLAYERS}. Permainan dibatalkan."
    )


def cannot_reach(names: Iterable[str]) -> str:
    joined = ", ".join(e(n) for n in names)
    return (
        "<b>Permainan dibatalkan</b>\n"
        f"Bot tidak dapat mengirim pesan pribadi ke: {joined}.\n"
        "Pastikan chat dengan bot tidak diblokir, lalu mulai lagi dengan /game."
    )


# --- Pesan pribadi ----------------------------------------------------------
def role_dm(word: str) -> str:
    return (
        "<b>Kata rahasiamu</b>\n"
        f"<blockquote>{e(word)}</blockquote>\n"
        "Deskripsikan kata ini tanpa menyebutkannya secara langsung. "
        "Kirim deskripsimu ke chat ini saat fase deskripsi dimulai.\n\n"
        "Ketik /kata untuk melihat kata ini lagi."
    )


DESC_SAVED = "Deskripsi tercatat. Kamu masih bisa mengirim ulang sebelum waktu habis."
DESC_NOT_PHASE = "Saat ini bukan fase deskripsi. Tunggu pengumuman di grup."
DESC_ELIMINATED = "Kamu sudah tidak berada dalam permainan."
DESC_EMPTY = "Deskripsi tidak boleh kosong."
DESC_FORBIDDEN = (
    "Deskripsimu memuat kata kunci. Tulis ulang tanpa menyebut kata rahasia "
    "atau kata yang sangat mirip dengannya."
)


def desc_too_long() -> str:
    return f"Deskripsi terlalu panjang. Maksimal {config.MAX_DESC_LEN} karakter."


# --- Fase permainan ---------------------------------------------------------
def players_started(spies: int, wargas: int) -> str:
    return (
        "<b>PERMAINAN DIMULAI</b>\n"
        f"{LINE}\n"
        "Kata rahasia sudah dikirim ke chat pribadi masing-masing pemain.\n"
        f"Komposisi: {spies} Spy, {wargas} Warga."
    )


def describe_start(round_no: int, spies: int, wargas: int, submitted: int, total: int) -> str:
    return (
        f"<b>RONDE {round_no}  |  DESKRIPSI</b>\n"
        f"{LINE}\n"
        f"Sisa pemain: {spies} Spy, {wargas} Warga\n\n"
        f"Kirim deskripsi singkat tentang katamu ke chat bot. "
        f"Waktu: {config.DESCRIBE_SECONDS} detik.\n\n"
        f"Terkirim: <b>{submitted}/{total}</b>"
    )


def descriptions(round_no: int, entries: List[Tuple[str, Optional[str]]]) -> str:
    blocks = []
    for name, text in entries:
        if text:
            blocks.append(f"<b>{e(name)}</b>\n<i>\u201c{e(text)}\u201d</i>")
        else:
            blocks.append(f"<b>{e(name)}</b>\n<i>tidak mengirim deskripsi</i>")
    body = "\n\n".join(blocks)
    return f"<b>DESKRIPSI RONDE {round_no}</b>\n{LINE}\n{body}\n{LINE}"


def kicked(names: Iterable[str]) -> str:
    joined = ", ".join(e(n) for n in names)
    return (
        f"<b>{joined}</b> dikeluarkan dari permainan karena tidak mengirim "
        f"deskripsi {config.AFK_LIMIT} ronde berturut-turut."
    )


def discuss(seconds: int) -> str:
    return (
        f"<b>DISKUSI</b>\nBahas deskripsi di atas. Voting dibuka dalam {seconds} detik."
    )


def vote_prompt(round_no: int, voted: int, total: int, revote: bool) -> str:
    title = "VOTING ULANG" if revote else f"RONDE {round_no}  |  VOTING"
    hint = (
        "Hasil sebelumnya seri. Pemain yang tidak seri memilih salah satu kandidat."
        if revote
        else "Pilih pemain yang kamu curigai sebagai Spy. Pilihan boleh diganti sebelum waktu habis."
    )
    return (
        f"<b>{title}</b>\n"
        f"{LINE}\n"
        f"{hint}\n"
        f"Waktu: {config.VOTE_SECONDS} detik\n\n"
        f"Sudah memilih: <b>{voted}/{total}</b>"
    )


def vote_result(tally: List[Tuple[str, int]], cast: int, eligible: int) -> str:
    if tally:
        rows = "\n".join(f"{e(n)}: {c} suara" for n, c in tally)
    else:
        rows = "<i>Tidak ada suara</i>"
    return (
        "<b>HASIL VOTING</b>\n"
        f"{LINE}\n{rows}\n{LINE}\n"
        f"Suara masuk: {cast} dari {eligible} pemilih"
    )


def tie(names: Iterable[str]) -> str:
    joined = ", ".join(e(n) for n in names)
    return f"Hasil seri antara <b>{joined}</b>."


def no_elimination(reason: str) -> str:
    return f"{e(reason)} Tidak ada yang tereliminasi."


def eliminated(name: str, role: str) -> str:
    return f"<b>{e(name)}</b> tereliminasi. Perannya: <b>{ROLE_LABEL[role]}</b>."


def final(
    winner: str,
    winners: List[Tuple[str, str, int]],
    losers: List[Tuple[str, str, int]],
    word_warga: str,
    word_spy: str,
    note: Optional[str] = None,
) -> str:
    def fmt(rows):
        return "\n".join(
            f"{e(n)}  ({ROLE_LABEL[r]})  +{p}" if p else f"{e(n)}  ({ROLE_LABEL[r]})"
            for n, r, p in rows
        ) or "-"

    head = f"Pemenang: <b>Tim {ROLE_LABEL[winner]}</b>"
    if note:
        head += f"\n{e(note)}"
    return (
        "<b>PERMAINAN SELESAI</b>\n"
        f"{LINE}\n{head}\n{LINE}\n"
        f"<b>Tim pemenang</b>\n{fmt(winners)}\n\n"
        f"<b>Lainnya</b>\n{fmt(losers)}\n"
        f"{LINE}\n"
        f"Kata Warga: <b>{e(word_warga)}</b>\n"
        f"Kata Spy: <b>{e(word_spy)}</b>"
    )


def cancelled(by: str) -> str:
    return f"<b>Permainan dibatalkan</b> oleh {e(by)}."


def status(state_label: str, round_no: int, alive: List[str], out: List[str]) -> str:
    alive_txt = ", ".join(e(n) for n in alive) or "-"
    out_txt = ", ".join(e(n) for n in out) or "-"
    return (
        "<b>STATUS PERMAINAN</b>\n"
        f"{LINE}\n"
        f"Fase: {e(state_label)}\n"
        f"Ronde: {round_no}\n"
        f"Masih bermain ({len(alive)}): {alive_txt}\n"
        f"Tereliminasi ({len(out)}): {out_txt}"
    )


def player_list(names: List[str]) -> str:
    rows = "\n".join(f"{i}. {e(n)}" for i, n in enumerate(names, 1))
    return f"<b>Daftar pemain ({len(names)})</b>\n{rows}"


# --- Leaderboard dan statistik ---------------------------------------------
def leaderboard(rows: List[dict]) -> str:
    lines = []
    for i, r in enumerate(rows, 1):
        lines.append(
            f"<b>{i}. {e(str(r.get('username', 'Pemain')))}</b>\n"
            f"     {r.get('total_points', 0)} poin  |  "
            f"{r.get('games_played', 0)} game  |  WR {r['win_rate']:.1f}%"
        )
    return "<b>LEADERBOARD GLOBAL</b>\n" + LINE + "\n" + "\n".join(lines) + f"\n{LINE}\nKetik /stats untuk statistik pribadimu."


def stats(s: dict) -> str:
    def role_line(role: str, label: str) -> str:
        games = s.get(f"{role}_games", 0)
        wins = s.get(f"{role}_wins", 0)
        rate = f"{wins / games * 100:.1f}%" if games else "-"
        return f"{label}: {wins}/{games} menang ({rate})"

    return (
        f"<b>STATISTIK {e(str(s.get('username', 'Pemain')).upper())}</b>\n"
        f"{LINE}\n"
        f"Peringkat: #{s['rank']}\n"
        f"Total poin: {s.get('total_points', 0)}\n"
        f"Game dimainkan: {s.get('games_played', 0)}\n"
        f"Menang: {s.get('games_won', 0)}  |  Kalah: {s.get('games_lost', 0)}\n"
        f"Win rate: {s['win_rate']:.1f}%\n"
        f"{LINE}\n"
        f"{role_line('spy', 'Sebagai Spy')}\n"
        f"{role_line('warga', 'Sebagai Warga')}"
    )


NO_STATS = "Kamu belum pernah bermain. Ketik /game di grup untuk mulai."


# --- Sambutan di grup -------------------------------------------------------
def group_welcome() -> str:
    return (
        "<b>Who's The Spy</b>\n"
        "Terima kasih sudah menambahkan bot ini.\n\n"
        "Ketik /game untuk membuka pendaftaran, atau /help untuk panduan. "
        "Agar pesan pendaftaran rapi, jadikan bot sebagai admin dengan izin menghapus pesan."
    )


# --- Broadcast --------------------------------------------------------------
BC_USAGE = (
    "<b>Broadcast ke grup</b>\n"
    f"{LINE}\n"
    "Kirim <code>/broadcast teks pesan</code>, atau balas pesan apa pun "
    "(teks, foto, video) dengan <code>/broadcast</code>.\n\n"
    "Format Telegram (tebal, miring, tautan) ikut terkirim. "
    "Kamu akan melihat pratinjau dan diminta konfirmasi sebelum pesan dikirim."
)
BC_NO_GROUPS = "Belum ada grup aktif yang tercatat. Broadcast dibatalkan."
BC_EXPIRED = "Broadcast ini sudah kedaluwarsa. Buat ulang dengan /broadcast."
BC_CANCELLED = "Broadcast dibatalkan."
BC_PREVIEW_FAIL = "Pratinjau gagal dikirim. Periksa format pesan lalu coba lagi."


def bc_confirm(count: int) -> str:
    return (
        "<b>Konfirmasi broadcast</b>\n"
        f"Pesan di atas akan dikirim ke <b>{count}</b> grup aktif. Lanjutkan?"
    )


def bc_progress(done: int, total: int) -> str:
    return f"<b>Mengirim broadcast</b>\nProgres: {done}/{total}"


def bc_report(sent: int, failed: int, deactivated: int, total: int, seconds: float, failed_titles: List[str]) -> str:
    text = (
        "<b>Broadcast selesai</b>\n"
        f"{LINE}\n"
        f"Terkirim: {sent} dari {total}\n"
        f"Gagal: {failed}\n"
        f"Dinonaktifkan (bot dikeluarkan): {deactivated}\n"
        f"Durasi: {seconds:.1f} detik"
    )
    if failed_titles:
        text += "\n\n<b>Gagal terkirim ke</b>\n" + "\n".join(e(t) for t in failed_titles[:10])
    return text


def groups_overview(active: int, inactive: int, rows: List[dict]) -> str:
    lines = [
        f"{i}. {e(str(g.get('title') or g['chat_id']))}  <code>{g['chat_id']}</code>"
        for i, g in enumerate(rows[:25], 1)
    ]
    body = "\n".join(lines) or "<i>Belum ada grup</i>"
    more = f"\n\n<i>Menampilkan 25 dari {active} grup aktif.</i>" if active > 25 else ""
    return (
        "<b>GRUP TERCATAT</b>\n"
        f"{LINE}\n"
        f"Aktif: {active}  |  Nonaktif: {inactive}\n"
        f"{LINE}\n{body}{more}"
    )
