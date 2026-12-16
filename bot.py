import asyncio
import io
import logging
import os
import tempfile
import time
from collections import OrderedDict
from datetime import datetime

from aiogram import Bot, Dispatcher, F
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandStart
from aiogram.types import (BotCommand, BufferedInputFile, CallbackQuery, FSInputFile, InlineKeyboardButton,
                           InlineKeyboardMarkup, LabeledPrice, Message, PreCheckoutQuery, WebAppInfo)
from PIL import Image

import admin
import store
from attheme import Theme, default_theme
from config import (EDITOR_URL, EMOJI_PRIVACY, EMOJI_TERMS, NOWM_WINDOW, SUB_DAYS, SUB_STARS, SUPPORT_URL,
                    WEBAPP_URL, WM_STARS)
from fetch_theme import ThemeFetchError, find_theme_link, theme_from_url
from i18n import LANGS, guess, menu_text, tr
from desktop import DH, DW, render_desktop_gif, render_desktop_preview, render_desktop_video
from render import ANIMS, VIDEO_OUT, VideoShot, render_gif, render_preview, render_video
from stickers import (animated_map, custom_ids, file_bytes, render_static, unicode_emojis,
                      video_to_sprite)
from web import add_emoji, make_token, start_web

logging.basicConfig(level=logging.INFO)
BOT_TOKEN = os.environ["BOT_TOKEN"]
VIDEO_SECONDS = int(os.getenv("VIDEO_SECONDS", "59"))
MAX_FILE = 5 * 1024 * 1024
MAX_PHOTO = 15 * 1024 * 1024
MAX_VIDEO = 20 * 1024 * 1024   # лимит скачивания файлов ботом
sem = asyncio.Semaphore(int(os.getenv("MAX_PARALLEL", "2")))

dp = Dispatcher()
admin.register(dp)   # админский поток — раньше остальных хендлеров
_guess: dict = {}


def lg(uid: int, user=None) -> str:
    """Язык пользователя: выбранный в /start, иначе по языку Telegram."""
    if user is not None:
        _guess[uid] = guess(user.language_code)
    return store.get(uid)["lang"] or _guess.get(uid, "ru")


class Pending(OrderedDict):
    """user_id -> состояние превью; ограничено по размеру (масштабирование: ничего не копится)."""

    def __setitem__(self, k, v):
        super().__setitem__(k, v)
        while len(self) > 300:
            self.popitem(last=False)


pending = Pending()


def new_state(theme, title, waiting=False):
    return {"theme": theme, "title": title, "shots": [], "waiting": waiting, "busy": False,
            "avatar": None, "send": False, "waiting_avatar": False, "wallpaper": None, "waiting_wall": False,
            "nowm_req": False, "nowm_until": 0, "await_pay": False,
            "mode": "phone", "anim": "classic", "fmt": "mp4"}


# ---------------- метка / оплата ----------------
def wm_off(uid: int, st) -> bool:
    u = store.get(uid)
    if u["sub_active"] or st.get("nowm_until", 0) > time.time():
        return True
    return bool(st.get("nowm_req")) and u["credits"] > 0


def fmt_date(ts: int) -> str:
    return datetime.fromtimestamp(ts).strftime("%d.%m.%Y")


def status_text(lang: str, uid: int) -> str:
    u = store.get(uid)
    if u["sub_active"]:
        return tr(lang, "st_sub", d=fmt_date(u["sub_until"]))
    if u["credits"]:
        return tr(lang, "st_credits", n=u["credits"])
    return tr(lang, "st_none")


def pc_url(uid: int) -> str:
    return f"{EDITOR_URL}?t={make_token(uid, BOT_TOKEN)}"


