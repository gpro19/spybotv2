FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Jalankan sebagai user biasa, bukan root
RUN useradd --create-home appuser && chown -R appuser /app
USER appuser

EXPOSE 8000

# BOT_TOKEN, MONGODB_URI, dan OWNER_IDS diberikan saat container dijalankan
CMD ["python", "bot.py"]
