import asyncio
import io
import logging
import os
import tempfile
from collections import OrderedDict

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import (BufferedInputFile, CallbackQuery, FSInputFile, InlineKeyboardButton,
                           InlineKeyboardMarkup, Message, WebAppInfo)
from PIL import Image

from attheme import Theme, default_theme
from fetch_theme import (ThemeFetchError, find_theme_link, start_cloud, stop_cloud, theme_from_slug,
                         theme_from_url)
from render import VideoShot, render_preview, render_video
from stickers import (animated_map, custom_ids, file_bytes, render_static, unicode_emojis,
                      video_to_sprite)
from web import add_emoji, start_web

logging.basicConfig(level=logging.INFO)
BOT_TOKEN = os.environ["BOT_TOKEN"]
_dom = os.getenv("RAILWAY_PUBLIC_DOMAIN", "")
WEBAPP_URL = (os.getenv("WEBAPP_URL") or (f"https://{_dom}" if _dom else "")).rstrip("/")
VIDEO_SECONDS = int(os.getenv("VIDEO_SECONDS", "59"))
MAX_FILE = 5 * 1024 * 1024
MAX_PHOTO = 15 * 1024 * 1024
MAX_VIDEO = 20 * 1024 * 1024   # лимит скачивания файлов ботом
sem = asyncio.Semaphore(int(os.getenv("MAX_PARALLEL", "2")))

dp = Dispatcher()


class Pending(OrderedDict):
    """user_id -> {theme, title, shots:[(msg_id, Image)], waiting, busy}; ограничен по размеру."""

    def __setitem__(self, k, v):
        super().__setitem__(k, v)
        while len(self) > 300:
            self.popitem(last=False)


pending = Pending()


def kb(st=None):
    send = bool(st and st.get("send"))
    rows = [[InlineKeyboardButton(text="🖼 Вставить свои скриншоты", callback_data="shots")],
            [InlineKeyboardButton(text="🌄 Обои чата", callback_data="wall")],
            [InlineKeyboardButton(text="🧑 Аватарка чата", callback_data="avatar"),
             InlineKeyboardButton(text="Кнопка: " + ("➤ отправить" if send else "🎤 микрофон"), callback_data="btn")]]
    if WEBAPP_URL:
        rows.append([InlineKeyboardButton(text="✏️ Редактор (PNG / TGS поверх)", web_app=WebAppInfo(url=WEBAPP_URL))])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def send_result(m: Message, uid: int, caption: str, with_kb: bool):
    st = pending[uid]
    shots = [im for _, im in st["shots"]] if st["shots"] else None
    shots = (shots + [None, None])[:2] if shots else None
    async with sem:
        av, snd, wall = st.get("avatar"), st.get("send", False), st.get("wallpaper")
        img = await asyncio.to_thread(render_preview, st["theme"], shots, av, snd, wall)
        pb = io.BytesIO()
        img.save(pb, "PNG")
        await m.answer_photo(BufferedInputFile(pb.getvalue(), "preview.png"), caption=caption,
                             reply_markup=kb(st) if with_kb else None)
        status = await m.answer("⏳ Рендерю анимацию…")
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "preview.mp4")
            await asyncio.to_thread(render_video, st["theme"], out, VIDEO_SECONDS, shots, 720, av, snd, wall)
            await m.answer_animation(FSInputFile(out, "preview.mp4"), width=720, height=720,
                                     duration=VIDEO_SECONDS)
        await status.delete()


@dp.message(CommandStart())
async def start(m: Message):
    await m.answer("Отправь файл <b>.attheme</b> или ссылку на него — пришлю превью (фото) и анимацию "
                   f"на {VIDEO_SECONDS} сек.\n\n"
                   "• /shots — вставить свои 2 скриншота в рамки (без темы)\n"
                   "• /editor — веб-редактор: PNG / TGS поверх анимации", parse_mode="HTML")