def kb(st, lang, show_wm, uid=None):
    send = bool(st and st.get("send"))
    desk = bool(st and st.get("mode") == "desktop")
    anim = (st or {}).get("anim", "classic")
    rows = [[InlineKeyboardButton(text=tr(lang, "btn_phone" if desk else "btn_desktop"), callback_data="mode")],
            [InlineKeyboardButton(text=tr(lang, "btn_shots"), callback_data="shots")],
            [InlineKeyboardButton(text=tr(lang, "btn_wall"), callback_data="wall")],
            [InlineKeyboardButton(text=tr(lang, "btn_avatar"), callback_data="avatar"),
             InlineKeyboardButton(text=tr(lang, "btn_send" if send else "btn_mic"), callback_data="btn")],
            [InlineKeyboardButton(text=tr(lang, "btn_anim", name=tr(lang, "anim_" + anim)), callback_data="anim"),
             InlineKeyboardButton(text=tr(lang, "btn_fmt", f=(st or {}).get("fmt", "mp4").upper()), callback_data="fmt")]]
    if WEBAPP_URL:
        rows.append([InlineKeyboardButton(text=tr(lang, "btn_editor"), web_app=WebAppInfo(url=EDITOR_URL))])
        if uid:
            rows.append([InlineKeyboardButton(text=tr(lang, "btn_pc"), url=pc_url(uid))])
    if show_wm:
        rows.append([InlineKeyboardButton(text=tr(lang, "btn_wm"), callback_data="wm")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def send_shop(m: Message, uid: int):
    lang = lg(uid)
    await m.answer(tr(lang, "shop", status=status_text(lang, uid)), parse_mode="HTML",
                   reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                       [InlineKeyboardButton(text=tr(lang, "buy_post"), callback_data="buy:post")],
                       [InlineKeyboardButton(text=tr(lang, "buy_sub"), callback_data="buy:sub")]]))


@dp.message(Command("shop"))
@dp.message(Command("nowm"))
async def shop_cmd(m: Message):
    lg(m.from_user.id, m.from_user)
    await send_shop(m, m.from_user.id)


@dp.callback_query(F.data == "wm")
async def wm_cb(c: CallbackQuery):
    uid = c.from_user.id
    st = pending.get(uid)
    if not st:
        return await c.answer(tr(lg(uid, c.from_user), "need_theme"), show_alert=True)
    if store.get(uid)["credits"] > 0:
        st["nowm_req"] = True
        await c.answer()
        return await rerender(c.message, uid)
    st["await_pay"] = True
    await c.answer()
    await send_shop(c.message, uid)


@dp.callback_query(F.data.startswith("buy:"))
async def buy_cb(c: CallbackQuery, bot: Bot):
    uid, lang = c.from_user.id, lg(c.from_user.id, c.from_user)
    sub = c.data == "buy:sub"
    title = tr(lang, "inv_sub_t" if sub else "inv_post_t")
    desc = tr(lang, "inv_sub_d" if sub else "inv_post_d")
    await bot.send_invoice(chat_id=uid, title=title, description=desc, payload="sub" if sub else "post",
                           provider_token="", currency="XTR",
                           prices=[LabeledPrice(label=title, amount=SUB_STARS if sub else WM_STARS)])
    await c.answer()


@dp.pre_checkout_query()
async def pre_checkout(q: PreCheckoutQuery):
    ok = q.currency == "XTR" and q.invoice_payload in ("post", "sub")
    await q.answer(ok=ok, error_message=None if ok else "Invalid invoice")


@dp.message(F.successful_payment)
async def paid(m: Message):
    uid, sp = m.from_user.id, m.successful_payment
    lang = lg(uid, m.from_user)
    if not store.record_payment(sp.telegram_payment_charge_id, uid, sp.invoice_payload, sp.total_amount):
        return
    if sp.invoice_payload == "sub":
        until = store.extend_sub(uid, SUB_DAYS)
        await m.answer(tr(lang, "paid_sub", d=fmt_date(until)))
    else:
        store.add_credit(uid)
        await m.answer(tr(lang, "paid_post", n=store.get(uid)["credits"]))
    st = pending.get(uid)
    if st and st.get("await_pay"):   # оплата была начата из превью — сразу присылаем без метки
        st["await_pay"], st["nowm_req"] = False, True
        await rerender(m, uid)


