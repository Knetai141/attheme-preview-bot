"""Парсер .attheme (Telegram Android theme)."""
import io
import re

from PIL import Image

DEFAULTS = {
    "windowBackgroundWhite": 0xFFFFFFFF,
    "chat_wallpaper": 0xFFDBDDBB,
    "actionBarDefault": 0xFF527DA3,
    "actionBarDefaultTitle": 0xFFFFFFFF,
    "actionBarDefaultIcon": 0xFFFFFFFF,
    "chat_inBubble": 0xFFFFFFFF,
    "chat_outBubble": 0xFFEEFFDE,
    "chat_messageTextIn": 0xFF000000,
    "chat_messageTextOut": 0xFF000000,
    "chat_inTimeText": 0xFFA1AAB3,
    "chat_outTimeText": 0xFF6DC264,
    "chat_outSentCheck": 0xFF5DC456,
    "chat_inAudioProgress": 0xFFFFFFFF,
    "chat_outAudioProgress": 0xFFFFFFFF,
    "chat_inFileProgress": 0xFF40A7E3,
    "chat_outFileProgress": 0xFF55AB4F,
    "chat_inAudioSeekbar": 0xFFE4EAF0,
    "chat_inAudioSeekbarFill": 0xFF40A7E3,
    "chat_outAudioSeekbar": 0xFFBBE3AC,
    "chat_outAudioSeekbarFill": 0xFF78C272,
    "chat_inFileNameText": 0xFF000000,
    "chat_inFileInfoText": 0xFFA1AAB3,
    "chat_inReactionButtonBackground": 0x2240A7E3,
    "chat_inReactionButtonText": 0xFF40A7E3,
    "chat_messagePanelBackground": 0xFFFFFFFF,
    "chat_messagePanelHint": 0xFFA4A4A4,
    "chat_messagePanelIcons": 0xFF8A8A8A,
    "chat_messagePanelSend": 0xFF62A0D6,
    "chat_messagePanelVoiceBackground": 0xFF5B9BD5,
    "chats_name": 0xFF000000,
    "chats_message": 0xFF8A8A8A,
    "chats_date": 0xFF999999,
    "chats_unreadCounter": 0xFF4DCD5E,
    "chats_unreadCounterMuted": 0xFFC6C9CC,
    "chats_unreadCounterText": 0xFFFFFFFF,
    "chats_verifiedBackground": 0xFF40A7E3,
    "chats_sentCheck": 0xFF4DCD5E,
    "chats_onlineCircle": 0xFF4DCD5E,
    "chats_muteIcon": 0xFFB6B6B6,
    "chats_actionButtonBackground": 0xFF40A7E3,
    "chats_actionIcon": 0xFFFFFFFF,
    "chats_pinnedOverlay": 0x0A000000,
    "divider": 0xFFE0E0E0,
    "avatar_text": 0xFFFFFFFF,
    "avatar_backgroundRed": 0xFFE56555,
    "avatar_backgroundOrange": 0xFFF28C48,
    "avatar_backgroundViolet": 0xFF8E85EE,
    "avatar_backgroundGreen": 0xFF76C84D,
    "avatar_backgroundCyan": 0xFF5FBED5,
    "avatar_backgroundBlue": 0xFF549CDD,
    "avatar_backgroundPink": 0xFFF2749A,
}


def _parse_value(v: str):
    v = v.strip()
    if v.startswith("#"):
        h = v[1:]
        if len(h) == 6:
            h = "FF" + h
        return int(h, 16)
    return int(v) & 0xFFFFFFFF


# ключи Telegram Desktop (.tdesktop-theme) → ключи Android, которыми пользуется рендер
TDESKTOP_MAP = {
    "windowBg": ["windowBackgroundWhite", "chat_wallpaper"], "dialogsBg": ["windowBackgroundWhite"],
    "titleBg": ["actionBarDefault"], "titleFg": ["actionBarDefaultTitle", "actionBarDefaultIcon"],
    "windowFg": ["chats_name"], "dialogsNameFg": ["chats_name"], "dialogsTextFg": ["chats_message"],
    "dialogsDateFg": ["chats_date"], "dialogsUnreadBg": ["chats_unreadCounter"],
    "dialogsUnreadBgMuted": ["chats_unreadCounterMuted"], "dialogsUnreadFg": ["chats_unreadCounterText"],
    "msgInBg": ["chat_inBubble"], "msgOutBg": ["chat_outBubble"], "historyTextInFg": ["chat_messageTextIn"],
    "historyTextOutFg": ["chat_messageTextOut"], "msgInDateFg": ["chat_inTimeText"], "msgOutDateFg": ["chat_outTimeText"],
    "historyComposeAreaBg": ["chat_messagePanelBackground"], "historyComposeAreaFgService": ["chat_messagePanelHint"],
    "historyComposeIconFg": ["chat_messagePanelIcons"], "activeButtonBg": ["chats_actionButtonBackground",
    "chat_messagePanelSend", "chat_messagePanelVoiceBackground", "chat_inFileProgress", "chat_outFileProgress"],
    "dialogsVerifiedIconBg": ["chats_verifiedBackground"], "menuIconFg": ["actionBarDefaultIcon"],
    "dialogsOnlineBadgeFg": ["chats_onlineCircle"], "msgFileInBg": ["chat_inAudioSeekbarFill"],
}