@dp.message(Command("editor"))
async def editor(m: Message):
    if not WEBAPP_URL:
        return await m.answer("Редактор не настроен (нет WEBAPP_URL).")
    await m.answer("Открой редактор:", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✏️ Открыть редактор", web_app=WebAppInfo(url=WEBAPP_URL))]]))


@dp.message(Command("shots"))
async def shots_cmd(m: Message):
    uid = m.from_user.id
    st = pending.get(uid)
    if not st:
        pending[uid] = st = {"theme": default_theme(), "title": "Превью", "shots": [], "waiting": True, "busy": False,
                           "avatar": None, "send": False, "waiting_avatar": False,
                        "wallpaper": None, "waiting_wall": False}
    st.update(shots=[], waiting=True, waiting_avatar=False, waiting_wall=False)
    await m.answer("Пришли 2 скриншота или видео: <b>1 — чат</b>, <b>2 — список чатов</b> (можно альбомом). "
                   "Они заполнят рамки целиком. Если пришлёшь один — /done, второй останется из темы.",
                   parse_mode="HTML")


@dp.callback_query(F.data == "shots")
async def shots_cb(c: CallbackQuery):
    st = pending.get(c.from_user.id)
    if not st:
        return await c.answer("Сначала отправь .attheme", show_alert=True)
    st.update(shots=[], waiting=True, waiting_avatar=False, waiting_wall=False)
    await c.message.answer("Пришли 2 скриншота или видео: <b>1 — чат</b>, <b>2 — список чатов</b> (можно альбомом). "
                           "Если только один — /done.", parse_mode="HTML")
    await c.answer()


@dp.callback_query(F.data == "avatar")
async def avatar_cb(c: CallbackQuery):
    st = pending.get(c.from_user.id)
    if not st:
        return await c.answer("Сначала отправь .attheme", show_alert=True)
    st["waiting_avatar"], st["waiting_wall"], st["waiting"] = True, False, False
    await c.message.answer("Пришли фото для аватарки в шапке чата (квадратом обрежу по центру). "
                           "/noavatar — убрать аватарку.")
    await c.answer()


@dp.callback_query(F.data == "wall")
async def wall_cb(c: CallbackQuery):
    st = pending.get(c.from_user.id)
    if not st:
        return await c.answer("Сначала отправь .attheme", show_alert=True)
    st["waiting_wall"], st["waiting_avatar"], st["waiting_wall"], st["waiting"] = True, False, False, False
    await c.message.answer("Пришли картинку для обоев чата (можно файлом, без сжатия). /nowall — вернуть обои темы.")
    await c.answer()


@dp.message(Command("nowall"))
async def nowall(m: Message):
    st = pending.get(m.from_user.id)
    if not st:
        return await m.answer("Сначала отправь .attheme")
    st["wallpaper"], st["waiting_wall"] = None, False
    await rerender(m, m.from_user.id)


@dp.message(Command("noavatar"))
async def noavatar(m: Message):
    st = pending.get(m.from_user.id)
    if not st:
        return await m.answer("Сначала отправь .attheme")
    st["avatar"], st["waiting_avatar"] = None, False
    await rerender(m, m.from_user.id)


@dp.callback_query(F.data == "btn")
async def btn_cb(c: CallbackQuery):
    st = pending.get(c.from_user.id)
    if not st:
        return await c.answer("Сначала отправь .attheme", show_alert=True)
    st["send"] = not st.get("send", False)
    await c.answer("Кнопка: " + ("отправить" if st["send"] else "микрофон"))
    await rerender(c.message, c.from_user.id)


async def rerender(m: Message, uid: int):
    st = pending[uid]
    if st["busy"]:
        return
    st["busy"] = True
    try:
        await send_result(m, uid, f"🎨 {st['title']}", with_kb=True)
    except Exception:
        logging.exception("render failed")
        await m.answer("Не получилось обработать 😢")
    finally:
        st["busy"] = False


@dp.message(Command("done"))
async def done_cmd(m: Message):
    st = pending.get(m.from_user.id)
    if not st or not st["shots"]:
        return await m.answer("Нет скриншотов. Сначала /shots.")
    await finish(m, m.from_user.id)


async def finish(m: Message, uid: int):
    st = pending[uid]
    if st["busy"]:
        return
    st["busy"] = True
    st["waiting"] = False
    st["shots"].sort(key=lambda x: x[0])
    try:
        await send_result(m, uid, f"🎨 {st['title']}", with_kb=bool(WEBAPP_URL))
    except Exception:
        logging.exception("render failed")
        await m.answer("Не получилось обработать 😢")
    finally:
        st["busy"] = False


async def load_image(bot: Bot, file_id: str) -> Image.Image:
    buf = io.BytesIO()
    await bot.download(file_id, destination=buf)
    im = Image.open(buf)
    im.load()
    return im.convert("RGB")


@dp.message(F.photo | (F.document & F.document.mime_type.startswith("image/")))
async def on_photo(m: Message, bot: Bot):
    uid = m.from_user.id
    st = pending.get(uid)
    if st and st.get("waiting_wall"):
        f = m.photo[-1] if m.photo else m.document
        try:
            st["wallpaper"] = await load_image(bot, f.file_id)
        except Exception:
            return await m.answer("Не смог открыть картинку.")
        st["waiting_wall"] = False
        return await rerender(m, uid)
    if st and st.get("waiting_avatar"):
        f = m.photo[-1] if m.photo else m.document
        try:
            st["avatar"] = await load_image(bot, f.file_id)
        except Exception:
            return await m.answer("Не смог открыть картинку.")
        st["waiting_avatar"] = False
        return await rerender(m, uid)
    if not st or not st.get("waiting"):
        return await m.answer("Чтобы вставить скриншоты — сначала /shots, а аватарку — кнопка под превью.")
    f = m.photo[-1] if m.photo else m.document
    if f.file_size and f.file_size > MAX_PHOTO:
        return await m.answer("Файл слишком большой.")
    try:
        im = await load_image(bot, f.file_id)
    except Exception:
        return await m.answer("Не смог открыть картинку.")
    if len(st["shots"]) >= 2:
        return
    st["shots"].append((m.message_id, im))
    if len(st["shots"]) == 1:
        # ждём второе (альбом приходит несколькими сообщениями почти сразу)
        await asyncio.sleep(1.2)
        if len(st["shots"]) < 2 and st["waiting"]:
            await m.answer("Принял 1/2. Пришли второй скриншот или /done.")
    if len(st["shots"]) == 2:
        await finish(m, uid)


async def handle_theme(m: Message, raw: bytes, title: str):
    uid = m.from_user.id
    status = await m.answer("⏳ Делаю превью…")
    try:
        theme = Theme(raw, title)
        if len(theme.colors) < 5:
            return await status.edit_text("Не нашёл цветов в файле — это точно .attheme?")
        pending[uid] = {"theme": theme, "title": title, "shots": [], "waiting": False, "busy": False,
                        "avatar": None, "send": False, "waiting_avatar": False,
                        "wallpaper": None, "waiting_wall": False}
        await send_result(m, uid, f"🎨 {title}", with_kb=True)
        await status.delete()
    except Exception:
        logging.exception("render failed")
        await status.edit_text("Не получилось обработать тему 😢")


@dp.message(F.video | F.animation | F.video_note | (F.document & F.document.mime_type.startswith("video/")))
async def on_video(m: Message, bot: Bot):
    """Видео вместо скриншота: проигрывается внутри рамки телефона."""
    uid = m.from_user.id
    st = pending.get(uid)
    if not st or not st.get("waiting"):
        return await m.answer("Чтобы вставить видео в рамку — сначала /shots или кнопка «Вставить свои скриншоты».")
    f = m.video or m.animation or m.video_note or m.document
    if f.file_size and f.file_size > MAX_VIDEO:
        return await m.answer("Видео слишком большое (бот скачивает до 20 МБ). Пришли покороче или сожми.")
    async with st.setdefault("lock", asyncio.Lock()):
        if len(st["shots"]) >= 2:
            return
        status = await m.answer("⏳ Обрабатываю видео…")
        try:
            with tempfile.TemporaryDirectory() as tmp:
                path = os.path.join(tmp, "in.bin")
                await bot.download(f.file_id, destination=path)
                shot = await asyncio.to_thread(VideoShot, path)   # кадры копируются в свой tmp
        except Exception:
            logging.exception("video load failed")
            return await status.edit_text("Не смог открыть видео 😢")
        await status.delete()
        st["shots"].append((m.message_id, shot))
        n = len(st["shots"])
    if n == 1:
        await asyncio.sleep(1.2)
        if len(st["shots"]) < 2 and st["waiting"]:
            await m.answer("Принял 1/2. Пришли второй (фото или видео) или /done.")
    if len(st["shots"]) == 2:
        await finish(m, uid)


@dp.message(F.document)
async def on_doc(m: Message, bot: Bot):
    doc = m.document
    name = doc.file_name or "theme.attheme"
    if not name.lower().endswith(".attheme"):
        return await m.answer("Нужен файл <b>.attheme</b>, ссылка на него или картинка.", parse_mode="HTML")
    if doc.file_size and doc.file_size > MAX_FILE:
        return await m.answer("Файл слишком большой (макс. 5 МБ).")
    buf = io.BytesIO()
    await bot.download(doc, destination=buf)
    await handle_theme(m, buf.getvalue(), name[:-8].replace("_", " ").strip())


async def handle_link(m: Message, link) -> None:
    kind, val = link
    status = await m.answer("🔗 Скачиваю тему…")
    try:
        raw, title = await (theme_from_slug(val) if kind == "slug" else theme_from_url(val))
    except ThemeFetchError as e:
        return await status.edit_text(str(e))
    except Exception:
        logging.exception("link fetch failed")
        return await status.edit_text("Не получилось скачать тему по ссылке 😢")
    await status.delete()
    await handle_theme(m, raw, title)

async def push_sticker(bot: Bot, uid: int, st, name: str = "emoji") -> bool:
    """Скачивает стикер/эмодзи и кладёт в очередь редактора."""
    data = await file_bytes(bot, st.file_id)
    if st.is_animated:
        add_emoji(uid, name, "tgs", data)
    elif st.is_video:
        png, n, fps = await video_to_sprite(data)
        add_emoji(uid, name, "sprite", png, frames=n, fps=fps)
    else:
        add_emoji(uid, name, "img", data)
    return True


async def emoji_reply(m: Message, count: int):
    if not count:
        return
    rows = []
    if WEBAPP_URL:
        rows = [[InlineKeyboardButton(text="✏️ Открыть редактор", web_app=WebAppInfo(url=WEBAPP_URL))]]
    await m.answer(f"✨ Добавил на экран: {count}. Открой редактор — они уже там: таскай пальцем, "
                   "анимация играет первые секунды и встаёт на паузу.",
                   reply_markup=InlineKeyboardMarkup(inline_keyboard=rows) if rows else None)


@dp.message(F.sticker)
async def on_sticker(m: Message, bot: Bot):
    try:
        await push_sticker(bot, m.from_user.id, m.sticker, m.sticker.emoji or "sticker")
        await emoji_reply(m, 1)
    except Exception:
        logging.exception("sticker failed")
        await m.answer("Не смог взять этот стикер.")


@dp.message(F.text & ~F.text.startswith("/"))
async def on_text(m: Message, bot: Bot):
    link = find_theme_link(m.text)
    if link:
        return await handle_link(m, link)
    uid, n, miss = m.from_user.id, 0, []
    try:
        ids = custom_ids(m.entities)
        if ids:
            for st in await bot.get_custom_emoji_stickers(ids):
                await push_sticker(bot, uid, st, st.emoji or "emoji")
                n += 1
        amap = None
        for ch in unicode_emojis(m.text, m.entities):
            amap = amap or await animated_map(bot)
            st = amap.get(ch.replace("\ufe0f", ""))
            if st:
                await push_sticker(bot, uid, st, ch)
                n += 1
                continue
            png = render_static(ch)
            if png:
                add_emoji(uid, ch, "img", png)
                n += 1
            else:
                miss.append(ch)
    except Exception:
        logging.exception("emoji failed")
        return await m.answer("Не получилось обработать эмодзи 😢")
    if not n and not miss:
        return await m.answer("Отправь файл <b>.attheme</b>, ссылку на тему или эмодзи — я выведу его на экран редактора.",
                              parse_mode="HTML")
    if miss:
        await m.answer("Нет анимации для: " + " ".join(miss))
    await emoji_reply(m, n)


async def main():
    bot = Bot(BOT_TOKEN)
    runner = await start_web(bot, BOT_TOKEN, pending)
    await start_cloud()
    await bot.delete_webhook(drop_pending_updates=True)
    try:
        await dp.start_polling(bot)
    finally:
        await runner.cleanup()
        await stop_cloud()


if __name__ == "__main__":
    asyncio.run(main())