# ---------------- рендер ----------------
async def send_result(m: Message, uid: int, caption: str, with_kb: bool):
    st = pending[uid]
    lang = lg(uid)
    shots = [im for _, im in st["shots"]] if st["shots"] else None
    shots = (shots + [None, None])[:2] if shots else None
    off = wm_off(uid, st)
    desk = st.get("mode") == "desktop"
    anim = st.get("anim", "classic")
    async with sem:
        av, snd, wall = st.get("avatar"), st.get("send", False), st.get("wallpaper")
        if desk:
            shot = next((s for s in (shots or []) if isinstance(s, Image.Image)), None)
            img = await asyncio.to_thread(render_desktop_preview, st["theme"], shot, av, snd, wall, not off, anim)
        else:
            img = await asyncio.to_thread(render_preview, st["theme"], shots, av, snd, wall, not off, anim)
        pb = io.BytesIO()
        img.save(pb, "PNG")
        await m.answer_photo(BufferedInputFile(pb.getvalue(), "preview.png"), caption=caption,
                             reply_markup=kb(st, lang, not off, uid) if with_kb else None)
        status = await m.answer(tr(lang, "rendering"))
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "preview.mp4")
            if st.get("fmt") == "gif":     # GIF: одно интро + один цикл, файл зациклен сам
                gif = os.path.join(tmp, "preview.gif")
                if desk:
                    await asyncio.to_thread(render_desktop_gif, st["theme"], gif, shot, av, snd, wall, not off, anim)
                else:
                    await asyncio.to_thread(render_gif, st["theme"], gif, shots, av, snd, wall, not off, anim)
                await m.answer_document(FSInputFile(gif, "preview.gif"))
            elif desk:
                await asyncio.to_thread(render_desktop_video, st["theme"], out, VIDEO_SECONDS, shot, DW, av, snd,
                                        wall, not off, anim)
                await m.answer_video(FSInputFile(out, "preview.mp4"), width=DW, height=DH, duration=VIDEO_SECONDS,
                                     supports_streaming=True)
            else:
                await asyncio.to_thread(render_video, st["theme"], out, VIDEO_SECONDS, shots, VIDEO_OUT, av, snd, wall,
                                        not off, anim)
                await m.answer_video(FSInputFile(out, "preview.mp4"), width=VIDEO_OUT, height=VIDEO_OUT, duration=VIDEO_SECONDS,
                                     supports_streaming=True)
        await status.delete()
    # оплаченный пост списывается только после успешной отправки результата
    u = store.get(uid)
    if off and not u["sub_active"] and st.get("nowm_until", 0) <= time.time() and st.get("nowm_req"):
        if store.consume_credit(uid):
            st["nowm_until"], st["nowm_req"] = time.time() + NOWM_WINDOW, False


async def rerender(m: Message, uid: int):
    st = pending[uid]
    if st["busy"]:
        return
    st["busy"] = True
    try:
        await send_result(m, uid, f"🎨 {st['title']}", with_kb=True)
    except Exception:
        logging.exception("render failed")
        await m.answer(tr(lg(uid), "fail"))
    finally:
        st["busy"] = False


# ---------------- /start, язык, меню ----------------
def lang_kb():
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=n, callback_data=f"lang:{k}")]
                                                  for k, n in LANGS.items()])


