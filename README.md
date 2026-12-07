# attheme-preview-bot

Telegram-бот: присылаешь `.attheme` → получаешь превью (фото) и анимацию 59 с.
Можно вставить свои скриншоты в рамки, а также открыть веб-редактор (PNG/TGS поверх анимации).

## Деплой на Railway
1. New Project → Deploy from GitHub repo → этот репозиторий (соберётся по `Dockerfile`).
2. Variables: `BOT_TOKEN` (обязательно).
3. Settings → Networking → **Generate Domain** (нужен для редактора; `WEBAPP_URL` подставится сам из
   `RAILWAY_PUBLIC_DOMAIN`, либо задай вручную).
4. Деплой готов: healthcheck `/healthz`.

Переменные: `VIDEO_SECONDS` (59), `MAX_PARALLEL` (2), `WATERMARK` (@QQattheme), `PORT` (задаёт Railway).

Запуск локально: `pip install -r requirements.txt && BOT_TOKEN=... python bot.py` (нужны ffmpeg и шрифт DejaVu).