class Theme:
    def __init__(self, raw: bytes, name: str = "theme"):
        self.name = name
        self.colors: dict[str, int] = {}
        self.wallpaper: Image.Image | None = None
        self._parse(raw)

    def _parse(self, raw: bytes):
        # обои лежат между WPS\n ... \nWPE
        m = re.search(rb"WPS\r?\n", raw)
        text_part = raw
        if m:
            start = m.end()
            end = raw.find(b"WPE", start)
            img_bytes = raw[start:end if end != -1 else len(raw)].rstrip(b"\r\n")
            text_part = raw[:m.start()] + (raw[end + 3:] if end != -1 else b"")
            try:
                self.wallpaper = Image.open(io.BytesIO(img_bytes)).convert("RGB")
            except Exception:
                self.wallpaper = None
        for line in text_part.decode("utf-8", "ignore").splitlines():
            if "=" not in line:
                continue
            k, v = line.split("=", 1)
            try:
                self.colors[k.strip()] = _parse_value(v)
            except ValueError:
                pass

    @staticmethod
    def is_tdesktop(raw: bytes) -> bool:
        """Тема Telegram Desktop: zip (.tdesktop-theme) или текст вида `ключ: #цвет;`."""
        if raw[:2] == b"PK":
            return True
        head = raw[:4000].decode("utf-8", "ignore")
        return bool(re.search(r"^\s*[A-Za-z0-9_]+\s*:\s*#?[0-9A-Za-z_]+\s*;", head, re.M)) and "=" not in head[:200]

    @classmethod
    def from_tdesktop(cls, raw: bytes, name: str = "theme") -> "Theme":
        """Тема Telegram Desktop: .tdesktop-theme (zip с colors.tdesktop-theme + background) или просто текст цветов."""
        import zipfile
        text, wall = raw, None
        if raw[:2] == b"PK":
            z = zipfile.ZipFile(io.BytesIO(raw))
            names = z.namelist()
            col = next((n for n in names if n.lower().endswith("colors.tdesktop-theme")), None)
            if col is None:
                raise ValueError("no colors file")
            text = z.read(col)
            for n in names:
                if re.search(r"(background|tiled)\.(jpe?g|png)$", n, re.I):
                    try:
                        wall = Image.open(io.BytesIO(z.read(n))).convert("RGB")
                    except Exception:
                        pass
                    break
        raw_vals = {}
        clean = "\n".join(l.split("//")[0] for l in text.decode("utf-8", "ignore").splitlines())
        for m in re.finditer(r"([A-Za-z0-9_]+)\s*:\s*([^;]+?)\s*;", clean):
            raw_vals[m.group(1)] = m.group(2).strip()

        def resolve(k, depth=0):
            v = raw_vals.get(k)
            if v is None or depth > 12:
                return None
            if v.startswith("#"):
                h = v[1:]
                if len(h) == 6:
                    return 0xFF000000 | int(h, 16)
                if len(h) == 8:
                    return (int(h[6:], 16) << 24) | int(h[:6], 16)
                return None
            return resolve(v, depth + 1)

        t = cls.__new__(cls)
        t.name, t.colors, t.wallpaper = name, {}, wall
        for dk, aks in TDESKTOP_MAP.items():
            v = resolve(dk)
            if v is not None:
                for ak in aks:
                    t.colors[ak] = v
        if "windowBackgroundWhite" in t.colors and "actionBarDefault" not in t.colors:
            t.colors["actionBarDefault"] = t.colors["windowBackgroundWhite"]
        return t

    def get(self, key: str, *fallbacks: str):
        """RGBA-кортеж; fallbacks — запасные ключи, потом дефолт."""
        for k in (key, *fallbacks):
            if k in self.colors:
                return self._rgba(self.colors[k])
        for k in (key, *fallbacks):
            if k in DEFAULTS:
                return self._rgba(DEFAULTS[k])
        return (128, 128, 128, 255)

    def has(self, key: str) -> bool:
        return key in self.colors

    @staticmethod
    def _rgba(v: int):
        return ((v >> 16) & 255, (v >> 8) & 255, v & 255, (v >> 24) & 255)


def default_theme(title: str = "Превью") -> "Theme":
    """Тёмная нейтральная тема — для режима без .attheme."""
    return Theme(b"windowBackgroundWhite=-14211289\nchat_wallpaper=-14211289\nactionBarDefault=-13421773\n"
                 b"chat_inBubble=-12303292\nchat_outBubble=-11184811\nactionBarDefaultTitle=-1\n"
                 b"chat_messageTextIn=-1\nchat_messageTextOut=-1\nchats_name=-1\nchats_message=-6710887\n"
                 b"chats_date=-8947849\nchats_unreadCounter=-3394765\nchats_actionButtonBackground=-3394765\n", title)