def menu_kb(lang, uid=None):
    def legal(key, emoji_id, kind):
        kw = {"icon_custom_emoji_id": emoji_id} if emoji_id else {}
        if WEBAPP_URL:
            return InlineKeyboardButton(text=tr(lang, key), url=f"{WEBAPP_URL}/{kind}?lang={lang}", **kw)
        return InlineKeyboardButton(text=tr(lang, key), callback_data=f"legal:{kind}", **kw)
    rows = []
    if WEBAPP_URL:
        rows.append([InlineKeyboardButton(text=tr(lang, "btn_open_editor"), web_app=WebAppInfo(url=EDITOR_URL))])
        if uid:
            rows.append([InlineKeyboardButton(text=tr(lang, "btn_pc"), url=pc_url(uid))])
    rows.append([InlineKeyboardButton(text=tr(lang, "btn_m_shots"), callback_data="menu:shots"),
                 InlineKeyboardButton(text=tr(lang, "btn_m_shop"), callback_data="menu:shop")])
    rows.append([InlineKeyboardButton(text=tr(lang, "btn_m_lang"), callback_data="menu:lang")])
    rows.append([legal("btn_privacy", EMOJI_PRIVACY, "privacy"), legal("btn_terms", EMOJI_TERMS, "terms")])
    rows.append([InlineKeyboardButton(text=tr(lang, "btn_support"), url=SUPPORT_URL)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def send_menu(m: Message, lang: str, uid=None):
    try:
        await m.answer(menu_text(lang, VIDEO_SECONDS), parse_mode="HTML", reply_markup=menu_kb(lang, uid))
    except TelegramBadRequest:
        # если Telegram не принял премиум-эмодзи в тексте/кнопках — отправляем обычными
        logging.warning("menu with custom emoji rejected, falling back")
        kb_plain = InlineKeyboardMarkup(inline_keyboard=[
            [b.model_copy(update={"icon_custom_emoji_id": None}) for b in row] for row in menu_kb(lang, uid).inline_keyboard])
        await m.answer(menu_text(lang, VIDEO_SECONDS, with_emoji=False), parse_mode="HTML", reply_markup=kb_plain)


@dp.message(CommandStart())
async def start(m: Message):
    uid = m.from_user.id
    lg(uid, m.from_user)
    if store.get(uid)["lang"]:
        return await send_menu(m, store.get(uid)["lang"], uid)
    await m.answer(tr("ru", "choose_lang"), reply_markup=lang_kb())


@dp.message(Command("menu"))
async def menu_cmd(m: Message):
    uid = m.from_user.id
    await send_menu(m, lg(uid, m.from_user), uid)


@dp.callback_query(F.data == "menu:shots")
async def menu_shots(c: CallbackQuery):
    uid, lang = c.from_user.id, lg(c.from_user.id, c.from_user)
    st = pending.get(uid)
    if not st:
        pending[uid] = st = new_state(default_theme(), "Preview" if lang == "en" else "Превью", waiting=True)
    st.update(shots=[], waiting=True, waiting_avatar=False, waiting_wall=False)
    await c.message.answer(tr(lang, "desktop_shot_prompt" if st.get("mode") == "desktop" else "shots_prompt"),
                           parse_mode="HTML")
    await c.answer()


@dp.callback_query(F.data == "menu:shop")
async def menu_shop(c: CallbackQuery):
    lg(c.from_user.id, c.from_user)
    await c.answer()
    await send_shop(c.message, c.from_user.id)


@dp.callback_query(F.data == "menu:lang")
async def menu_lang(c: CallbackQuery):
    await c.answer()
    await c.message.answer(tr("ru", "choose_lang"), reply_markup=lang_kb())


@dp.message(Command("language"))
async def language_cmd(m: Message):
    await m.answer(tr("ru", "choose_lang"), reply_markup=lang_kb())


@dp.callback_query(F.data.startswith("lang:"))
async def lang_cb(c: CallbackQuery):
    lang = c.data.split(":")[1]
    if lang not in LANGS:
        return await c.answer()
    store.set_lang(c.from_user.id, lang)
    await c.answer(tr(lang, "lang_set"))
    try:
        await c.message.delete()
    except TelegramBadRequest:
        pass
    await send_menu(c.message, lang, c.from_user.id)


@dp.callback_query(F.data.startswith("legal:"))
async def legal_cb(c: CallbackQuery):
    await c.answer(tr(lg(c.from_user.id, c.from_user), "legal_text"), show_alert=True)


@dp.message(Command("editor"))
async def editor(m: Message):
    lang = lg(m.from_user.id, m.from_user)
    if not WEBAPP_URL:
        return await m.answer(tr(lang, "editor_unset"))
    await m.answer(tr(lang, "editor_open") + "\n" + tr(lang, "pc_text"), reply_markup=InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=tr(lang, "btn_open_editor"), web_app=WebAppInfo(url=EDITOR_URL))],
        [InlineKeyboardButton(text=tr(lang, "btn_pc"), url=pc_url(m.from_user.id))]]))


