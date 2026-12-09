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
from aiogram.types import BufferedInputFile, FSInputFile

from attheme import Theme, default_theme
from render import Scene

STATIC = os.path.join(os.path.dirname(__file__), "static")
MAX_BODY = 40 * 1024 * 1024
EMOJI: dict = {}   # uid -> {"seq": int, "items": [...]}  (последние 8 эмодзи пользователя)


def add_emoji(uid: int, name: str, kind: str, data: bytes, **meta) -> int:
    st = EMOJI.setdefault(uid, {"seq": 0, "items": []})
    st["seq"] += 1
    st["items"].append({"id": st["seq"], "name": name, "kind": kind,
                        "b64": base64.b64encode(data).decode(), **meta})
    del st["items"][:-8]
    return st["seq"]


async def api_emoji(request: web.Request):
    uid = check_init_data(request.headers.get("X-Init-Data", ""), request.app["token"])
    if not uid:
        return web.json_response({"error": "open inside Telegram"}, status=403)
    try:
        after = int(request.query.get("after", "0"))
    except ValueError:
        after = 0
    st = EMOJI.get(uid, {"seq": 0, "items": []})
    return web.json_response({"items": [i for i in st["items"] if i["id"] > after], "last": st["seq"]})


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


async def run(*cmd):
    p = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.DEVNULL,
                                             stderr=asyncio.subprocess.PIPE)
    _, err = await p.communicate()
    if p.returncode != 0:
        raise RuntimeError(err.decode()[-400:])


async def index(request):
    return web.FileResponse(os.path.join(STATIC, "index.html"))


def _png_b64(im):
    b = io.BytesIO()
    im.save(b, "PNG", optimize=False)
    return "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()


async def api_phones(request: web.Request):
    """Две «картинки телефонов» по .attheme (файл или последняя тема пользователя).
    Необязательно: send=1 (кнопка «отправить» вместо микрофона), avatar=<файл> (аватарка в шапке чата)."""
    from PIL import Image
    theme, send, avatar, wall = None, None, None, None
    if request.content_type.startswith("multipart"):
        form = await request.post()
        f = form.get("theme")
        if f is not None and hasattr(f, "file"):
            theme = Theme(f.file.read(), "theme")
        if "send" in form:
            send = str(form.get("send")) == "1"
        wf = form.get("wallpaper")
        if wf is not None and hasattr(wf, "file"):
            try:
                wall = Image.open(io.BytesIO(wf.file.read())).convert("RGB")
            except Exception:
                wall = None
        a = form.get("avatar")
        if a is not None and hasattr(a, "file"):
            try:
                avatar = Image.open(io.BytesIO(a.file.read())).convert("RGB")
            except Exception:
                avatar = None
    st = {}
    if theme is None:
        uid = check_init_data(request.headers.get("X-Init-Data", ""), request.app["token"])
        st = request.app["pending"].get(uid, {}) if uid else {}
        theme = st.get("theme")
    if theme is None:
        theme = default_theme()   # без темы — нейтральная тёмная (обои/аватарка/кнопка всё равно можно задать)
    if len(theme.colors) < 5:
        return web.json_response({"error": "no theme"}, status=400)
    if send is None:
        send = bool(st.get("send", False))
    if avatar is None:
        avatar = st.get("avatar")
    if wall is None:
        wall = st.get("wallpaper")

    def work():
        L, R = Scene(theme, None, avatar, send, wall).phone_images()
        return {"left": _png_b64(L), "right": _png_b64(R), "w": L.width, "h": L.height,
                "w2": R.width, "h2": R.height}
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
    uid = check_init_data(request.headers.get("X-Init-Data", ""), app["token"])
    if mode == "send" and not uid:
        return web.json_response({"error": "open inside Telegram"}, status=403)
    data = f.file.read()

    try:
        intro = max(0.0, min(float(form.get("intro", 1.2)), 10.0))
        total = max(0.5, min(float(form.get("total", 6)), 30.0))
        seconds = int(max(1, min(float(form.get("seconds", 59)), 59)))
    except ValueError:
        return web.json_response({"error": "bad params"}, status=400)

    async with sem:
        if kind == "photo":
            if mode == "download":
                return web.Response(body=data, content_type="image/png")
            await app["bot"].send_photo(uid, BufferedInputFile(data, "preview.png"))
            await app["bot"].send_document(uid, BufferedInputFile(data, "preview.png"))
            return web.json_response({"ok": True})

        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "src.bin")
            open(src, "wb").write(data)
            enc = ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "25", "-preset", "veryfast",
                   "-g", "30", "-an"]
            vf = "fps=30,scale=720:720:flags=lanczos,format=yuv420p"
            out = os.path.join(tmp, "out.mp4")
            tail = total - intro
            if seconds <= total + 0.2 or tail < 0.4:
                await run("ffmpeg", "-y", "-v", "error", "-i", src, "-t", str(seconds), "-vf", vf,
                          *enc, "-movflags", "+faststart", out)
            else:
                head, tl = os.path.join(tmp, "h.mp4"), os.path.join(tmp, "t.mp4")
                await run("ffmpeg", "-y", "-v", "error", "-i", src, "-t", f"{intro:.3f}", "-vf", vf, *enc, head)
                await run("ffmpeg", "-y", "-v", "error", "-i", src, "-ss", f"{intro:.3f}", "-t", f"{tail:.3f}",
                          "-vf", vf, *enc, tl)
                k = int(math.ceil((seconds - intro) / tail)) + 1
                lst = os.path.join(tmp, "l.txt")
                open(lst, "w").write(f"file '{head}'\n" + f"file '{tl}'\n" * k)
                await run("ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst,
                          "-t", str(seconds), "-c", "copy", "-movflags", "+faststart", out)
            if mode == "download":
                body = open(out, "rb").read()
                return web.Response(body=body, content_type="video/mp4")
            await app["bot"].send_animation(uid, FSInputFile(out, "preview.mp4"), width=720, height=720,
                                            duration=seconds)
    return web.json_response({"ok": True})


async def start_web(bot, token, pending):
    app = web.Application(client_max_size=MAX_BODY)
    app["bot"], app["token"], app["pending"] = bot, token, pending
    app.router.add_get("/", index)
    app.router.add_get("/healthz", lambda r: web.Response(text="ok"))
    app.router.add_post("/api/phones", api_phones)
    app.router.add_post("/api/send", api_send)
    app.router.add_get("/api/emoji", api_emoji)
    app.router.add_static("/static", STATIC)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.getenv("PORT", "8080"))
    await web.TCPSite(runner, "0.0.0.0", port).start()
    logging.info("web on :%s", port)
    return runner
