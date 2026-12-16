"""Лёгкий веб-сервер (aiohttp) рядом с ботом: редактор + API."""
import asyncio
import base64
import hashlib
import hmac
import io
import json
import logging
import math
import os
import tempfile
import time
from urllib.parse import parse_qsl

from aiohttp import web
from aiogram.types import BufferedInputFile, FSInputFile, LabeledPrice

import store
from attheme import Theme, default_theme
from config import CH_MAIN, CH_TG, SUB_DAYS, SUB_STARS, SUPPORT_URL, WEBAPP_URL, WM_STARS
from landing import render_landing
from i18n import guess, tr
from desktop import DW, DH, DesktopScene, draw_wm
from render import WATERMARK, Scene, _font

STATIC = os.path.join(os.path.dirname(__file__), "static")
MAX_BODY = 40 * 1024 * 1024
EMOJI: dict = {}   # uid -> {"seq": int, "ts": float, "items": [...]}  — только для текущего сеанса редактора
EMOJI_TTL = 1800
EMOJI_USERS = 500


def _prune_emoji():
    now = time.time()
    for u in [u for u, st in EMOJI.items() if now - st["ts"] > EMOJI_TTL]:
        del EMOJI[u]
    while len(EMOJI) > EMOJI_USERS:
        EMOJI.pop(next(iter(EMOJI)))


def add_emoji(uid: int, name: str, kind: str, data: bytes, **meta) -> int:
    _prune_emoji()
    st = EMOJI.setdefault(uid, {"seq": 0, "ts": 0.0, "items": []})
    st["seq"] += 1
    st["ts"] = time.time()
    st["items"].append({"id": st["seq"], "name": name, "kind": kind, "ts": st["ts"],
                        "b64": base64.b64encode(data).decode(), **meta})
    del st["items"][:-8]
    return st["seq"]


async def api_emoji(request: web.Request):
    """after<0 → все недавние эмодзи/стикеры (первый запрос страницы);
    after>=0 → только присланные боту после этого момента."""
    uid = auth_uid(request)
    if not uid:
        return web.json_response({"error": "open inside Telegram"}, status=403)
    try:
        after = int(request.query.get("after", "-1"))
    except ValueError:
        after = -1
    st = EMOJI.get(uid, {"seq": 0, "items": []})
    # after<0 — первый запрос страницы: отдаём всё, что прислали боту за последние минуты (до EMOJI_TTL),
    # иначе стикеры, отправленные ДО открытия сайта на ПК, терялись.
    now = time.time()
    items = [i for i in st["items"] if i["id"] > after and now - i.get("ts", now) <= EMOJI_TTL]
    return web.json_response({"items": items, "last": st["seq"]})


sem = asyncio.Semaphore(int(os.getenv("MAX_PARALLEL", "2")))


def check_init_data(init_data: str, token: str, max_age=86400):
    """Проверка Telegram WebApp initData → user_id или None."""
    if not init_data:
        return None
    try:
        data = dict(parse_qsl(init_data, keep_blank_values=True))
        got = data.pop("hash", "")
        check = "\n".join(f"{k}={v}" for k, v in sorted(data.items()))
        secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
        calc = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(calc, got):
            return None
        if time.time() - int(data.get("auth_date", "0")) > max_age:
            return None
        return int(json.loads(data["user"])["id"])
    except Exception:
        return None


def _tok_key(token: str) -> bytes:
    return hashlib.sha256(("qq-web:" + token).encode()).digest()


def make_token(uid: int, token: str, ttl: int = 3 * 86400) -> str:
    """Подписанная ссылка-вход для браузера ПК (кнопка «Редактор для ПК» в боте)."""
    msg = f"{uid}:{int(time.time()) + ttl}"
    sig = hmac.new(_tok_key(token), msg.encode(), hashlib.sha256).hexdigest()[:32]
    return base64.urlsafe_b64encode(msg.encode()).decode().rstrip("=") + "." + sig


