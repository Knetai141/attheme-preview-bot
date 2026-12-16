"""Рендер превью темы: PNG 1088x1088 и зацикленная анимация (mp4)."""
import math
import os
import random
import subprocess
import tempfile
import shutil

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from attheme import Theme

W = 1088
S = 2  # supersampling
WATERMARK = os.getenv("WATERMARK", "@QQattheme")
FONT_PATHS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
]


def _font(size):
    for p in FONT_PATHS:
        if os.path.exists(p):
            return ImageFont.truetype(p, int(size))
    return ImageFont.load_default()


def mix(a, b, t):
    return tuple(int(a[i] * (1 - t) + b[i] * t) for i in range(3)) + (255,)


def with_alpha(c, k):
    return (c[0], c[1], c[2], int(c[3] * k))


def lum(c):
    return 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]


class Ctx:
    """Рисование в координатах макета 1088x1088 с оффсетом и масштабом."""

    def __init__(self, img, ox=0, oy=0):
        self.img, self.ox, self.oy = img, ox, oy

    def _p(self, x, y):
        return (x - self.ox) * S, (y - self.oy) * S

    def _layer(self, box, color, fn):
        x0, y0, x1, y1 = [int(v) for v in box]
        x0 -= 2; y0 -= 2; x1 += 2; y1 += 2
        w, h = x1 - x0, y1 - y0
        if w <= 0 or h <= 0:
            return
        m = Image.new("L", (w, h), 0)
        fn(ImageDraw.Draw(m), -x0, -y0)
        a = color[3]
        if a < 255:
            m = m.point(lambda v: v * a // 255)
        self.img.paste(Image.new("RGB", (w, h), color[:3]), (x0, y0), m)

    def rr(self, x0, y0, x1, y1, r, color, corners=None, outline=None, width=2):
        a = self._p(x0, y0); b = self._p(x1, y1)
        r = r * S

        def fn(d, dx, dy):
            box = [a[0] + dx, a[1] + dy, b[0] + dx, b[1] + dy]
            if outline:
                d.rounded_rectangle(box, r, outline=255, width=int(width * S), corners=corners)
            else:
                d.rounded_rectangle(box, r, fill=255, corners=corners)
        self._layer((a[0], a[1], b[0], b[1]), color, fn)

    def pill(self, x0, x1, yc, h, color):
        self.rr(x0, yc - h / 2, x1, yc + h / 2, h / 2, color)

    def circle(self, cx, cy, r, color, outline=False, width=2):
        a = self._p(cx - r, cy - r); b = self._p(cx + r, cy + r)

        def fn(d, dx, dy):
            box = [a[0] + dx, a[1] + dy, b[0] + dx, b[1] + dy]
            if outline:
                d.ellipse(box, outline=255, width=int(width * S))
            else:
                d.ellipse(box, fill=255)
        self._layer((a[0], a[1], b[0], b[1]), color, fn)

    def poly(self, pts, color, line=False, width=2):
        P = [self._p(x, y) for x, y in pts]
        xs = [p[0] for p in P]; ys = [p[1] for p in P]
        pad = width * S

        def fn(d, dx, dy):
            Q = [(x + dx, y + dy) for x, y in P]
            if line:
                d.line(Q, fill=255, width=int(width * S), joint="curve")
            else:
                d.polygon(Q, fill=255)
        self._layer((min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad), color, fn)

    def photo_circle(self, cx, cy, r, im):
        d = int(2 * r * S)
        x, y = self._p(cx - r, cy - r)
        m = Image.new("L", (d, d), 0)
        ImageDraw.Draw(m).ellipse([0, 0, d - 1, d - 1], fill=255)
        self.img.paste(cover(im, d, d), (int(x), int(y)), m)

    def check(self, x, y, color, double=True):
        self.poly([(x, y + 4), (x + 4, y + 8), (x + 12, y)], color, line=True, width=2)
        if double:
            self.poly([(x + 6, y + 8), (x + 14, y)], color, line=True, width=2)
            self.poly([(x + 5, y + 4), (x + 8, y + 7)], color, line=True, width=2)

    def heart(self, cx, cy, s, color):
        r = s * 0.27
        pts = [self._p(cx - s * 0.52, cy - s * 0.02), self._p(cx + s * 0.52, cy - s * 0.02), self._p(cx, cy + s * 0.5)]
        c1 = self._p(cx - r, cy - s * 0.12); c2 = self._p(cx + r, cy - s * 0.12)
        R = r * S

        def fn(d, dx, dy):
            for cc in (c1, c2):
                d.ellipse([cc[0] - R + dx, cc[1] - R + dy, cc[0] + R + dx, cc[1] + R + dy], fill=255)
            d.polygon([(x + dx, y + dy) for x, y in pts], fill=255)
        self._layer((c1[0] - R, c1[1] - R, c2[0] + R, pts[2][1]), color, fn)

    def play(self, cx, cy, s, color):
        self.poly([(cx - s * 0.35, cy - s * 0.5), (cx - s * 0.35, cy + s * 0.5), (cx + s * 0.55, cy)], color)

    def text(self, cx, cy, s, txt, color):
        f = _font(s * S)
        x, y = self._p(cx, cy)
        # маска текста
        w = int(s * S * 2); h = int(s * S * 2)

        def fn(d, dx, dy):
            d.text((x + dx, y + dy), txt, font=f, fill=255, anchor="mm")
        self._layer((x - w / 2, y - h / 2, x + w / 2, y + h / 2), color, fn)

    def text_left(self, x, y, s, txt, color):
        f = _font(s * S)
        px, py = self._p(x, y)

        def fn(d, dx, dy):
            d.text((px + dx, py + dy), txt, font=f, fill=255, anchor="lm")
        self._layer((px, py - s * S, px + len(txt) * s * S, py + s * S), color, fn)


# ---------- цвета темы ----------

class Pal:
    def __init__(self, t: Theme):
        g = t.get
        self.t = t
        self.window = g("windowBackgroundWhite")
        self.wall = g("chat_wallpaper", "windowBackgroundWhite")
        self.bar = g("actionBarDefault")
        self.bar_title = g("actionBarDefaultTitle")
        self.bar_icon = g("actionBarDefaultIcon")
        self.in_b = g("chat_inBubble")
        self.out_b = g("chat_outBubble")
        self.out_g1 = g("chat_outBubbleGradient")
        self.out_g2 = g("chat_outBubbleGradient2")
        self.in_txt = g("chat_messageTextIn")
        self.out_txt = g("chat_messageTextOut")
        self.in_time = g("chat_inTimeText")
        self.out_time = g("chat_outTimeText")
        self.out_check = g("chat_outSentCheck")
        self.in_play = g("chat_inFileProgress", "chat_inAudioProgress")
        self.out_play = g("chat_outAudioProgress", "chat_outFileProgress")
        self.in_seek = g("chat_inAudioSeekbar")
        self.in_seek_f = g("chat_inAudioSeekbarFill", "chat_inAudioProgress", "chat_inFileProgress")
        self.out_seek = g("chat_outAudioSeekbar", "chat_outTimeText")
        self.out_seek_f = g("chat_outAudioSeekbarFill", "chat_outAudioProgress")
        self.in_name = g("chat_inFileNameText", "chat_messageTextIn")
        self.in_info = g("chat_inFileInfoText", "chat_inTimeText")
        self.react_bg = g("chat_inReactionButtonBackground")
        self.react_tx = g("chat_inReactionButtonText", "chat_messageTextIn")
        self.panel = g("chat_messagePanelBackground")
        self.panel_hint = g("chat_messagePanelHint")
        self.panel_icon = g("chat_messagePanelIcons")
        self.c_name = g("chats_name")
        self.c_msg = g("chats_message")
        self.c_date = g("chats_date")
        self.unread = g("chats_unreadCounter")
        self.unread_m = g("chats_unreadCounterMuted")
        self.verified = g("chats_verifiedBackground")
        self.sent = g("chats_sentCheck")
        self.online = g("chats_onlineCircle")
        self.mute = g("chats_muteIcon")
        self.fab = g("chats_actionButtonBackground")
        self.fab_icon = g("chats_actionIcon")
        self.divider = g("divider")
        self.av_text = g("avatar_text")
        self.send_col = g("chat_messagePanelSend", "chat_messagePanelVoiceBackground", "chats_actionButtonBackground")
        self.voice_col = g("chat_messagePanelVoiceBackground", "chat_messagePanelSend", "chats_actionButtonBackground")
        self.wall_img = None  # свои обои чата (PIL), перекрывают обои темы
        self.avatar = None   # PIL-картинка аватарки в шапке чата
        self.send = False    # False — микрофон, True — кнопка «отправить»
        self.avatars = [g("avatar_backgroundRed"), g("avatar_backgroundOrange"),
                        g("avatar_backgroundViolet"), g("avatar_backgroundGreen"),
                        g("avatar_backgroundCyan"), g("avatar_backgroundBlue")]
        # внешний фон — тёмная версия окна
        base = self.window
        self.outer = mix(base, (0, 0, 0, 255), 0.55) if lum(base) > 40 else mix(base, (0, 0, 0, 255), 0.3)
        if lum(base) > 150:
            self.outer = mix(base, (0, 0, 0, 255), 0.18)
        self.in_stroke = mix(self.in_b[:3] + (255,), (255, 255, 255, 255), 0.22)
        self.out_stroke = mix(self.out_b[:3] + (255,), (255, 255, 255, 255), 0.22)


def _wall_image(p: Pal, box_w, box_h):
    """Фон чата (размер в пикселях S-масштаба)."""
    t = p.t
    if p.wall_img is not None:
        return cover(p.wall_img, box_w, box_h)
    if t.wallpaper is not None:
        im = t.wallpaper
        k = max(box_w / im.width, box_h / im.height)
        im = im.resize((int(im.width * k) + 1, int(im.height * k) + 1), Image.LANCZOS)
        l = (im.width - box_w) // 2
        tp = (im.height - box_h) // 2
        return im.crop((l, tp, l + box_w, tp + box_h))
    return Image.new("RGB", (box_w, box_h), p.wall[:3])


# ---------- сцена ----------

LP = (70, 78, 525, 1010)    # левый телефон
RP = (563, 78, 1016, 1010)  # правый телефон
PR = 58                     # радиус телефона

WAVE_SEED = 7


def _wave(n, seed):
    rnd = random.Random(seed)
    return [rnd.uniform(0.25, 1.0) for _ in range(n)]


def draw_wave(c: Ctx, x0, x1, yc, hmax, base_col, fill_col, progress, heights):
    n = len(heights)
    step = (x1 - x0) / n
    for i, hgt in enumerate(heights):
        x = x0 + i * step + step / 2
        col = fill_col if (i / n) < progress else base_col
        h = max(4, hgt * hmax)
        c.rr(x - 1.5, yc - h / 2, x + 1.5, yc + h / 2, 1.5, col)


def out_bubble(c, p, x0, y0, x1, y1, r=16, corners=None):
    c.rr(x0, y0, x1, y1, r, p.out_b, corners=corners)
    if p.out_g1[3] and p.out_g2[3]:
        pass
    c.rr(x0, y0, x1, y1, r, p.out_stroke, corners=corners, outline=True, width=2)


def in_bubble(c, p, x0, y0, x1, y1, r=16, corners=None):
    c.rr(x0, y0, x1, y1, r, p.in_b, corners=corners)
    c.rr(x0, y0, x1, y1, r, p.in_stroke, corners=corners, outline=True, width=2)


def draw_left(c: Ctx, p: Pal):
    # верхняя панель
    c.rr(70, 78, 525, 132, 0, p.bar)
    if p.avatar is not None:
        c.photo_circle(134, 104, 19, p.avatar)
    else:
        c.circle(134, 104, 17, p.bar_icon)
    c.pill(170, 307, 104, 12, p.bar_title)
    c.circle(480, 104, 17, p.bar_icon)

    # out 1
    out_bubble(c, p, 345, 150, 497, 191, corners=(True, True, False, True))
    c.pill(361, 438, 166, 14, p.out_txt)
    c.pill(419, 457, 182, 8, p.out_time)
    c.check(465, 178, p.out_check)

    # out 2 (медиа)
    out_bubble(c, p, 190, 203, 497, 385, corners=(True, True, False, True))
    c.rr(198, 209, 490, 333, 10, mix(p.out_b, (255, 255, 255, 255), 0.18) if lum(p.out_b) < 140
         else mix(p.out_b, (0, 0, 0, 255), 0.12))
    c.pill(198, 352, 349, 14, p.out_txt)
    c.pill(428, 466, 370, 8, p.out_time)
    c.check(472, 366, p.out_check)

    # in 1 (аудио-файл)
    in_bubble(c, p, 98, 397, 424, 481)
    c.circle(144, 428, 26, p.in_play)
    c.play(144, 428, 24, mix(p.in_b[:3] + (255,), (0, 0, 0, 255), 0.55))
    c.pill(188, 334, 429, 14, p.in_name)
    c.pill(188, 297, 437, 8, with_alpha(p.in_info, 1))
    c.pill(124, 198, 465, 8, p.in_info)
    c.pill(364, 403, 467, 8, p.in_info)

    # in 2 (текст)
    in_bubble(c, p, 98, 492, 379, 581, corners=(True, True, True, False))
    c.pill(115, 312, 520, 14, p.in_txt)
    c.pill(115, 228, 545, 14, with_alpha(p.in_txt, 0.55))
    c.pill(323, 362, 564, 8, p.in_time)

    # реакции
    c.pill(115, 202, 608, 40, p.react_bg)
    c.heart(135, 608, 24, p.react_tx)
    c.pill(156, 194, 608, 8, p.react_tx)
    c.pill(219, 286, 608, 40, with_alpha(p.react_bg, 0.45))
    c.heart(239, 608, 24, with_alpha(p.react_tx, 0.5))
    c.pill(259, 279, 608, 8, with_alpha(p.react_tx, 0.5))

    # in 3 (голосовое) — обёртка; волна рисуется динамически
    in_bubble(c, p, 98, 639, 397, 712, r=36)
    c.pill(177, 232, 698, 8, p.in_info)
    c.pill(346, 384, 699, 8, p.in_info)

    # out 3, out 4
    out_bubble(c, p, 307, 722, 497, 767, r=16, corners=(True, True, False, True))
    c.pill(325, 439, 745, 14, p.out_txt)
    out_bubble(c, p, 262, 770, 497, 826, r=16, corners=(True, True, False, True))
    c.pill(279, 449, 789, 14, p.out_txt)
    c.pill(279, 374, 805, 14, with_alpha(p.out_txt, 0.7))
    c.pill(419, 457, 818, 8, p.out_time)
    c.check(465, 814, p.out_check)

    # out 5 (голосовое)
    out_bubble(c, p, 217, 838, 497, 911, r=36, corners=(True, True, False, True))
    c.pill(296, 341, 897, 8, p.out_time)
    c.pill(423, 461, 897, 8, p.out_time)
    c.check(469, 893, p.out_check)

    # нижняя панель
    c.rr(70, 927, 525, 1010, 0, p.panel)
    c.rr(70, 926, 525, 928, 0, mix(p.panel, (255, 255, 255, 255), 0.12))
    c.rr(88, 937, 507, 977, 20, mix(p.panel, (255, 255, 255, 255), 0.07) if lum(p.panel) < 140
         else mix(p.panel, (0, 0, 0, 255), 0.06))
    c.circle(111, 958, 11, p.panel_icon)
    c.pill(135, 440, 958, 10, p.panel_hint)
    c.circle(461, 958, 10, p.panel_icon)          # скрепка
    draw_action_button(c, p, 489, 957)


def draw_action_button(c: Ctx, p: Pal, cx, cy):
    """Кнопка справа в поле ввода: микрофон (chat_messagePanelVoiceBackground) или «отправить» (chat_messagePanelSend)."""
    col = p.send_col if p.send else p.voice_col
    col = col[:3] + (255,)
    ic = (255, 255, 255, 255) if lum(col) < 190 else (25, 25, 25, 255)
    c.circle(cx, cy, 16, col)
    if p.send:
        c.poly([(cx, cy + 7), (cx, cy - 6)], ic, line=True, width=2.2)
        c.poly([(cx - 6, cy - 0.5), (cx, cy - 6.5), (cx + 6, cy - 0.5)], ic, line=True, width=2.2)
    else:
        c.rr(cx - 3.2, cy - 8.5, cx + 3.2, cy + 2.5, 3.2, ic)
        arc = [(cx + 6.8 * math.cos(math.radians(a)), cy + 0.5 + 6.8 * math.sin(math.radians(a)))
               for a in range(0, 181, 15)]
        c.poly(arc, ic, line=True, width=1.8)
        c.poly([(cx, cy + 7.3), (cx, cy + 10)], ic, line=True, width=1.8)


def draw_left_dynamic(c: Ctx, p: Pal, t1, t2, pulse=0.0):
    """Подвижные элементы: волны голосовых и кнопки play."""
    h1 = _wave(32, WAVE_SEED)
    h2 = _wave(36, WAVE_SEED + 1)
    c.circle(139, 675, 26, p.in_play)
    c.play(140, 675, 24, mix(p.in_b[:3] + (255,), (0, 0, 0, 255), 0.55))
    draw_wave(c, 176, 368, 675, 28, p.in_seek, p.in_seek_f, t1, h1)
    c.circle(256, 874, 27, p.out_play)
    c.play(257, 874, 24, mix(p.out_b[:3] + (255,), (0, 0, 0, 255), 0.35))
    draw_wave(c, 295, 467, 874, 28, with_alpha(p.out_seek, 1), p.out_seek_f, t2, h2)


def draw_right(c: Ctx, p: Pal):
    c.rr(563, 78, 1016, 148, 0, p.bar)
    c.circle(615, 112, 13, p.bar_icon)
    c.pill(644, 781, 112, 12, p.bar_title)
    c.circle(966, 112, 13, p.bar_icon)
    c.circle(993, 112, 13, p.bar_icon)

    # строка архива/поиска
    c.circle(608, 169, 9, with_alpha(p.c_msg, 0.7))
    c.pill(636, 744, 169, 8, p.c_name)
    c.circle(966, 169, 9, with_alpha(p.c_msg, 0.7))
    c.circle(993, 169, 9, with_alpha(p.c_msg, 0.7))

    # выделенная (нижняя) строка
    c.rr(563, 851, 1016, 983, 0, mix(p.window, (0, 0, 0, 255), 0.35) if lum(p.window) < 160
         else mix(p.window, (0, 0, 0, 255), 0.06))

    rows = [
        # cy, letter, name_x1, msg_x1, date_y
        (257, "А", 795, 740, 247),
        (389, "Б", 817, 786, 378),
        (521, "В", 840, 831, None),
        (653, "Г", 863, 762, 643),
        (785, "Д", 795, 808, 774),
        (917, "Е", 818, 758, 906),
    ]
    for i, (cy, letter, nx, mx, dy) in enumerate(rows):
        av = p.avatars[i % len(p.avatars)]
        c.circle(622, cy, 34, av)
        fg = p.av_text if lum(av) < 190 else (20, 20, 20, 255)
        c.text(622, cy, 40, letter, fg)
        ny = cy - 7 if i != 0 else cy - 7
        c.pill(667, nx, cy - 7, 12, p.c_name)
        if i == 5:
            c.check(667, cy + 5, p.sent, True)
            c.pill(684, mx, cy + 9, 8, p.c_msg)
        else:
            c.pill(667, mx, cy + 9, 8, p.c_msg)
        if dy:
            c.pill(946, 981, dy + 2, 8, p.c_date)
        if i < 5:
            c.rr(667, cy + 65, 1016, cy + 66, 0, mix(p.window, p.c_msg, 0.25))

    # индикаторы справа
    c.circle(963, 398, 10, p.unread)                       # непрочитанное
    c.poly([(944, 513), (949, 513), (954, 509), (954, 520), (949, 516), (944, 516)], p.mute)  # mute
    c.circle(968, 661, 11, p.c_msg)
    c.heart(968, 661, 12, p.window)
    c.circle(649, 809, 8, p.online)                        # онлайн
    c.circle(649, 809, 8, mix(p.window, p.window, 0), outline=True, width=3)
    c.circle(649, 809, 5, p.online)
    c.circle(803, 250, 7, p.verified)                      # verified
    c.poly([(800, 250), (802, 253), (807, 247)], mix(p.window, p.window, 0), line=True, width=1.5)

    # FAB
    c.circle(971, 968, 31, p.fab)
    ic = p.fab_icon
    c.rr(962, 966.5, 980, 969.5, 1.5, ic)
    c.rr(969.5, 959, 972.5, 977, 1.5, ic)



# ---------- сцена ----------

FPS = 60          # частота итогового видео (плавное интро)
LOOP_FPS = 30     # зацикленная часть считается в 30 к/с, кадры дублируются до 60
LOOP_S = 6.0
INTRO_DELAY_R = 0.08
INTRO_DUR = 0.9
INTRO_END = INTRO_DELAY_R + INTRO_DUR
INTRO_DIST = 720


def ease_out_back(x, s=1.0):
    x = min(max(x, 0.0), 1.0) - 1
    return 1 + x * x * ((s + 1) * x + s)


def intro_off(t, start, delay):
    x = (t - delay) / INTRO_DUR
    return start * (1 - ease_out_back(x))


ANIMS = ("classic", "side", "top")


def phone_offsets(anim, t):
    """Смещения (dx, dy) двух телефонов на интро: classic — как было, side — сбоку, top — сверху."""
    if anim == "side":
        return (intro_off(t, -INTRO_DIST, 0.0), 0.0), (intro_off(t, INTRO_DIST, INTRO_DELAY_R), 0.0)
    if anim == "top":
        return (0.0, intro_off(t, -INTRO_DIST, 0.0)), (0.0, intro_off(t, -INTRO_DIST, 0.14))
    return (0.0, intro_off(t, INTRO_DIST, 0.0)), (0.0, intro_off(t, -INTRO_DIST, INTRO_DELAY_R))


def cover(im: Image.Image, w, h) -> Image.Image:
    im = im.convert("RGB")
    k = max(w / im.width, h / im.height)
    nw, nh = max(w, round(im.width * k)), max(h, round(im.height * k))
    im = im.resize((nw, nh), Image.LANCZOS)
    l, t = (nw - w) // 2, (nh - h) // 2
    return im.crop((l, t, l + w, t + h))


class VideoShot:
    """Видео вместо скриншота: кадры заранее режутся ffmpeg в JPEG под размер телефона (мало памяти)."""
    FPS = 30

    def __init__(self, path: str, max_s: float = 10.0):
        self.tmp = tempfile.TemporaryDirectory()
        d = self.tmp.name
        w, h = LP[2] - LP[0], LP[3] - LP[1]
        fit = "scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-t", str(max_s), "-i", path, "-an",
                        "-vf", f"fps={self.FPS}," + fit.format(w=w, h=h), "-q:v", "2", os.path.join(d, "f%04d.jpg")],
                       check=True)
        self.n = len([f for f in os.listdir(d) if f.startswith("f")])
        if self.n == 0:
            raise ValueError("no frames")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", path, "-an", "-frames:v", "1",
                        "-vf", fit.format(w=w * S, h=h * S), os.path.join(d, "first.png")], check=True)
        self.first = Image.open(os.path.join(d, "first.png")).convert("RGB")
        self.first.load()
        self.dur = self.n / self.FPS
        self._last = (-1, None)

    def frame(self, t: float) -> Image.Image:
        i = int(t * self.FPS) % self.n
        if self._last[0] != i:
            im = Image.open(os.path.join(self.tmp.name, f"f{i + 1:04d}.jpg")).convert("RGB")
            self._last = (i, im)
        return self._last[1]