# ---------------- скриншоты / аватарка / обои ----------------
@dp.message(Command("shots"))
async def shots_cmd(m: Message):
    uid = m.from_user.id
    lang = lg(uid, m.from_user)
    st = pending.get(uid)
    if not st:
        pending[uid] = st = new_state(default_theme(), "Preview" if lang == "en" else "Превью", waiting=True)
    st.update(shots=[], waiting=True, waiting_avatar=False, waiting_wall=False)
    await m.answer(tr(lang, "shots_prompt"), parse_mode="HTML")


def need_state(c: CallbackQuery):
    return pending.get(c.from_user.id)


@dp.callback_query(F.data == "shots")
async def shots_cb(c: CallbackQuery):
    lang, st = lg(c.from_user.id, c.from_user), need_state(c)
    if not st:
        return await c.answer(tr(lang, "need_theme"), show_alert=True)
    st.update(shots=[], waiting=True, waiting_avatar=False, waiting_wall=False)
    await c.message.answer(tr(lang, "desktop_shot_prompt" if st.get("mode") == "desktop" else "shots_prompt"),
                           parse_mode="HTML")
    await c.answer()


@dp.callback_query(F.data == "avatar")
async def avatar_cb(c: CallbackQuery):
    lang, st = lg(c.from_user.id, c.from_user), need_state(c)
    if not st:
        return await c.answer(tr(lang, "need_theme"), show_alert=True)
    st["waiting_avatar"], st["waiting_wall"], st["waiting"] = True, False, False
    await c.message.answer(tr(lang, "avatar_prompt"))
    await c.answer()


@dp.callback_query(F.data == "wall")
async def wall_cb(c: CallbackQuery):
    lang, st = lg(c.from_user.id, c.from_user), need_state(c)
    if not st:
        return await c.answer(tr(lang, "need_theme"), show_alert=True)
    st["waiting_wall"], st["waiting_avatar"], st["waiting"] = True, False, False
    await c.message.answer(tr(lang, "wall_prompt"))
    await c.answer()


@dp.message(Command("nowall"))
async def nowall(m: Message):
    st = pending.get(m.from_user.id)
    if not st:
        return await m.answer(tr(lg(m.from_user.id, m.from_user), "need_theme"))
    st["wallpaper"], st["waiting_wall"] = None, False
    await rerender(m, m.from_user.id)


@dp.message(Command("noavatar"))
async def noavatar(m: Message):
    st = pending.get(m.from_user.id)
    if not st:
        return await m.answer(tr(lg(m.from_user.id, m.from_user), "need_theme"))
    st["avatar"], st["waiting_avatar"] = None, False
    await rerender(m, m.from_user.id)


@dp.callback_query(F.data == "mode")
async def mode_cb(c: CallbackQuery):
    lang, st = lg(c.from_user.id, c.from_user), need_state(c)
    if not st:
        return await c.answer(tr(lang, "need_theme"), show_alert=True)
    st["mode"] = "phone" if st.get("mode") == "desktop" else "desktop"
    st["shots"] = []          # скриншоты у телефонов и десктопа разные
    await c.answer()
    await rerender(c.message, c.from_user.id)


@dp.callback_query(F.data == "fmt")
async def fmt_cb(c: CallbackQuery):
    lang, st = lg(c.from_user.id, c.from_user), need_state(c)
    if not st:
        return await c.answer(tr(lang, "need_theme"), show_alert=True)
    st["fmt"] = "gif" if st.get("fmt", "mp4") == "mp4" else "mp4"
    await c.answer(st["fmt"].upper())
    await rerender(c.message, c.from_user.id)


@dp.callback_query(F.data == "anim")
async def anim_cb(c: CallbackQuery):
    lang, st = lg(c.from_user.id, c.from_user), need_state(c)
    if not st:
        return await c.answer(tr(lang, "need_theme"), show_alert=True)
    st["anim"] = ANIMS[(ANIMS.index(st.get("anim", "classic")) + 1) % len(ANIMS)]
    await c.answer(tr(lang, "anim_" + st["anim"]))
    await rerender(c.message, c.from_user.id)


