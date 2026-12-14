"""Админ-функции: посты с кнопкой «Установить тему».

Поток (/post): пост → ссылка → эмодзи кнопки → текст кнопки. Бот присылает готовый пост В ЛС (copy_message: оформление,
премиум-эмодзи и медиа сохраняются) с URL-кнопкой — его пересылают в канал. Либо публикует напрямую в канал
(там премиум-эмодзи недоступны, поэтому они заменяются обычными)."""
import io
import logging
import os
import re

from aiogram import Bot, F
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import BaseFilter, Command
from aiogram.types import (BotCommand, BufferedInputFile, BotCommandScopeChat, CallbackQuery, InlineKeyboardButton,
                           InlineKeyboardMarkup, Message)

import store
from stickers import unicode_emojis

ADMINS = {int(x) for x in re.split(r"[,\s]+", os.getenv("ADMIN_IDS", "")) if x.strip().lstrip("-").isdigit()}
DEFAULT_TEXT = {"ru": "Установить тему", "en": "Install theme"}
URL_RE = re.compile(r"^(https?://|tg://)\S+$", re.I)
drafts: dict = {}     # uid -> {"step": ..., ...}
BOT_URL = ""          # https://t.me/<бот> — задаётся при старте; вторая кнопка поста ведёт сюда
PREVIEW_BTN = "Create preview (bot)"

ADMIN_COMMANDS = [("post", "Новый пост с кнопкой"), ("setchannel", "Канал для прямого постинга"),
                  ("channel", "Текущий канал"), ("cancel", "Отменить черновик"), ("admin", "Справка админа")]


def utf16_slice(text: str, offset: int, length: int) -> str:
    return text.encode("utf-16-le")[offset * 2:(offset + length) * 2].decode("utf-16-le", "ignore")


def parse_emoji(m: Message):
    """→ (custom_emoji_id | None, символ | None) из сообщения с эмодзи."""
    text = m.text or ""
    for e in m.entities or []:
        if e.type == "custom_emoji":
            return e.custom_emoji_id, utf16_slice(text, e.offset, e.length)
    ems = unicode_emojis(text, m.entities)
    return (None, ems[0]) if ems else (None, None)