def _fit(im: Image.Image, w: int, h: int) -> Image.Image:
    if im.size == (w, h):
        return im
    l, t = max(0, (im.width - w) // 2), max(0, (im.height - h) // 2)
    return im.crop((l, t, l + w, t + h))


class Scene:
    def __init__(self, theme: Theme, shots=None, avatar=None, send=False, wallpaper=None, watermark=True,
                 anim="classic"):
        self.p = Pal(theme)
        self.watermark = watermark
        self.anim = anim if anim in ANIMS else "classic"
        self.p.avatar, self.p.send, self.p.wall_img = avatar, bool(send), wallpaper
        self.shots = list(shots or [None, None])[:2]
        while len(self.shots) < 2:
            self.shots.append(None)
        self.videos = [s for s in self.shots if isinstance(s, VideoShot)]
        self.dynamic = any(s is None for s in self.shots) or bool(self.videos)
        self.loop_s = max([v.dur for v in self.videos]) if self.videos else LOOP_S
        self.left0 = self._phone(0)
        self.right0 = self._phone(1)
        self._bg, self._sh, self._mk, self._wm = {}, {}, {}, {}

    def _phone(self, i):
        box = LP if i == 0 else RP
        w, h = (box[2] - box[0]) * S, (box[3] - box[1]) * S
        if isinstance(self.shots[i], VideoShot):
            return _fit(self.shots[i].first, w, h)
        if self.shots[i] is not None:
            return cover(self.shots[i], w, h)
        ph = _wall_image(self.p, w, h) if i == 0 else Image.new("RGB", (w, h), self.p.window[:3])
        (draw_left if i == 0 else draw_right)(Ctx(ph, box[0], box[1]), self.p)
        return ph

    # --- динамические части (2x) ---
    def phones(self, phase=0.0, static=False):
        L, R = self.left0, self.right0
        if self.shots[0] is None:
            L = L.copy()
            t1, t2 = (0.0, 0.55) if static else (phase % 1.0, (phase + 0.45) % 1.0)
            draw_left_dynamic(Ctx(L, LP[0], LP[1]), self.p, t1, t2)
        if self.shots[1] is None and not static:
            R = R.copy()
            k = 0.5 + 0.5 * math.sin(phase * 2 * math.pi)
            Ctx(R, RP[0], RP[1]).circle(963, 398, 10 + 1.5 * k, self.p.unread)
        return L, R

    # --- кэши ---
    def bg(self, sc):
        if sc not in self._bg:
            if 2 not in self._bg:
                self._bg[2] = Image.new("RGB", (W * S, W * S), self.p.outer[:3])
            self._bg[sc] = self._bg[2] if sc == 2 else self._bg[2].resize((W * sc, W * sc), Image.LANCZOS)
        return self._bg[sc]

    def shadow(self, sc, i):
        k = (sc, i)
        if k not in self._sh:
            box = LP if i == 0 else RP
            m = 70
            w, h = box[2] - box[0], box[3] - box[1]
            im = Image.new("L", ((w + 2 * m) * S, (h + 2 * m) * S), 0)
            ImageDraw.Draw(im).rounded_rectangle([m * S, (m + 10) * S, (m + w) * S, (m + h + 10) * S], PR * S, fill=150)
            im = im.filter(ImageFilter.GaussianBlur(22 * S))
            if sc != 2:
                im = im.resize((im.width * sc // S, im.height * sc // S), Image.LANCZOS)
            self._sh[k] = (im, m * sc)
        return self._sh[k]

    def mask(self, sc, i):
        k = (sc, i)
        if k not in self._mk:
            box = LP if i == 0 else RP
            w, h = (box[2] - box[0]) * S, (box[3] - box[1]) * S
            im = Image.new("L", (w, h), 0)
            ImageDraw.Draw(im).rounded_rectangle([0, 0, w - 1, h - 1], PR * S, fill=255)
            if sc != 2:
                im = im.resize((w * sc // S, h * sc // S), Image.LANCZOS)
            self._mk[k] = im
        return self._mk[k]

    def wm_layer(self, sc):
        """Метка рисуется ПОСЛЕДНЕЙ — поверх всего, закрыть её нельзя. Цвет зависит от яркости фона."""
        if sc not in self._wm:
            f = _font(26 * sc)
            w, h = int(sc * 320), int(sc * 44)
            m = Image.new("L", (w, h), 0)
            ImageDraw.Draw(m).text((0, h // 2), WATERMARK, font=f, fill=255, anchor="lm")
            m = m.point(lambda v: v * 9 // 10)
            col = (28, 28, 28) if lum(self.p.outer) > 150 else (238, 238, 238)
            self._wm[sc] = (m, col)
        return self._wm[sc]

    def compose(self, sc, L, R, offL=(0.0, 0.0), offR=(0.0, 0.0)):
        im = self.bg(sc).copy()
        for i, (ph, off) in enumerate(((L, offL), (R, offR))):
            box = LP if i == 0 else RP
            sh, m = self.shadow(sc, i)
            x, y = box[0] * sc + int(off[0] * sc), box[1] * sc + int(off[1] * sc)
            im.paste((0, 0, 0), (x - m, y - m), sh)
            im.paste(ph, (x, y), self.mask(sc, i))
        if self.watermark:
            m, col = self.wm_layer(sc)
            im.paste(col, (30 * sc, 1045 * sc - m.height // 2), m)
        return im

    # --- выходы ---
    def photo(self) -> Image.Image:
        L, R = self.phones(static=True)
        return self.compose(2, L, R).resize((W, W), Image.LANCZOS)

    def phone_images(self):
        L, R = self.phones(static=True)
        return L, R

    def frame(self, t, out=720):
        phase = (t % self.loop_s) / self.loop_s
        L, R = self.phones(phase)
        parts = []
        for i, im in enumerate((L, R)):
            sh = self.shots[i]
            box = LP if i == 0 else RP
            if isinstance(sh, VideoShot):
                parts.append(_fit(sh.frame(t), box[2] - box[0], box[3] - box[1]))
            else:
                parts.append(im.resize((im.width // 2, im.height // 2), Image.BILINEAR))
        offL, offR = phone_offsets(self.anim, t)
        im = self.compose(1, parts[0], parts[1], offL, offR)
        return im.resize((out, out), Image.LANCZOS)


def render_preview(theme: Theme, shots=None, avatar=None, send=False, wallpaper=None, watermark=True,
                   anim="classic") -> Image.Image:
    return Scene(theme, shots, avatar, send, wallpaper, watermark, anim).photo()


CRF = int(os.getenv("VIDEO_CRF", "16"))              # меньше = лучше качество (было 23)
X264_PRESET = os.getenv("VIDEO_PRESET", "faster")    # было veryfast
VIDEO_OUT = int(os.getenv("VIDEO_OUT", "1080"))      # сторона квадратного видео (было 720)
GIF_WIDTH = int(os.getenv("GIF_WIDTH", "720"))       # ширина GIF (было 540)
GIF_FPS = int(os.getenv("GIF_FPS", "25"))            # было 20
GIF_MAX_BYTES = 45 * 1024 * 1024                     # лимит загрузки ботом — 50 МБ


def _encode(frames, path, out, dup=1, h=None):
    pr = subprocess.Popen([
        "ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{out}x{h or out}",
        "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", str(CRF),
        "-preset", X264_PRESET, "-profile:v", "high", "-tune", "animation",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-g", str(FPS), "-r", str(FPS), "-an", path], stdin=subprocess.PIPE)
    for fr in frames:
        raw = fr.tobytes()
        for _ in range(dup):
            pr.stdin.write(raw)
    pr.stdin.close()
    if pr.wait() != 0:
        raise RuntimeError("ffmpeg failed")


def render_video(theme: Theme, out_path: str, seconds: int = 59, shots=None, out: int = VIDEO_OUT,
                 avatar=None, send=False, wallpaper=None, watermark=True, anim="classic"):
    """Интро (телефоны выезжают, 60 к/с) один раз, дальше зацикленный участок до `seconds`."""
    sc = Scene(theme, shots, avatar, send, wallpaper, watermark, anim)
    n_intro = int(round((INTRO_END + 0.15) * FPS))
    intro_len = n_intro / FPS
    with tempfile.TemporaryDirectory() as tmp:
        ip, lp = os.path.join(tmp, "intro.mp4"), os.path.join(tmp, "loop.mp4")
        _encode((sc.frame(i / FPS, out) for i in range(n_intro)), ip, out)
        if sc.dynamic:
            n_loop = int(round(sc.loop_s * LOOP_FPS))
            _encode((sc.frame(intro_len + i / LOOP_FPS, out) for i in range(n_loop)), lp, out,
                    dup=FPS // LOOP_FPS)
            loop_len = n_loop / LOOP_FPS
        else:
            still = sc.frame(intro_len + 1, out)
            _encode((still for _ in range(FPS)), lp, out)
            loop_len = 1.0
        k = int(math.ceil(max(0.0, seconds - intro_len) / loop_len)) + 1
        lst = os.path.join(tmp, "l.txt")
        with open(lst, "w") as f:
            f.write(f"file '{ip}'\n" + f"file '{lp}'\n" * k)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst,
                        "-t", str(seconds), "-c", "copy", "-movflags", "+faststart", out_path], check=True)


def mp4_to_gif(src: str, dst: str, width: int = GIF_WIDTH, fps: int = GIF_FPS):
    """GIF с палитрой (бесконечный цикл). Палитра считается по всем кадрам, дизеринг мягкий (sierra2_4a) —
    без «рябой» сетки. Если файл больше лимита бота — по шагам уменьшаем ширину."""
    w = width
    while True:
        vf = (f"fps={fps},scale={w}:-2:flags=lanczos,split[a][b];"
              "[a]palettegen=max_colors=256:stats_mode=full:reserve_transparent=0[p];"
              "[b][p]paletteuse=dither=sierra2_4a:diff_mode=rectangle")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", src, "-vf", vf, "-loop", "0", dst], check=True)
        if os.path.getsize(dst) <= GIF_MAX_BYTES or w <= 360:
            return
        w = max(360, int(w * 0.85) // 2 * 2)


def render_gif(theme: Theme, out_path: str, shots=None, avatar=None, send=False, wallpaper=None, watermark=True,
               anim="classic", width: int = GIF_WIDTH):
    """GIF = одно интро + один цикл (сам GIF зацикливается, 59 секунд тут не нужны)."""
    sc = Scene(theme, shots, avatar, send, wallpaper, watermark, anim)
    seconds = (int(round((INTRO_END + 0.15) * FPS)) / FPS + sc.loop_s) if sc.dynamic else 4.0
    with tempfile.TemporaryDirectory() as tmp:
        mp4 = os.path.join(tmp, "a.mp4")
        render_video(theme, mp4, seconds, shots, VIDEO_OUT, avatar, send, wallpaper, watermark, anim)
        mp4_to_gif(mp4, out_path, width)