@dp.message(Command("noshot"))
async def noshot(m: Message):
    st = pending.get(m.from_user.id)
    if not st:
        return await m.answer(tr(lg(m.from_user.id, m.from_user), "need_theme"))
    st["shots"], st["waiting"] = [], False
    await rerender(m, m.from_user.id)


@dp.callback_query(F.data == "btn")
async def btn_cb(c: CallbackQuery):
    lang, st = lg(c.from_user.id, c.from_user), need_state(c)
    if not st:
        return await c.answer(tr(lang, "need_theme"), show_alert=True)
    st["send"] = not st.get("send", False)
    await c.answer(tr(lang, "toast_send" if st["send"] else "toast_mic"))
    await rerender(c.message, c.from_user.id)


@dp.message(Command("done"))
async def done_cmd(m: Message):
    lang = lg(m.from_user.id, m.from_user)
    st = pending.get(m.from_user.id)
    if not st or not st["shots"]:
        return await m.answer(tr(lang, "no_shots"))
    await finish(m, m.from_user.id)


async def finish(m: Message, uid: int):
    st = pending[uid]
    if st["busy"]:
        return
    st["busy"], st["waiting"] = True, False
    st["shots"].sort(key=lambda x: x[0])
    try:
        await send_result(m, uid, f"🎨 {st['title']}", with_kb=True)
    except Exception:
        logging.exception("render failed")
        await m.answer(tr(lg(uid), "fail"))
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
    lang, st = lg(uid, m.from_user), pending.get(uid)
    f = m.photo[-1] if m.photo else m.document
    for flag, key in (("waiting_wall", "wallpaper"), ("waiting_avatar", "avatar")):
        if st and st.get(flag):
            try:
                st[key] = await load_image(bot, f.file_id)
            except Exception:
                return await m.answer(tr(lang, "img_fail"))
            st[flag] = False
            return await rerender(m, uid)
    if not st or not st.get("waiting"):
        return await m.answer(tr(lang, "photo_hint"))
    if f.file_size and f.file_size > MAX_PHOTO:
        return await m.answer(tr(lang, "file_big"))
    try:
        im = await load_image(bot, f.file_id)
    except Exception:
        return await m.answer(tr(lang, "img_fail"))
    if len(st["shots"]) >= 2:
        return
    st["shots"].append((m.message_id, im))
    if st.get("mode") == "desktop":      # у десктопа один скриншот — сразу рисуем
        return await finish(m, uid)
    if len(st["shots"]) == 1:
        await asyncio.sleep(1.2)   # альбом приходит несколькими сообщениями почти сразу
        if len(st["shots"]) < 2 and st["waiting"]:
            await m.answer(tr(lang, "got1"))
    if len(st["shots"]) == 2:
        await finish(m, uid)


@dp.message(F.video | F.animation | F.video_note | (F.document & F.document.mime_type.startswith("video/")))
async def on_video(m: Message, bot: Bot):
    uid = m.from_user.id
    lang, st = lg(uid, m.from_user), pending.get(uid)
    if st and st.get("mode") == "desktop":
        return await m.answer(tr(lang, "desktop_video"))
    if not st or not st.get("waiting"):
        return await m.answer(tr(lang, "video_hint"))
    f = m.video or m.animation or m.video_note or m.document
    if f.file_size and f.file_size > MAX_VIDEO:
        return await m.answer(tr(lang, "video_big"))
    async with st.setdefault("lock", asyncio.Lock()):
        if len(st["shots"]) >= 2:
            return
        status = await m.answer(tr(lang, "video_proc"))
        try:
            with tempfile.TemporaryDirectory() as tmp:
                path = os.path.join(tmp, "in.bin")
                await bot.download(f.file_id, destination=path)
                shot = await asyncio.to_thread(VideoShot, path)
        except Exception:
            logging.exception("video load failed")
            return await status.edit_text(tr(lang, "video_fail"))
        await status.delete()
        st["shots"].append((m.message_id, shot))
        n = len(st["shots"])
    if n == 1:
        await asyncio.sleep(1.2)
        if len(st["shots"]) < 2 and st["waiting"]:
            await m.answer(tr(lang, "got1v"))
    if len(st["shots"]) == 2:
        await finish(m, uid)