def check_token(tok: str, token: str):
    try:
        b, sig = tok.split(".")
        msg = base64.urlsafe_b64decode(b + "=" * (-len(b) % 4)).decode()
        good = hmac.new(_tok_key(token), msg.encode(), hashlib.sha256).hexdigest()[:32]
        uid, exp = msg.split(":")
        if hmac.compare_digest(good, sig) and int(exp) > time.time():
            return int(uid)
    except Exception:
        pass
    return None


def auth_uid(request: web.Request):
    """Кто пользователь: Telegram WebApp (initData) или ссылка из бота (X-Auth)."""
    tok = request.app["token"]
    return (check_init_data(request.headers.get("X-Init-Data", ""), tok)
            or check_token(request.headers.get("X-Auth", ""), tok))


async def run(*cmd):
    p = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.DEVNULL,
                                             stderr=asyncio.subprocess.PIPE)
    _, err = await p.communicate()
    if p.returncode != 0:
        raise RuntimeError(err.decode()[-400:])


FONT_BOLD = next((p for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                              "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf") if os.path.exists(p)), "")


def wm_overlay(layout: str, width: int, height: int, dark_text: bool):
    """Прозрачный слой с меткой в размер кадра. Накладывается на сервере, поэтому его нельзя убрать правкой страницы."""
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    if layout == "desktop":
        draw_wm(im, width / DW, dark_text)
    else:
        k = width / 1088
        ImageDraw.Draw(im).text((30 * k, 1045 * k), WATERMARK, font=_font(26 * k), anchor="lm",
                                fill=(28, 28, 28, 230) if dark_text else (238, 238, 238, 230))
    return im


def burn_png(data: bytes, dark_text: bool, layout: str = "phone") -> bytes:
    from PIL import Image
    im = Image.open(io.BytesIO(data)).convert("RGBA")
    im.alpha_composite(wm_overlay(layout, im.width, im.height, dark_text))
    b = io.BytesIO()
    im.convert("RGB").save(b, "PNG")
    return b.getvalue()


def _uid(request):
    return auth_uid(request)


async def api_me(request: web.Request):
    uid = _uid(request)
    if not uid:
        return web.json_response({"error": "open inside Telegram"}, status=403)
    u = store.get(uid)
    return web.json_response({**u, "wm_stars": WM_STARS, "sub_stars": SUB_STARS, "sub_days": SUB_DAYS})


async def api_invoice(request: web.Request):
    """Ссылка на оплату Stars (открывается через Telegram.WebApp.openInvoice)."""
    uid = _uid(request)
    if not uid:
        return web.json_response({"error": "open inside Telegram"}, status=403)
    kind = request.query.get("kind", "post")
    lang = store.get(uid)["lang"] or "ru"
    if kind == "sub":
        title, desc, amount = tr(lang, "inv_sub_t"), tr(lang, "inv_sub_d"), SUB_STARS
    else:
        kind, title, desc, amount = "post", tr(lang, "inv_post_t"), tr(lang, "inv_post_d"), WM_STARS
    link = await request.app["bot"].create_invoice_link(title=title, description=desc, payload=kind, provider_token="",
                                                         currency="XTR", prices=[LabeledPrice(label=title, amount=amount)])
    return web.json_response({"link": link})


