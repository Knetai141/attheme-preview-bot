"""Тексты бота: ru / en."""
from config import CH_MAIN, CH_TG, EMOJI_CH_MAIN, EMOJI_CH_TG, SUB_DAYS, SUB_STARS, WM_STARS

LANGS = {"ru": "Русский", "en": "English"}

RU = {
    "choose_lang": "Выберите язык / Choose your language",
    "lang_set": "Язык: Русский",
    "menu": (
        "<b>QQ Theme Preview</b>\n\n"
        "Как работает бот:\n"
        "1. Пришли файл темы <b>.attheme</b> (Android) или <b>.tdesktop-theme</b> (Desktop), либо прямую ссылку на такой файл.\n"
        "2. Получи превью (фото) и анимацию на {sec} сек.\n"
        "3. Под превью можно вставить свои скриншоты или видео, обои и аватарку чата, переключить кнопку микрофон / отправить.\n"
        "4. Кнопка «Редактор» откроет сайт: поверх анимации добавляются PNG, TGS, видео и эмодзи.\n"
        "5. Эмодзи и стикеры, отправленные в чат, появляются в редакторе.\n\n"
        "Метка @QQattheme убирается за {wm} ⭐ за один пост или по подписке {sub} ⭐ на {days} дн. — /shop"),
    "ch_tg": "тгк — @{c}", "ch_main": "Основной тгк — @{c}",
    "btn_privacy": "Политика конфиденциальности", "btn_terms": "Пользовательское соглашение", "btn_support": "Поддержка",
    "hint": "Отправь файл темы, прямую ссылку на файл или эмодзи — я выведу его на экран редактора.",
    "not_theme": "Нужен файл <b>.attheme</b> (или .tdesktop-theme для десктопа), ссылка на него или картинка.",
    "too_big_theme": "Файл слишком большой (макс. 5 МБ).",
    "making": "⏳ Делаю превью…", "rendering": "⏳ Рендерю анимацию…",
    "no_colors": "Не нашёл цветов в файле — это точно .attheme?",
    "fail": "Не получилось обработать 😢", "fail_theme": "Не получилось обработать тему 😢",
    "dl_link": "🔗 Скачиваю тему…", "fail_link": "Не получилось скачать тему по ссылке 😢",
    "editor_unset": "Редактор не настроен (нет WEBAPP_URL).", "editor_open": "Открой редактор:",
    "btn_open_editor": "Открыть редактор", "btn_editor": "Редактор (PNG / TGS поверх)",
    "shots_prompt": "Пришли 2 скриншота или видео: <b>1 — чат</b>, <b>2 — список чатов</b> (можно альбомом). "
                    "Они заполнят рамки целиком. Если пришлёшь один — /done, второй останется из темы.",
    "need_theme": "Сначала отправь .attheme", "no_shots": "Нет скриншотов. Сначала /shots.",
    "got1": "Принял 1/2. Пришли второй скриншот или /done.",
    "got1v": "Принял 1/2. Пришли второй (фото или видео) или /done.",
    "photo_hint": "Чтобы вставить скриншоты — сначала /shots, а аватарку и обои — кнопки под превью.",
    "video_hint": "Чтобы вставить видео в рамку — сначала /shots или кнопка «Вставить свои скриншоты».",
    "img_fail": "Не смог открыть картинку.", "file_big": "Файл слишком большой.",
    "video_big": "Видео слишком большое (бот скачивает до 20 МБ). Пришли покороче или сожми.",
    "video_proc": "⏳ Обрабатываю видео…", "video_fail": "Не смог открыть видео 😢",
    "avatar_prompt": "Пришли фото для аватарки в шапке чата (обрежу квадратом по центру). /noavatar — убрать.",
    "wall_prompt": "Пришли картинку для обоев чата (можно файлом, без сжатия). /nowall — вернуть обои темы.",
    "btn_shots": "Вставить свои скриншоты", "btn_wall": "Обои чата", "btn_avatar": "Аватарка чата",
    "btn_mic": "Кнопка: микрофон", "btn_send": "Кнопка: отправить",
    "toast_mic": "Кнопка: микрофон", "toast_send": "Кнопка: отправить",
    "emoji_added": "Добавил на экран: {n}. Открой редактор — они уже там: таскай пальцем, "
                   "анимация играет первые секунды и встаёт на паузу. Живут только в текущем сеансе редактора.",
    "sticker_fail": "Не смог взять этот стикер.", "emoji_fail": "Не получилось обработать эмодзи 😢",
    "emoji_noanim": "Нет анимации для: {e}",
    # метка и оплата
    "btn_desktop": "Десктоп версия", "btn_phone": "Телефонная версия", "btn_anim": "Анимация: {name}",
    "anim_classic": "стандартная", "anim_side": "сбоку", "anim_top": "сверху",
    "btn_pc": "Редактор для ПК (в браузере)", "btn_fmt": "Формат: {f}",
    "desktop_shot_prompt": "Пришли скриншот десктопа (картинкой) — он заполнит окно целиком. Без скриншота окно рисуется по теме. /noshot — вернуть окно из темы.",
    "desktop_video": "В десктопной версии пока только картинки.",
    "pc_text": "Редактор для ПК откроется в браузере. Ссылка личная и действует 3 дня — не пересылай её.",
    "need_wm_btn": "",
    "btn_wm": "Убрать метку · {wm} ⭐",
    "shop": "<b>Метка @QQattheme</b>\nУбрать метку: {wm} ⭐ за один пост (оплаченный пост сохраняется, пока ты его не отправишь) "
            "или {sub} ⭐ — подписка на {days} дн. без повторных списаний.\n\nСейчас: {status}",
    "st_none": "ничего не куплено", "st_credits": "оплаченных постов: {n}", "st_sub": "подписка до {d}",
    "buy_post": "Убрать метку — {wm} ⭐ (1 пост)", "buy_sub": "Подписка {sub} ⭐ / {days} дн.",
    "inv_post_t": "Без метки: 1 пост", "inv_post_d": "Один пост без метки @QQattheme",
    "inv_sub_t": "Подписка без метки", "inv_sub_d": "Метка @QQattheme не ставится {days} дн.",
    "paid_post": "Оплачено ✅ Оплаченный пост сохранён: {n}. Он спишется, когда превью будет отправлено без метки.",
    "paid_sub": "Подписка оформлена ✅ Метка не ставится до {d}.",
    "wm_free": "Метки нет ✅",
    "btn_m_shots": "Скриншоты в рамки", "btn_m_shop": "Убрать метку", "btn_m_lang": "Язык / Language",
    "legal_text": "Откроется в браузере при настроенном WEBAPP_URL.",
    # ошибки ссылок
    "fe_dns": "Не могу открыть ссылку (домен не найден).", "fe_private": "Эта ссылка не подходит.",
    "fe_weird": "Ссылка выглядит странно.", "fe_status": "Сервер ответил {s}.",
    "fe_big": "Файл слишком большой (макс. 5 МБ).", "fe_timeout": "Ссылка слишком долго отвечает.",
    "fe_download": "Не получилось скачать по ссылке.", "fe_redirects": "Слишком много перенаправлений.",
}