# ---------------- темы: файл / ссылка ----------------
async def handle_theme(m: Message, uid: int, raw: bytes, title: str):
    lang = lg(uid)
    status = await m.answer(tr(lang, "making"))
    try:
        is_desk_theme = Theme.is_tdesktop(raw)
        theme = Theme.from_tdesktop(raw, title) if is_desk_theme else Theme(raw, title)
        if len(theme.colors) < 5:
            return await status.edit_text(tr(lang, "no_colors"))
        old = pending.get(uid)
        pending[uid] = new_state(theme, title)
        if is_desk_theme:       # тема Telegram Desktop — сразу десктопная версия
            pending[uid]["mode"] = "desktop"
        if old:   # оплаченное «без метки» на 10 минут действует и на соседние правки
            pending[uid]["nowm_until"] = old.get("nowm_until", 0)
        await send_result(m, uid, f"🎨 {title}", with_kb=True)
        await status.delete()
    except Exception:
        logging.exception("render failed")
        await status.edit_text(tr(lang, "fail_theme"))


@dp.message(F.document)
async def on_doc(m: Message, bot: Bot):
    lang = lg(m.from_user.id, m.from_user)
    doc = m.document
    name = doc.file_name or "theme.attheme"
    low = name.lower()
    ext = next((e for e in (".attheme", ".tdesktop-theme", ".tdesktop-palette") if low.endswith(e)), None)
    if not ext:
        return await m.answer(tr(lang, "not_theme"), parse_mode="HTML")
    if doc.file_size and doc.file_size > MAX_FILE:
        return await m.answer(tr(lang, "too_big_theme"))
    buf = io.BytesIO()
    await bot.download(doc, destination=buf)
    await handle_theme(m, m.from_user.id, buf.getvalue(), name[:-len(ext)].replace("_", " ").strip())


async def handle_link(m: Message, link) -> None:
    uid = m.from_user.id
    lang, (_, val) = lg(uid, m.from_user), link
    status = await m.answer(tr(lang, "dl_link"))
    try:
        raw, title = await theme_from_url(val)
    except ThemeFetchError as e:
        return await status.edit_text(tr(lang, e.key, **e.kw))
    except Exception:
        logging.exception("link fetch failed")
        return await status.edit_text(tr(lang, "fail_link"))
    await status.delete()
    await handle_theme(m, uid, raw, title)


# ---------------- эмодзи и стикеры → редактор ----------------
async def push_sticker(bot: Bot, uid: int, st, name: str = "emoji") -> bool:
    data = await file_bytes(bot, st.file_id)
    if st.is_animated:
        add_emoji(uid, name, "tgs", data)
    elif st.is_video:
        png, n, fps = await video_to_sprite(data)
        add_emoji(uid, name, "sprite", png, frames=n, fps=fps)
    else:
        add_emoji(uid, name, "img", data)
    return True


async def emoji_reply(m: Message, uid: int, count: int):
    if not count:
        return
    lang = lg(uid)
    rows = []
    if WEBAPP_URL:
        rows = [[InlineKeyboardButton(text=tr(lang, "btn_open_editor"), web_app=WebAppInfo(url=EDITOR_URL))],
                [InlineKeyboardButton(text=tr(lang, "btn_pc"), url=pc_url(uid))]]
    await m.answer(tr(lang, "emoji_added", n=count),
                   reply_markup=InlineKeyboardMarkup(inline_keyboard=rows) if rows else None)


@dp.message(F.sticker)
async def on_sticker(m: Message, bot: Bot):
    uid = m.from_user.id
    lang = lg(uid, m.from_user)
    try:
        await push_sticker(bot, uid, m.sticker, "sticker")
        await emoji_reply(m, uid, 1)
    except Exception:
        logging.exception("sticker failed")
        await m.answer(tr(lang, "sticker_fail"))


