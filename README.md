# Who's The Spy - Bot Telegram

Bot host permainan tebak spy untuk grup Telegram.

## Menjalankan

1. Buat bot lewat @BotFather. Jika token lama pernah tersimpan di kode atau repo,
   gunakan `/revoke` di BotFather untuk membuat token baru.
2. Salin `.env.example` menjadi `.env`, lalu isi `BOT_TOKEN`, `MONGODB_URI`, dan `OWNER_IDS`.
3. Jalankan:

```bash
pip install -r requirements.txt
python bot.py
```

Dengan Docker:

```bash
docker build -t spybot .
docker run -d --name spybot --env-file .env -p 8000:8000 spybot
```

Di hosting (Koyeb, Render, Railway, dll.) isi variabel yang sama lewat menu Environment.
Jangan pernah menulis token atau password database di dalam kode.

## Environment variable

| Variabel | Wajib | Keterangan |
|---|---|---|
| `BOT_TOKEN` | ya | Token dari @BotFather |
| `MONGODB_URI` | untuk leaderboard dan broadcast | URI MongoDB |
| `MONGODB_DB` | tidak | Nama database, default `spy_game_bot` |
| `OWNER_IDS` | untuk broadcast | ID Telegram developer, pisahkan dengan koma |
| `ALLOWED_GROUP_IDS` | tidak | Batasi ke grup tertentu. Kosong = semua grup |
| `MIN_PLAYERS`, `MAX_PLAYERS` | tidak | Default 4 dan 10 |
| `JOIN_SECONDS`, `DESCRIBE_SECONDS`, `DISCUSS_SECONDS`, `VOTE_SECONDS` | tidak | Durasi fase dalam detik |

## Broadcast (khusus developer)

Dipakai di chat pribadi dengan bot, hanya oleh ID di `OWNER_IDS`.

- `/broadcast teks pesan` mengirim teks. Format Telegram (tebal, miring, tautan) ikut terkirim.
- Balas pesan apa pun (teks, foto, video) dengan `/broadcast` untuk menyebarkannya apa adanya.
- Bot menampilkan pratinjau dan meminta konfirmasi sebelum mengirim.
- `/groups` menampilkan jumlah dan daftar grup yang tercatat.

Grup tercatat otomatis saat bot ditambahkan ke grup atau saat `/game`, `/start`, `/help` dipakai di sana.
Grup yang mengeluarkan bot otomatis ditandai nonaktif dan dilewati.
