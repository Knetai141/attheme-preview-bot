"""Получение .attheme по ссылке: прямая ссылка на файл или t.me/addtheme/<slug> (нужна user-сессия Telethon)."""
import asyncio
import ipaddress
import logging
import os
import re
import socket
from urllib.parse import unquote, urlparse

import aiohttp
from yarl import URL

MAX_BYTES = 5 * 1024 * 1024
ALLOW_PRIVATE = os.getenv("ALLOW_PRIVATE_URLS") == "1"   # только для локальных тестов

ADDTHEME_RE = re.compile(
    r"(?:https?://)?(?:t\.me|telegram\.me|telegram\.dog)/addtheme/([A-Za-z0-9_\-]+)"
    r"|tg://addtheme\?slug=([A-Za-z0-9_\-]+)", re.I)
URL_RE = re.compile(r"https?://[^\s<>\"']+", re.I)


class ThemeFetchError(Exception):
    """Сообщение можно показывать пользователю."""


def find_theme_link(text: str):
    """→ ('slug', slug) | ('url', url) | None"""
    if not text:
        return None
    m = ADDTHEME_RE.search(text)
    if m:
        return "slug", m.group(1) or m.group(2)
    for u in URL_RE.findall(text):
        u = u.rstrip(".,;:)!?»")
        path = urlparse(u).path.lower()
        if path.endswith(".attheme") or "raw.githubusercontent.com" in u or "gist.githubusercontent.com" in u:
            return "url", u
        if "github.com" in u and "/blob/" in path and path.endswith(".attheme"):
            return "url", u
    return None


def _github_raw(url: str) -> str:
    p = urlparse(url)
    if p.netloc.lower() in ("github.com", "www.github.com"):
        m = re.match(r"^/([^/]+)/([^/]+)/(?:blob|raw)/(.+)$", p.path)
        if m:
            return f"https://raw.githubusercontent.com/{m.group(1)}/{m.group(2)}/{m.group(3)}"
    return url


async def _check_host(host: str):
    """Защита от SSRF: только публичные адреса."""
    if ALLOW_PRIVATE:
        return
    try:
        infos = await asyncio.get_running_loop().getaddrinfo(host, None, type=socket.SOCK_STREAM)
    except OSError:
        raise ThemeFetchError("Не могу открыть ссылку (домен не найден).")
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if not ip.is_global:
            raise ThemeFetchError("Эта ссылка не подходит.")


async def theme_from_url(url: str):
    """→ (bytes, title). До 3 редиректов, лимит 5 МБ, таймаут 20 с."""
    url = _github_raw(url)
    timeout = aiohttp.ClientTimeout(total=20)
    async with aiohttp.ClientSession(timeout=timeout, headers={"User-Agent": "attheme-preview-bot"}) as s:
        for _ in range(4):
            p = urlparse(url)
            if p.scheme not in ("http", "https") or not p.hostname:
                raise ThemeFetchError("Ссылка выглядит странно.")
            await _check_host(p.hostname)
            try:
                async with s.get(url, allow_redirects=False) as r:
                    if r.status in (301, 302, 303, 307, 308) and r.headers.get("Location"):
                        url = str(r.url.join(URL(r.headers["Location"])))
                        continue
                    if r.status != 200:
                        raise ThemeFetchError(f"Сервер ответил {r.status}.")
                    if (r.content_length or 0) > MAX_BYTES:
                        raise ThemeFetchError("Файл слишком большой (макс. 5 МБ).")
                    buf = bytearray()
                    async for chunk in r.content.iter_chunked(64 * 1024):
                        buf += chunk
                        if len(buf) > MAX_BYTES:
                            raise ThemeFetchError("Файл слишком большой (макс. 5 МБ).")
                    name = unquote(os.path.basename(urlparse(url).path)) or "theme"
                    title = re.sub(r"\.attheme$", "", name, flags=re.I).replace("_", " ").strip() or "theme"
                    return bytes(buf), title
            except asyncio.TimeoutError:
                raise ThemeFetchError("Ссылка слишком долго отвечает.")
            except aiohttp.ClientError:
                raise ThemeFetchError("Не получилось скачать по ссылке.")
        raise ThemeFetchError("Слишком много перенаправлений.")


# ---------- t.me/addtheme/<slug> через user-сессию (account.getTheme доступен только пользователям) ----------
_client = None


async def start_cloud():
    """Подключает Telethon, если заданы TG_API_ID / TG_API_HASH / TG_SESSION (StringSession)."""
    global _client
    api_id, api_hash, sess = os.getenv("TG_API_ID"), os.getenv("TG_API_HASH"), os.getenv("TG_SESSION")
    if not (api_id and api_hash and sess):
        logging.info("cloud themes: TG_API_ID/TG_API_HASH/TG_SESSION не заданы — ссылки t.me/addtheme отключены")
        return
    try:
        from telethon import TelegramClient
        from telethon.sessions import StringSession
        c = TelegramClient(StringSession(sess), int(api_id), api_hash)
        await c.connect()
        if not await c.is_user_authorized():
            logging.error("cloud themes: сессия не авторизована")
            await c.disconnect()
            return
        _client = c
        logging.info("cloud themes: ok")
    except Exception:
        logging.exception("cloud themes: не удалось запустить Telethon")


async def stop_cloud():
    if _client:
        await _client.disconnect()


def cloud_enabled() -> bool:
    return _client is not None


async def theme_from_slug(slug: str):
    if _client is None:
        raise ThemeFetchError("Ссылки t.me/addtheme пока не включены. Пришли сам файл .attheme или прямую ссылку на него.")
    from telethon.tl.functions.account import GetThemeRequest
    from telethon.tl.types import InputThemeSlug
    try:
        th = await _client(GetThemeRequest(format="android", theme=InputThemeSlug(slug=slug)))
    except Exception as e:
        if "THEME_SLUG_INVALID" in str(e) or "THEME_INVALID" in str(e):
            raise ThemeFetchError("Не нашёл такую тему по ссылке.")
        logging.exception("getTheme failed")
        raise ThemeFetchError("Не получилось получить тему из Telegram.")
    if not getattr(th, "document", None):
        raise ThemeFetchError("У этой темы нет файла .attheme (это тема только с настройками цветов). "
                              "Пришли файл .attheme.")
    data = await _client.download_media(th.document, file=bytes)
    return data, (th.title or slug)