LEGAL = {
 "privacy": {
  "ru": ("Политика конфиденциальности", [
   "Бот и сайт «QQ Theme Preview» делают превью тем Telegram. Ниже — какие данные мы обрабатываем.",
   "<b>Какие данные.</b> Telegram ID и язык интерфейса; записи об оплате звёздами (кому и когда выдан платный пост или подписка); "
   "файлы, которые ты присылаешь для превью: темы .attheme, фото, видео, стикеры, эмодзи.",
   "<b>Как используем.</b> Только чтобы собрать превью и анимацию и выдать оплаченные возможности. Файлы обрабатываются в памяти и во временных "
   "папках и не публикуются; эмодзи для редактора хранятся не дольше текущего сеанса (до 30 минут), настройки превью — пока бот не перезапущен.",
   "<b>Передача третьим лицам.</b> Мы не продаём и не передаём данные. Сообщения и платежи проходят через Telegram, "
   "бот размещён на хостинге Railway.",
   "<b>Хранение и удаление.</b> Telegram ID, язык и записи об оплате хранятся, пока работает сервис. Чтобы удалить данные, напиши в поддержку.",
   "Если политика изменится, новая версия появится на этой странице."]),
  "en": ("Privacy Policy", [
   "The “QQ Theme Preview” bot and site make Telegram theme previews. Here is what data we process.",
   "<b>What data.</b> Your Telegram ID and interface language; Stars payment records (who got a paid post or subscription and when); "
   "files you send to build a preview: .attheme themes, photos, videos, stickers, emoji.",
   "<b>How we use it.</b> Only to build the preview and animation and to provide paid features. Files are processed in memory and temporary "
   "folders and are not published; editor emoji are kept no longer than the current session (up to 30 minutes), preview settings until the bot restarts.",
   "<b>Third parties.</b> We don’t sell or share data. Messages and payments go through Telegram; the bot is hosted on Railway.",
   "<b>Storage and deletion.</b> Telegram ID, language and payment records are kept while the service runs. To delete your data, contact support.",
   "If the policy changes, the new version will appear on this page."])},
 "terms": {
  "ru": ("Пользовательское соглашение", [
   "Пользуясь ботом и сайтом «QQ Theme Preview», ты соглашаешься с этими условиями.",
   "<b>Сервис.</b> Делаем превью тем Telegram: картинку и анимацию. Сервис предоставляется «как есть», без гарантий бесперебойной работы.",
   "<b>Твой контент.</b> Ты отвечаешь за файлы, которые загружаешь, и подтверждаешь, что вправе их использовать. "
   "Запрещён незаконный контент и контент, нарушающий чужие права.",
   f"<b>Метка и оплата.</b> На превью стоит метка @{{wm}}. Её можно убрать за {WM_STARS} звёзд Telegram на один пост "
   f"(оплаченный пост сохраняется, пока результат не отправлен) или по подписке за {SUB_STARS} звёзд на {SUB_DAYS} дн. "
   "Подписка — разовый платёж без автопродления.",
   "<b>Возвраты.</b> Оплата звёздами проходит через Telegram. Если что-то не сработало, напиши в поддержку — разберёмся и при необходимости вернём звёзды.",
   "<b>Изменения.</b> Условия и цены могут меняться; актуальная версия — на этой странице. Поддержка — @Luvkryacan."]),
  "en": ("Terms of Service", [
   "By using the “QQ Theme Preview” bot and site you agree to these terms.",
   "<b>Service.</b> We make Telegram theme previews: an image and an animation. The service is provided “as is”, without uptime guarantees.",
   "<b>Your content.</b> You are responsible for the files you upload and confirm you have the right to use them. "
   "Illegal content and content that infringes others’ rights is prohibited.",
   f"<b>Mark and payment.</b> Previews carry the @{{wm}} mark. It can be removed for {WM_STARS} Telegram Stars per post "
   f"(a paid post is kept until the result is sent) or with a {SUB_STARS}-Star subscription for {SUB_DAYS} days. "
   "The subscription is a one-time payment with no auto-renewal.",
   "<b>Refunds.</b> Payments are made in Stars through Telegram. If something didn’t work, contact support and we’ll sort it out and refund the Stars if needed.",
   "<b>Changes.</b> Terms and prices may change; the current version is on this page. Support: @Luvkryacan."])},
}


