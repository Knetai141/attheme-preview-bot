"""Эмодзи/стикеры из чата → данные для редактора."""
import asyncio
import io
import math
import os
import re
import tempfile

from PIL import Image, ImageDraw, ImageFont

EMOJI_RE = re.compile(
    r"[\U0001F000-\U0001FAFF\u2190-\u21FF\u2300-\u23FF\u2600-\u27BF\u2B00-\u2BFF\u00a9\u00ae\u203c\u2049\u2122]"
    r"[\U0001F3FB-\U0001F3FF]?\ufe0f?"
    r"(?:\u200d[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF][\U0001F3FB-\U0001F3FF]?\ufe0f?)*")
NOTO = ["/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf", "/usr/share/fonts/noto/NotoColorEmoji.ttf"]
_anim_map: dict | None = None


def norm(e: str) -> str:
    return e.replace("\ufe0f", "")


def custom_ids(text_entities):
    out = []
    for e in text_entities or []:
        if e.type == "custom_emoji" and e.custom_emoji_id not in out:
            out.append(e.custom_emoji_id)
    return out[:8]


def unicode_emojis(text: str, entities):
    b = bytearray((text or "").encode("utf-16-le"))
    for e in entities or []:
        if e.type == "custom_emoji":
            b[e.offset * 2:(e.offset + e.length) * 2] = b"\x00\x00" * e.length
    t = b.decode("utf-16-le", "ignore")
    seen, out = set(), []
    for m in EMOJI_RE.finditer(t):
        k = norm(m.group(0))
        if k not in seen:
            seen.add(k)
            out.append(m.group(0))
    return out[:8]


async def animated_map(bot):
    """Готовые анимированные эмодзи Telegram (набор AnimatedEmojies): эмодзи → Sticker."""
    global _anim_map
    if _anim_map is None:
        try:
            st = await bot.get_sticker_set("AnimatedEmojies")
            _anim_map = {norm(s.emoji): s for s in st.stickers if s.emoji}
        except Exception:
            _anim_map = {}
    return _anim_map


async def file_bytes(bot, file_id) -> bytes:
    buf = io.BytesIO()
    await bot.download(file_id, destination=buf)
    return buf.getvalue()


def render_static(ch: str):
    """Фолбэк: статичная картинка эмодзи шрифтом Noto Color Emoji (если он есть)."""
    path = next((p for p in NOTO if os.path.exists(p)), None)
    if not path:
        return None
    try:
        f = ImageFont.truetype(path, 109)
        im = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((80, 80), ch, font=f, embedded_color=True, anchor="mm")
        im = im.resize((320, 320), Image.LANCZOS)
        b = io.BytesIO()
        im.save(b, "PNG")
        return b.getvalue()
    except Exception:
        return None


async def _run(*cmd):
    p = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
    out, err = await p.communicate()
    if p.returncode != 0:
        raise RuntimeError(err.decode()[-300:])
    return out.decode().strip()


async def video_to_sprite(data: bytes, fps: int = 12, max_frames: int = 36, size: int = 160):
    """webm-стикер → горизонтальная лента кадров PNG (с прозрачностью). → (png, frames, fps)."""
    with tempfile.TemporaryDirectory() as tmp:
        src, out = os.path.join(tmp, "in.webm"), os.path.join(tmp, "s.png")
        open(src, "wb").write(data)
        try:
            dur = float(await _run("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", src))
        except Exception:
            dur = 3.0
        n = max(1, min(max_frames, math.ceil(dur * fps)))
        vf = (f"fps={fps},scale={size}:{size}:force_original_aspect_ratio=decrease,format=rgba,"
              f"pad={size}:{size}:(ow-iw)/2:(oh-ih)/2:color=black@0,tile={n}x1:color=black@0")
        await _run("ffmpeg", "-y", "-v", "error", "-c:v", "libvpx-vp9", "-i", src, "-vf", vf, "-frames:v", "1", out)
        return open(out, "rb").read(), n, fps
