"""Получение файла темы по прямой ссылке (https://…/theme.attheme, GitHub blob/raw и т.п.)."""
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

URL_RE = re.compile(r"https?://[^\s<>\"']+", re.I)


class ThemeFetchError(Exception):
    """key — ключ текста в i18n (показывается пользователю на его языке)."""

    def __init__(self, key: str, **kw):
        super().__init__(key)
        self.key, self.kw = key, kw


def find_theme_link(text: str):
    """→ ('url', url) | None"""
    if not text:
        return None
    for u in URL_RE.findall(text):
        u = u.rstrip(".,;:)!?»")
        path = urlparse(u).path.lower()
        if path.endswith((".attheme", ".tdesktop-theme", ".tdesktop-palette")) or "raw.githubusercontent.com" in u or "gist.githubusercontent.com" in u:
            return "url", u
        if "github.com" in u and "/blob/" in path and path.endswith((".attheme", ".tdesktop-theme")):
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
        raise ThemeFetchError("fe_dns")
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if not ip.is_global:
            raise ThemeFetchError("fe_private")


async def theme_from_url(url: str):
    """→ (bytes, title). До 3 редиректов, лимит 5 МБ, таймаут 20 с."""
    url = _github_raw(url)
    timeout = aiohttp.ClientTimeout(total=20)
    async with aiohttp.ClientSession(timeout=timeout, headers={"User-Agent": "attheme-preview-bot"}) as s:
        for _ in range(4):
            p = urlparse(url)
            if p.scheme not in ("http", "https") or not p.hostname:
                raise ThemeFetchError("fe_weird")
            await _check_host(p.hostname)
            try:
                async with s.get(url, allow_redirects=False) as r:
                    if r.status in (301, 302, 303, 307, 308) and r.headers.get("Location"):
                        url = str(r.url.join(URL(r.headers["Location"])))
                        continue
                    if r.status != 200:
                        raise ThemeFetchError("fe_status", s=r.status)
                    if (r.content_length or 0) > MAX_BYTES:
                        raise ThemeFetchError("fe_big")
                    buf = bytearray()
                    async for chunk in r.content.iter_chunked(64 * 1024):
                        buf += chunk
                        if len(buf) > MAX_BYTES:
                            raise ThemeFetchError("fe_big")
                    name = unquote(os.path.basename(urlparse(url).path)) or "theme"
                    title = re.sub(r"\.(attheme|tdesktop-theme|tdesktop-palette)$", "", name, flags=re.I).replace("_", " ").strip() or "theme"
                    return bytes(buf), title
            except asyncio.TimeoutError:
                raise ThemeFetchError("fe_timeout")
            except aiohttp.ClientError:
                raise ThemeFetchError("fe_download")
        raise ThemeFetchError("fe_redirects")