EN = {
    "choose_lang": "Выберите язык / Choose your language",
    "lang_set": "Language: English",
    "menu": (
        "<b>QQ Theme Preview</b>\n\n"
        "How the bot works:\n"
        "1. Send a theme file — <b>.attheme</b> (Android) or <b>.tdesktop-theme</b> (Desktop) — or a direct link to such a file.\n"
        "2. Get a preview image and a {sec}-second animation.\n"
        "3. Under the preview you can add your own screenshots or videos, a chat wallpaper and avatar, and switch the microphone / send button.\n"
        "4. The “Editor” button opens a site where you can put PNG, TGS, video and emoji on top of the animation.\n"
        "5. Emoji and stickers you send to the chat show up in the editor.\n\n"
        "The @QQattheme mark can be removed for {wm} ⭐ per post or with a {sub} ⭐ subscription for {days} days — /shop"),
    "ch_tg": "channel — @{c}", "ch_main": "Main channel — @{c}",
    "btn_privacy": "Privacy Policy", "btn_terms": "Terms of Service", "btn_support": "Support",
    "hint": "Send a theme file, a direct file link or an emoji — I’ll put it on the editor screen.",
    "not_theme": "I need a <b>.attheme</b> file (or .tdesktop-theme for desktop), a link to it, or an image.",
    "too_big_theme": "The file is too large (max 5 MB).",
    "making": "⏳ Making the preview…", "rendering": "⏳ Rendering the animation…",
    "no_colors": "No colors found in the file — is it really a .attheme?",
    "fail": "Something went wrong 😢", "fail_theme": "Couldn’t process the theme 😢",
    "dl_link": "🔗 Downloading the theme…", "fail_link": "Couldn’t download the theme from the link 😢",
    "editor_unset": "The editor isn’t configured (no WEBAPP_URL).", "editor_open": "Open the editor:",
    "btn_open_editor": "Open editor", "btn_editor": "Editor (PNG / TGS on top)",
    "shots_prompt": "Send 2 screenshots or videos: <b>1 — chat</b>, <b>2 — chat list</b> (an album works). "
                    "They fill the frames completely. If you send only one, use /done and the other stays from the theme.",
    "need_theme": "Send a .attheme first", "no_shots": "No screenshots yet. Use /shots first.",
    "got1": "Got 1/2. Send the second screenshot or /done.",
    "got1v": "Got 1/2. Send the second one (photo or video) or /done.",
    "photo_hint": "To insert screenshots use /shots first; avatar and wallpaper are buttons under the preview.",
    "video_hint": "To put a video into a frame use /shots or the “Insert my screenshots” button first.",
    "img_fail": "Couldn’t open the image.", "file_big": "The file is too large.",
    "video_big": "The video is too large (the bot downloads up to 20 MB). Send a shorter one or compress it.",
    "video_proc": "⏳ Processing the video…", "video_fail": "Couldn’t open the video 😢",
    "avatar_prompt": "Send a photo for the chat header avatar (I’ll crop it to a square). /noavatar to remove.",
    "wall_prompt": "Send an image for the chat wallpaper (as a file for no compression). /nowall to restore the theme wallpaper.",
    "btn_shots": "Insert my screenshots", "btn_wall": "Chat wallpaper", "btn_avatar": "Chat avatar",
    "btn_mic": "Button: microphone", "btn_send": "Button: send",
    "toast_mic": "Button: microphone", "toast_send": "Button: send",
    "emoji_added": "Added to the screen: {n}. Open the editor — they’re already there: drag them around, "
                   "the animation plays for the first seconds and then pauses. They live only in the current editor session.",
    "sticker_fail": "Couldn’t take this sticker.", "emoji_fail": "Couldn’t process the emoji 😢",
    "emoji_noanim": "No animation for: {e}",
    "btn_wm": "Remove mark · {wm} ⭐",
    "btn_desktop": "Desktop version", "btn_phone": "Phone version", "btn_anim": "Animation: {name}",
    "anim_classic": "standard", "anim_side": "from the side", "anim_top": "from the top",
    "btn_pc": "PC editor (in browser)", "btn_fmt": "Format: {f}",
    "desktop_shot_prompt": "Send a desktop screenshot (as an image) — it fills the window completely. Without it the window is drawn from the theme. /noshot to go back to the themed window.",
    "desktop_video": "The desktop version supports images only for now.",
    "pc_text": "The PC editor opens in your browser. The link is personal and valid for 3 days — don’t forward it.",
    "need_wm_btn": "",

    "shop": "<b>The @QQattheme mark</b>\nRemove it for {wm} ⭐ per post (a paid post is kept until you actually send the result) "
            "or {sub} ⭐ for a {days}-day subscription, no auto-renewal.\n\nNow: {status}",
    "st_none": "nothing purchased", "st_credits": "paid posts: {n}", "st_sub": "subscription until {d}",
    "buy_post": "Remove mark — {wm} ⭐ (1 post)", "buy_sub": "Subscription {sub} ⭐ / {days} days",
    "inv_post_t": "No mark: 1 post", "inv_post_d": "One post without the @QQattheme mark",
    "inv_sub_t": "No-mark subscription", "inv_sub_d": "No @QQattheme mark for {days} days",
    "paid_post": "Paid ✅ Paid posts saved: {n}. One is used when a preview is delivered without the mark.",
    "paid_sub": "Subscription active ✅ No mark until {d}.",
    "wm_free": "No mark ✅",
    "btn_m_shots": "Screenshots in frames", "btn_m_shop": "Remove mark", "btn_m_lang": "Язык / Language",
    "legal_text": "Opens in the browser when WEBAPP_URL is set.",
    "fe_dns": "Can’t open the link (domain not found).", "fe_private": "This link isn’t allowed.",
    "fe_weird": "The link looks odd.", "fe_status": "The server answered {s}.",
    "fe_big": "The file is too large (max 5 MB).", "fe_timeout": "The link takes too long to respond.",
    "fe_download": "Couldn’t download from the link.", "fe_redirects": "Too many redirects.",
}
TEXTS = {"ru": RU, "en": EN}