def make_markup(d: dict, for_channel: bool = False, plain_icon: bool = False) -> InlineKeyboardMarkup:
    """Кнопка-ссылка. В ЛС премиум-эмодзи ставится иконкой кнопки; в канале (и как запасной вариант) — обычным символом."""
    label, kw = d["text"], {}
    if d.get("emoji_id") and not for_channel and not plain_icon:
        kw["icon_custom_emoji_id"] = d["emoji_id"]
    elif d.get("emoji_char"):
        label = f"{d['emoji_char']} {label}"
    rows = [[InlineKeyboardButton(text=label, url=d["link"], **kw)]]
    if BOT_URL:        # вторая кнопка снизу — в бота, делать своё превью
        rows.append([InlineKeyboardButton(text=PREVIEW_BTN, url=BOT_URL)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def send_as_video(bot: Bot, chat_id, m: Message, markup, strip_custom: bool = False):
    """Гифку (animation) отправляем как обычное ВИДЕО: перезаливаем mp4 через sendVideo, а не sendAnimation."""
    buf = io.BytesIO()
    await bot.download(m.animation.file_id, destination=buf)
    ents = m.caption_entities or []
    if strip_custom:
        ents = [e for e in ents if e.type != "custom_emoji"]
    an = m.animation
    return await bot.send_video(chat_id, BufferedInputFile(buf.getvalue(), "video.mp4"), caption=m.caption,
                                caption_entities=ents or None, parse_mode=None, reply_markup=markup,
                                width=an.width, height=an.height, duration=an.duration, supports_streaming=True,
                                show_caption_above_media=m.show_caption_above_media)


async def copy_post(bot: Bot, uid: int, d: dict, markup):
    src = d["msg"]
    if src.animation:                      # гифка → видео
        try:
            return await send_as_video(bot, uid, src, markup)
        except TelegramBadRequest:
            raise
        except Exception:
            logging.warning("animation->video conversion failed, copying as is", exc_info=True)
    return await bot.copy_message(chat_id=uid, from_chat_id=src.chat.id, message_id=src.message_id, reply_markup=markup)


async def channel_id():
    return store.get_setting("post_channel") or os.getenv("POST_CHANNEL") or None


class IsAdmin(BaseFilter):
    async def __call__(self, ev) -> bool:
        return bool(ev.from_user and ev.from_user.id in ADMINS)


class InFlow(BaseFilter):
    """Админ сейчас собирает пост, и это не команда."""
    async def __call__(self, m: Message) -> bool:
        if not (m.from_user and m.from_user.id in ADMINS):
            return False
        if (m.text or "").startswith("/"):
            return False
        return drafts.get(m.from_user.id, {}).get("step") in ("content", "link", "emoji", "text")


def register(dp):
    """Регистрировать ДО остальных хендлеров — тогда админский поток имеет приоритет."""
    dp.message.register(cmd_myid, Command("myid"))
    dp.message.register(cmd_admin, Command("admin"), IsAdmin())
    dp.message.register(cmd_post, Command("post"), IsAdmin())
    dp.message.register(cmd_cancel, Command("cancel"), IsAdmin())
    dp.message.register(cmd_setchannel, Command("setchannel"), IsAdmin())
    dp.message.register(cmd_channel, Command("channel"), IsAdmin())
    dp.message.register(flow, InFlow())
    dp.callback_query.register(cb_text, F.data.startswith("adm:txt:"), IsAdmin())
    dp.callback_query.register(cb_publish, F.data == "adm:pub", IsAdmin())
    dp.callback_query.register(cb_new, F.data == "adm:new", IsAdmin())


async def set_admin_commands(bot: Bot, base_ru, base_en):
    """Админам показываем расширенное меню «/»."""
    for aid in ADMINS:
        try:
            cmds = [BotCommand(command=c, description=d) for c, d in base_ru + ADMIN_COMMANDS]
            await bot.set_my_commands(cmds, scope=BotCommandScopeChat(chat_id=aid))
        except Exception:
            logging.warning("admin commands for %s not set", aid)


async def cmd_myid(m: Message):
    await m.answer(f"Твой Telegram ID: <code>{m.from_user.id}</code>\n"
                   "Админы задаются переменной ADMIN_IDS (через запятую).", parse_mode="HTML")


async def cmd_admin(m: Message):
    ch = await channel_id()
    await m.answer(
        "<b>Админ-панель</b>\n\n"
        "/post — новый пост с кнопками «Установить тему» и «Create preview (bot)» (вторая ведёт в бота): пост → ссылка → эмодзи кнопки → текст кнопки. Бот пришлёт готовый "
        "пост сюда, в ЛС (оформление, премиум-эмодзи, видео сохраняются) — его можно переслать в канал.\n"
        "/setchannel @канал — канал для прямой публикации (бот должен быть админом канала)\n"
        "/channel — какой канал сейчас задан\n/cancel — отменить черновик\n\n"
        f"Канал: {ch or 'не задан'}", parse_mode="HTML")


async def cmd_post(m: Message):
    await start_post(m.from_user.id, m.answer)


async def start_post(uid: int, answer):
    drafts[uid] = {"step": "content"}
    await answer("<b>Шаг 1/4.</b> Пришли пост одним сообщением: текст, фото, видео или гиф — так, как он должен выглядеть "
                 "(жирный, ссылки, премиум-эмодзи сохранятся). Альбомы не поддерживаются.\n/cancel — отмена",
                 parse_mode="HTML")


async def cmd_cancel(m: Message):
    drafts.pop(m.from_user.id, None)
    await m.answer("Черновик отменён.")


async def cmd_channel(m: Message):
    ch = await channel_id()
    await m.answer(f"Канал для прямой публикации: {ch or 'не задан'}")


async def cmd_setchannel(m: Message, bot: Bot):
    arg = (m.text or "").split(maxsplit=1)
    if len(arg) < 2:
        return await m.answer("Использование: /setchannel @username или /setchannel -100123…")
    try:
        chat = await bot.get_chat(arg[1].strip())
        me = await bot.me()
        member = await bot.get_chat_member(chat.id, me.id)
        if member.status not in ("administrator", "creator"):
            return await m.answer("Бот не админ этого канала — добавь его с правом публиковать сообщения.")
    except Exception as e:
        return await m.answer(f"Не получилось найти канал: {e}")
    store.set_setting("post_channel", chat.id)
    await m.answer(f"Канал сохранён: {chat.title or chat.id} ({chat.id})")


async def flow(m: Message, bot: Bot):
    uid = m.from_user.id
    d = drafts[uid]
    step = d["step"]
    if step == "content":
        if m.media_group_id:
            return await m.answer("Альбомы не поддерживаются — пришли одно сообщение.")
        d.update(msg=m, step="link")
        return await m.answer("<b>Шаг 2/4.</b> Пришли ссылку для кнопки (https://… или https://t.me/…) — "
                              "это пост с самой темой.", parse_mode="HTML")
    text = (m.text or "").strip()
    if step == "link":
        if not URL_RE.match(text):
            return await m.answer("Нужна ссылка вида https://t.me/… — попробуй ещё раз.")
        d.update(link=text, step="emoji")
        return await m.answer("<b>Шаг 3/4.</b> Пришли эмодзи для кнопки (премиум-эмодзи станет иконкой кнопки) "
                              "или «-», если без эмодзи.", parse_mode="HTML")
    if step == "emoji":
        if text == "-":
            d.update(emoji_id=None, emoji_char=None)
        else:
            eid, ch = parse_emoji(m)
            if not ch and not eid:
                return await m.answer("Не вижу эмодзи. Пришли эмодзи или «-».")
            d.update(emoji_id=eid, emoji_char=ch)
        d["step"] = "text"
        return await m.answer("<b>Шаг 4/4.</b> Текст кнопки: выбери или напиши свой.", parse_mode="HTML",
                              reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                                  InlineKeyboardButton(text=DEFAULT_TEXT["ru"], callback_data="adm:txt:ru"),
                                  InlineKeyboardButton(text=DEFAULT_TEXT["en"], callback_data="adm:txt:en")]]))
    if step == "text":
        if not text or len(text) > 60:
            return await m.answer("Текст кнопки — до 60 символов.")
        d["text"] = text
        await finish(bot, uid)