@dp.message(F.text & ~F.text.startswith("/"))
async def on_text(m: Message, bot: Bot):
    uid = m.from_user.id
    lang = lg(uid, m.from_user)
    link = find_theme_link(m.text)
    if link:
        return await handle_link(m, link)
    n, miss = 0, []
    try:
        ids = custom_ids(m.entities)
        if ids:
            for st in await bot.get_custom_emoji_stickers(ids):
                await push_sticker(bot, uid, st, "emoji")
                n += 1
        amap = None
        for ch in unicode_emojis(m.text, m.entities):
            amap = amap or await animated_map(bot)
            st = amap.get(ch.replace("\ufe0f", ""))
            if st:
                await push_sticker(bot, uid, st, "emoji")
                n += 1
                continue
            png = render_static(ch)
            if png:
                add_emoji(uid, "emoji", "img", png)
                n += 1
            else:
                miss.append(ch)
    except Exception:
        logging.exception("emoji failed")
        return await m.answer(tr(lang, "emoji_fail"))
    if not n and not miss:
        return await m.answer(tr(lang, "hint"), parse_mode="HTML")
    if miss:
        await m.answer(tr(lang, "emoji_noanim", e=" ".join(miss)))
    await emoji_reply(m, uid, n)


COMMANDS_RU = [("start", "Главное меню"), ("menu", "Меню с кнопками"), ("shots", "Скриншоты и видео в рамки"),
               ("editor", "Редактор (в Telegram и на ПК)"), ("shop", "Убрать метку (звёзды)"), ("language", "Язык"),
               ("noshot", "Сбросить скриншот"), ("nowall", "Убрать обои"), ("noavatar", "Убрать аватарку"),
               ("done", "Готово (с одним скриншотом)")]
COMMANDS_EN = [("start", "Main menu"), ("menu", "Menu with buttons"), ("shots", "Screenshots and videos in frames"),
               ("editor", "Editor (Telegram and PC)"), ("shop", "Remove the mark (Stars)"), ("language", "Language"),
               ("noshot", "Reset the screenshot"), ("nowall", "Remove wallpaper"), ("noavatar", "Remove avatar"),
               ("done", "Done (with one screenshot)")]


async def set_commands(bot: Bot):
    """Меню «/» у поля ввода: русский для ru-клиентов, английский по умолчанию."""
    try:
        await bot.set_my_commands([BotCommand(command=c, description=d) for c, d in COMMANDS_EN])
        await bot.set_my_commands([BotCommand(command=c, description=d) for c, d in COMMANDS_RU], language_code="ru")
    except Exception:
        logging.exception("set_my_commands failed")


async def set_profile(bot: Bot):
    """Имя / «О боте» / описание на двух языках — это то, по чему бота находит поиск Telegram.
    У setMyName жёсткие лимиты, поэтому вызываем только когда тексты изменились."""
    import hashlib
    import json
    from i18n import PROFILE
    h = hashlib.sha256(json.dumps(PROFILE, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    if store.get_setting("profile_hash") == h:
        return
    try:
        for lang, p in PROFILE.items():
            code = None if lang == "en" else lang        # английский — по умолчанию
            await bot.set_my_name(name=p["name"], language_code=code)
            await bot.set_my_short_description(short_description=p["short"], language_code=code)
            await bot.set_my_description(description=p["desc"], language_code=code)
        store.set_setting("profile_hash", h)
    except Exception:
        logging.exception("set bot profile failed")


async def main():
    store.init()
    bot = Bot(BOT_TOKEN)
    await set_commands(bot)
    await set_profile(bot)
    await admin.set_admin_commands(bot, COMMANDS_RU, COMMANDS_EN)
    me = await bot.get_me()
    admin.BOT_URL = f"https://t.me/{me.username}"
    runner = await start_web(bot, BOT_TOKEN, pending, me.username)
    await bot.delete_webhook(drop_pending_updates=True)
    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await runner.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