def guess(code):
    return "ru" if (code or "").lower().startswith(("ru", "uk", "be", "kk")) else "en"


def tr(lang: str, key: str, **kw) -> str:
    s = TEXTS.get(lang, RU).get(key) or RU.get(key, key)
    kw.setdefault("wm", WM_STARS)
    kw.setdefault("sub", SUB_STARS)
    kw.setdefault("days", SUB_DAYS)
    return s.format(**kw) if kw else s


def menu_text(lang: str, sec: int, with_emoji: bool = True) -> str:
    """Главное меню; внизу через пустую строку — каналы с премиум-эмодзи."""
    e1 = f'<tg-emoji emoji-id="{EMOJI_CH_TG}">🔹</tg-emoji>' if with_emoji else "🔹"
    e2 = f'<tg-emoji emoji-id="{EMOJI_CH_MAIN}">🔹</tg-emoji>' if with_emoji else "🔹"
    return (tr(lang, "menu", sec=sec) + "\n\n" + f"{e1} " + tr(lang, "ch_tg", c=CH_TG) + "\n"
            + f"{e2} " + tr(lang, "ch_main", c=CH_MAIN))


# Профиль бота (поиск Telegram: имя, «О боте», описание в пустом чате)
PROFILE = {
    "en": {"name": "QQ Theme Preview — Telegram themes",
           "short": "Telegram theme previews: image + animation for phone and desktop",
           "desc": "Make a beautiful preview and animation of your Telegram theme in seconds. Send a .attheme or .tdesktop-theme "
                   "file and get an image plus MP4/GIF for phone and desktop. Your own screenshots, wallpaper, avatar, and an "
                   "editor with PNG, TGS and emoji. Channels: @QQattheme, @infoaboutqq"},
    "ru": {"name": "QQ Theme Preview — превью тем Telegram",
           "short": "Превью тем Telegram: картинка и анимация для телефона и десктопа",
           "desc": "Красивое превью и анимация вашей темы Telegram за секунды. Пришлите файл .attheme или .tdesktop-theme и "
                   "получите картинку и MP4/GIF для телефона и десктопа. Свои скриншоты, обои, аватарка и редактор с PNG, "
                   "TGS и эмодзи. Каналы: @QQattheme, @infoaboutqq"},
}