async def legal(request: web.Request):
    kind = request.match_info["kind"]
    lang = request.query.get("lang", "ru")
    lang = lang if lang in ("ru", "en") else "ru"
    title, paras = LEGAL[kind][lang]
    body = "".join(f"<p>{p.replace('{wm}', WATERMARK.lstrip('@'))}</p>" for p in paras)
    html = (f"<!doctype html><html lang='{lang}'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{title}</title><style>body{{margin:0;background:#121212;color:#eee;font:16px/1.55 system-ui,sans-serif}}"
            f"main{{max-width:720px;margin:0 auto;padding:28px 18px 60px}}h1{{font-size:22px}}a{{color:#e8473d}}"
            f"p{{color:#d8d8d8}}</style><main><h1>{title}</h1>{body}"
            f"<p><a href='/privacy?lang={lang}'>{LEGAL['privacy'][lang][0]}</a> · <a href='/terms?lang={lang}'>{LEGAL['terms'][lang][0]}</a></p></main>")
    return web.Response(text=html, content_type="text/html")


def base_url(request: web.Request) -> str:
    if WEBAPP_URL:
        return WEBAPP_URL
    proto = request.headers.get("X-Forwarded-Proto", request.scheme)
    return f"{proto}://{request.host}"


async def landing(request: web.Request):
    lang = "en" if request.path.rstrip("/") == "/en" else "ru"
    if lang == "ru" and request.query.get("t"):     # старые ссылки «Редактор для ПК» вели на корень
        raise web.HTTPFound("/editor?t=" + request.query["t"])
    verify = "".join(f'<meta name="{n}" content="{os.getenv(env)}">' for n, env in (
        ("google-site-verification", "GOOGLE_VERIFY"), ("yandex-verification", "YANDEX_VERIFY"),
        ("msvalidate.01", "BING_VERIFY")) if os.getenv(env))
    html = render_landing(lang, base_url(request), request.app.get("bot_username"), SUPPORT_URL, CH_TG, CH_MAIN, verify)
    return web.Response(text=html, content_type="text/html", headers={"Cache-Control": "public, max-age=600"})


async def robots(request: web.Request):
    b = base_url(request)
    return web.Response(text=f"User-agent: *\nAllow: /\nDisallow: /api/\nSitemap: {b}/sitemap.xml\n", content_type="text/plain")


async def sitemap(request: web.Request):
    b = base_url(request)
    urls = ["/", "/en", "/editor", "/privacy?lang=ru", "/privacy?lang=en", "/terms?lang=ru", "/terms?lang=en"]
    body = "".join(f"<url><loc>{b}{u.replace('&', '&amp;')}</loc></url>" for u in urls)
    return web.Response(text=f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{body}</urlset>',
                        content_type="application/xml")


async def index(request):
    return web.FileResponse(os.path.join(STATIC, "index.html"))


def _png_b64(im):
    b = io.BytesIO()
    im.save(b, "PNG", optimize=False)
    return "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()


async def _theme_opts(request: web.Request):
    """theme, send, avatar, wallpaper из формы; без темы — последняя тема пользователя, иначе нейтральная."""
    from PIL import Image
    theme, send, avatar, wall = None, None, None, None
    if request.content_type.startswith("multipart"):
        form = await request.post()
        f = form.get("theme")
        if f is not None and hasattr(f, "file"):
            raw = f.file.read()
            try:
                theme = Theme.from_tdesktop(raw, "theme") if Theme.is_tdesktop(raw) else Theme(raw, "theme")
            except Exception:
                theme = None
        if "send" in form:
            send = str(form.get("send")) == "1"
        for key in ("wallpaper", "avatar"):
            fld = form.get(key)
            if fld is not None and hasattr(fld, "file"):
                try:
                    im = Image.open(io.BytesIO(fld.file.read())).convert("RGB")
                except Exception:
                    im = None
                if key == "wallpaper":
                    wall = im
                else:
                    avatar = im
    st = {}
    if theme is None:
        uid = auth_uid(request)
        st = request.app["pending"].get(uid, {}) if uid else {}
        theme = st.get("theme")
    if theme is None:
        theme = default_theme()
    if len(theme.colors) < 5:
        return None
    return (theme, bool(st.get("send", False)) if send is None else send,
            avatar if avatar is not None else st.get("avatar"), wall if wall is not None else st.get("wallpaper"))