async def cb_text(c: CallbackQuery, bot: Bot):
    d = drafts.get(c.from_user.id)
    if not d or d.get("step") != "text":
        return await c.answer("Черновика нет — /post", show_alert=True)
    d["text"] = DEFAULT_TEXT[c.data.split(":")[2]]
    await c.answer()
    await finish(bot, c.from_user.id)


async def finish(bot: Bot, uid: int):
    """Готовый пост — в ЛС админу (copy_message сохраняет оформление, премиум-эмодзи и медиа) + панель действий."""
    d = drafts[uid]
    d["step"] = "done"
    src = d["msg"]
    try:
        try:
            await copy_post(bot, uid, d, make_markup(d))
        except TelegramBadRequest:     # иконка кнопки не принята — ставим эмодзи символом в тексте
            logging.warning("button icon rejected, falling back to plain emoji")
            await copy_post(bot, uid, d, make_markup(d, plain_icon=True))
    except Exception as e:
        logging.exception("admin post copy failed")
        return await bot.send_message(uid, f"Не получилось собрать пост: {e}")
    ch = await channel_id()
    await bot.send_message(
        uid, "Готово. Сообщение выше — готовый пост с кнопкой. <b>Перешли его в канал</b> (премиум-эмодзи, видео и "
             "кнопка сохранятся).\n\nМожно и опубликовать напрямую"
             + (f" в канал {ch}" if ch else " (сначала /setchannel)") + " — но без премиум-эмодзи (Telegram не "
             "разрешает их в публикациях бота).", parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="Опубликовать в канал (без премиум-эмодзи)", callback_data="adm:pub")],
            [InlineKeyboardButton(text="Новый пост", callback_data="adm:new")]]))


async def cb_new(c: CallbackQuery):
    await c.answer()
    await start_post(c.from_user.id, c.message.answer)


async def cb_publish(c: CallbackQuery, bot: Bot):
    d = drafts.get(c.from_user.id)
    if not d or d.get("step") != "done":
        return await c.answer("Черновика нет — /post", show_alert=True)
    ch = await channel_id()
    if not ch:
        return await c.answer("Канал не задан: /setchannel @канал", show_alert=True)
    try:
        await publish_direct(bot, d, ch)
    except Exception as e:
        logging.exception("direct publish failed")
        return await c.answer(f"Не вышло: {str(e)[:150]}", show_alert=True)
    await c.answer("Опубликовано в канале")


async def publish_direct(bot: Bot, d: dict, channel):
    """Прямая публикация: премиум-эмодзи убираются (остаются обычными символами), кнопка — с обычным эмодзи."""
    m: Message = d["msg"]
    ents = [e for e in (m.entities or m.caption_entities or []) if e.type != "custom_emoji"] or None
    kb = make_markup(d, for_channel=True)
    if m.text:
        return await bot.send_message(channel, m.text, entities=ents, parse_mode=None, reply_markup=kb)
    cap = dict(caption=m.caption, caption_entities=ents, parse_mode=None, reply_markup=kb)
    if m.photo:
        return await bot.send_photo(channel, m.photo[-1].file_id, **cap)
    if m.video:
        return await bot.send_video(channel, m.video.file_id, **cap)
    if m.animation:                        # гифка → обычное видео
        return await send_as_video(bot, channel, m, kb, strip_custom=True)
    if m.document:
        return await bot.send_document(channel, m.document.file_id, **cap)
    return await bot.copy_message(channel, m.chat.id, m.message_id, reply_markup=kb)
