# attheme-preview-bot

Telegram-бот: присылаешь `.attheme` → получаешь превью (фото) и анимацию 59 с.
Можно вставить свои скриншоты в рамки, а также открыть веб-редактор (PNG/TGS поверх анимации).

## Деплой на Railway
1. New Project → Deploy from GitHub repo → этот репозиторий (соберётся по `Dockerfile`).
2. Variables: `BOT_TOKEN` (обязательно).
3. Settings → Networking → **Generate Domain** (нужен для редактора; `WEBAPP_URL` подставится сам из
   `RAILWAY_PUBLIC_DOMAIN`, либо задай вручную).
4. Деплой готов: healthcheck `/healthz`.

## Темы по ссылке
- Прямая ссылка на файл (`https://.../theme.attheme`, в т.ч. GitHub `blob`/raw) — работает сразу.
- `t.me/addtheme/<slug>` — нужна user-сессия (Telegram отдаёт облачные темы только пользователям, не ботам):
  1. На https://my.telegram.org получи `API_ID` и `API_HASH`.
  2. Локально: `pip install telethon && python gen_session.py` → получишь `TG_SESSION`.
  3. На Railway добавь переменные `TG_API_ID`, `TG_API_HASH`, `TG_SESSION`.
  Без них бот отвечает, что ссылки t.me/addtheme не включены. Темы только с настройками цветов (без файла) не поддерживаются.

## Оплата звёздами и метка
- Метка `@QQattheme` рисуется поверх всего. Убрать: 15 звёзд за пост (оплаченный пост хранится и списывается только после отправки результата) или 150 звёзд — 14 дней без метки (разовый платёж, без автопродления).
- Цены: `WM_STARS`, `SUB_STARS`, `SUB_DAYS`. В редакторе метка добавляется на сервере, в браузере её не обойти.
- Данные пользователей (язык, оплаты) лежат в SQLite. **На Railway подключи Volume** (например, в `/data`) и задай `DATA_DIR=/data`, иначе база сотрётся при деплое.
- Платежи Stars работают без платёжного провайдера, ничего подключать в BotFather не нужно.
- Страницы `/privacy` и `/terms` отдаёт сам сайт (ссылки в меню бота). Тексты — шаблон, проверь их под себя.

Переменные: `VIDEO_SECONDS` (59), `MAX_PARALLEL` (2), `WATERMARK` (@QQattheme), `PORT` (задаёт Railway).

Запуск локально: `pip install -r requirements.txt && BOT_TOKEN=... python bot.py` (нужны ffmpeg и шрифт DejaVu).