async def api_phones(request: web.Request):
    """Две «картинки телефонов» по теме. Необязательно: send=1, avatar=<файл>, wallpaper=<файл>."""
    o = await _theme_opts(request)
    if o is None:
        return web.json_response({"error": "no theme"}, status=400)
    theme, send, avatar, wall = o

    def work():
        L, R = Scene(theme, None, avatar, send, wall).phone_images()
        return {"left": _png_b64(L), "right": _png_b64(R), "w": L.width, "h": L.height,
                "w2": R.width, "h2": R.height}
    async with sem:
        return web.json_response(await asyncio.to_thread(work))


async def api_desktop(request: web.Request):
    """Окно десктопной версии по теме (PNG окна 2x)."""
    o = await _theme_opts(request)
    if o is None:
        return web.json_response({"error": "no theme"}, status=400)
    theme, send, avatar, wall = o

    def work():
        sc = DesktopScene(theme, None, avatar, send, wall, watermark=False)
        return {"win": _png_b64(sc.win), "w": sc.win.width, "h": sc.win.height}
    async with sem:
        return web.json_response(await asyncio.to_thread(work))


async def api_send(request: web.Request):
    """Принимает запись из редактора. kind=video → mp4 (с зацикливанием), kind=photo → png."""
    app = request.app
    form = await request.post()
    f = form.get("file")
    if f is None or not hasattr(f, "file"):
        return web.json_response({"error": "no file"}, status=400)
    kind = form.get("kind", "video")
    mode = form.get("mode", "send")  # send | download
    uid = auth_uid(request)
    if mode == "send" and not uid:
        return web.json_response({"error": "open inside Telegram"}, status=403)
    data = f.file.read()

    try:
        intro = max(0.0, min(float(form.get("intro", 1.2)), 10.0))
        total = max(0.5, min(float(form.get("total", 6)), 30.0))
        seconds = int(max(1, min(float(form.get("seconds", 59)), 59)))
    except ValueError:
        return web.json_response({"error": "bad params"}, status=400)

    # метка: убрать можно только по подписке или оплаченному посту (проверяется здесь, а не в браузере);
    # кредит списывается ПОСЛЕ успешной отправки/выдачи — если пользователь закрыл страницу, он сохраняется
    remove, use_credit = False, False
    if str(form.get("nowm", "0")) == "1" and uid:
        u = store.get(uid)
        if u["sub_active"]:
            remove = True
        elif u["credits"] > 0:
            remove, use_credit = True, True
    dark_text = str(form.get("wmc", "light")) == "dark"
    fmt = "gif" if str(form.get("fmt", "mp4")) == "gif" and kind != "photo" else "mp4"
    if fmt == "gif":
        seconds = total        # GIF зациклен сам: одна запись, без растягивания до 59 с
    layout = "desktop" if str(form.get("layout", "phone")) == "desktop" else "phone"
    try:
        out_w = max(64, min(int(float(form.get("w", 720))), 2560))
        out_h = max(64, min(int(float(form.get("h", out_w))), 2560))
    except ValueError:
        return web.json_response({"error": "bad size"}, status=400)
    out_w, out_h = out_w + out_w % 2, out_h + out_h % 2

    async with sem:
        if kind == "photo":
            if not remove:
                data = await asyncio.to_thread(burn_png, data, dark_text, layout)
            if mode == "download":
                resp = web.Response(body=data, content_type="image/png")
            else:
                await app["bot"].send_photo(uid, BufferedInputFile(data, "preview.png"))
                await app["bot"].send_document(uid, BufferedInputFile(data, "preview.png"))
                resp = web.json_response({"ok": True})
            if use_credit:
                store.consume_credit(uid)
            return resp

        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "src.bin")
            open(src, "wb").write(data)
            enc = ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", "-preset", "faster",
                   "-profile:v", "high", "-colorspace", "bt709", "-g", "30", "-an"]
            wm_path = None
            if not remove:   # метка — отдельным PNG-слоем поверх кадра (ffmpeg overlay)
                wm_path = os.path.join(tmp, "wm.png")
                await asyncio.to_thread(lambda: wm_overlay(layout, out_w, out_h, dark_text).save(wm_path))

            def conv(*pre):
                """входы + фильтры: scale и (если нужно) overlay метки"""
                if wm_path:
                    return ["-i", src, "-loop", "1", "-i", wm_path, *pre, "-filter_complex",
                            f"[0:v]fps=30,scale={out_w}:{out_h}:flags=lanczos[v];[v][1:v]overlay=0:0:shortest=1,format=yuv420p"]
                return ["-i", src, *pre, "-vf", f"fps=30,scale={out_w}:{out_h}:flags=lanczos,format=yuv420p"]
            out = os.path.join(tmp, "out.mp4")
            tail = total - intro
            if seconds <= total + 0.2 or tail < 0.4:
                await run("ffmpeg", "-y", "-v", "error", *conv("-t", str(seconds)), *enc, "-movflags", "+faststart", out)
            else:
                head, tl = os.path.join(tmp, "h.mp4"), os.path.join(tmp, "t.mp4")
                await run("ffmpeg", "-y", "-v", "error", *conv("-t", f"{intro:.3f}"), *enc, head)
                await run("ffmpeg", "-y", "-v", "error", *conv("-ss", f"{intro:.3f}", "-t", f"{tail:.3f}"), *enc, tl)
                k = int(math.ceil((seconds - intro) / tail)) + 1
                lst = os.path.join(tmp, "l.txt")
                open(lst, "w").write(f"file '{head}'\n" + f"file '{tl}'\n" * k)
                await run("ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst,
                          "-t", str(seconds), "-c", "copy", "-movflags", "+faststart", out)
            if fmt == "gif":
                from render import mp4_to_gif
                gif = os.path.join(tmp, "out.gif")
                await asyncio.to_thread(mp4_to_gif, out, gif, 960 if layout == "desktop" else 720)
                if mode == "download":
                    resp = web.Response(body=open(gif, "rb").read(), content_type="image/gif")
                else:
                    await app["bot"].send_document(uid, FSInputFile(gif, "preview.gif"))
                    resp = web.json_response({"ok": True})
            elif mode == "download":
                resp = web.Response(body=open(out, "rb").read(), content_type="video/mp4")
            else:
                await app["bot"].send_video(uid, FSInputFile(out, "preview.mp4"), width=out_w, height=out_h,
                                            duration=int(seconds), supports_streaming=True)
                resp = web.json_response({"ok": True})
            if use_credit:
                store.consume_credit(uid)
            return resp


async def start_web(bot, token, pending, bot_username=None):
    app = web.Application(client_max_size=MAX_BODY)
    app["bot"], app["token"], app["pending"], app["bot_username"] = bot, token, pending, bot_username
    app.router.add_get("/", landing)
    app.router.add_get("/en", landing)
    app.router.add_get("/editor", index)
    app.router.add_get("/robots.txt", robots)
    app.router.add_get("/sitemap.xml", sitemap)
    app.router.add_get("/healthz", lambda r: web.Response(text="ok"))
    app.router.add_post("/api/phones", api_phones)
    app.router.add_post("/api/desktop", api_desktop)
    app.router.add_post("/api/send", api_send)
    app.router.add_get("/api/emoji", api_emoji)
    app.router.add_get("/api/me", api_me)
    app.router.add_get("/api/invoice", api_invoice)
    app.router.add_get(r"/{kind:privacy|terms}", legal)
    app.router.add_static("/static", STATIC)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.getenv("PORT", "8080"))
    await web.TCPSite(runner, "0.0.0.0", port).start()
    logging.info("web on :%s", port)
    return runner
