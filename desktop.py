"""Десктопная версия превью (как Telegram Desktop): список чатов | чат | профиль."""
import math
import os
import subprocess
import tempfile

from PIL import Image, ImageDraw, ImageFilter

import render as R
from render import Ctx, Pal, S, cover, lum, mix, with_alpha

DW, DH = 1280, 842                 # холст
WIN = (55, 55, 1225, 785)          # окно
WR = 16                            # радиус углов окна
PANELS = [(55, 383), (383, 969), (969, 1225)]   # список | чат | профиль
D_DIST = 900
LETTERS = "АБВГДЕЖЗИ"
NAME_W = [99, 115, 132, 148, 99, 115, 132, 148, 99]
SUB_W = [66, 86, 105, 76, 95, 66, 86, 105, 76]


def even(n):
    n = int(round(n))
    return n + (n % 2)


def draw_window(c: Ctx, p: Pal, ph: Image.Image):
    """Содержимое окна; координаты — как на холсте 1280x842 (Ctx смещён на WIN)."""
    sep = mix(p.window, p.c_msg, 0.28)
    avatar = p.avatar
    # ---- левая панель: список чатов ----
    c.rr(55, 55, 383, 785, 0, p.window)
    c.circle(79, 81, 7, p.bar_icon)                       # меню
    c.pill(116, 198, 81, 6, with_alpha(p.c_msg, 0.9))      # поиск
    c.rr(55, 107, 383, 108, 0, sep)
    c.rr(55, 182, 383, 258, 0, mix(p.window, p.fab, 0.2))  # открытый чат (Б)
    for i in range(9):
        cy = 144 + 75.5 * i
        av = p.avatars[i % len(p.avatars)]
        c.circle(87, cy, 26, av)
        fg = p.av_text if lum(av) < 190 else (20, 20, 20, 255)
        c.text(87, cy, 30, LETTERS[i], fg)
        c.pill(117, 117 + NAME_W[i], cy - 8, 9, p.c_name)
        c.pill(117, 117 + SUB_W[i], cy + 8, 6, p.c_msg)
        c.pill(333, 363, cy - 11, 5, p.c_date)
        if i >= 2 and i != 2:
            c.rr(117, cy - 37.5, 383, cy - 36.5, 0, sep)
    c.circle(350, 383, 9, p.unread)                         # непрочитанное (Г)
    c.circle(104, 313, 6, p.online)                         # онлайн (В)
    c.circle(104, 313, 6, p.window, outline=True, width=2)
    c.rr(303, 524, 337, 542, 9, p.react_bg)                 # реакция (Е)
    c.heart(312, 533, 11, p.react_tx)
    c.pill(320, 331, 533, 4, p.react_tx)
    c.rr(382, 55, 383, 785, 0, sep)

    # ---- средняя панель: чат ----
    c.rr(383, 55, 969, 115, 0, p.bar)
    if avatar is not None:
        c.photo_circle(408, 85, 12, avatar)
    else:
        c.circle(408, 85, 12, p.avatars[1])
        c.text(408, 85, 13, "Б", p.av_text)
    c.pill(426, 508, 83, 7, p.bar_title)
    c.pill(426, 478, 94, 4, with_alpha(p.bar_title, 0.55))
    for x in (909, 932, 953):
        c.circle(x, 85, 5, p.bar_icon)
    # (обои уже вставлены в ph)
    c.rr(405, 151, 581, 217, 9, p.in_b)
    c.pill(413, 540, 172, 6, p.in_txt)
    c.pill(413, 487, 193, 5, with_alpha(p.in_txt, 0.55))
    c.rr(413, 232, 460, 265, 16, p.react_bg)
    c.heart(428, 248, 16, p.react_tx)
    c.pill(442, 452, 248, 4, p.react_tx)
    c.rr(405, 285, 593, 363, 9, p.in_b)
    c.rr(417, 297, 420, 350, 1.5, p.react_tx)
    c.pill(427, 521, 304, 5, with_alpha(p.in_txt, 0.55))
    c.pill(427, 545, 326, 6, p.in_txt)
    c.pill(427, 497, 347, 6, p.in_txt)
    c.rr(816, 384, 946, 430, 9, p.out_b)
    c.pill(826, 880, 402, 6, p.out_txt)
    c.pill(900, 926, 420, 4, p.out_time)
    c.rr(787, 435, 946, 492, 9, p.out_b)
    c.pill(795, 859, 469, 5, p.out_txt)
    c.pill(900, 926, 484, 4, p.out_time)
    c.check(932, 480, p.out_check)
    # медиа-сообщение
    c.rr(405, 516, 581, 684, 9, mix(p.in_b, p.fab, 0.16))
    c.poly([(417, 668), (462, 612), (490, 646), (510, 622), (570, 668)], with_alpha(p.react_tx, 0.35))
    c.circle(540, 548, 11, with_alpha(p.react_tx, 0.4))
    c.rr(405, 516, 581, 684, 9, (255, 255, 255, 230), outline=True, width=2)
    # поле ввода
    c.rr(383, 717, 969, 785, 0, p.panel)
    c.rr(383, 717, 969, 718, 0, sep)
    c.circle(400, 752, 6, p.panel_icon)
    c.pill(425, 540, 752, 6, p.panel_hint)
    c.circle(915, 752, 7, p.panel_icon)
    R.draw_action_button(c, p, 944, 752)
    c.rr(968, 55, 969, 785, 0, sep)

    # ---- правая панель: профиль ----
    c.rr(969, 55, 1225, 785, 0, p.window)
    c.poly([(1199, 72), (1209, 82)], p.bar_icon, line=True, width=2)
    c.poly([(1209, 72), (1199, 82)], p.bar_icon, line=True, width=2)
    if avatar is not None:
        c.photo_circle(1097, 150, 41, avatar)
    else:
        c.circle(1097, 150, 41, p.avatars[1])
        c.text(1097, 150, 46, "Б", p.av_text)
    c.pill(1053, 1141, 219, 12, p.c_name)
    c.pill(1076, 1117, 240, 8, with_alpha(p.c_msg, 0.9))
    for cx, (a, b) in zip((1022, 1096, 1170), ((1006, 1039), (1080, 1113), (1154, 1187))):
        c.circle(cx, 288, 8, p.fab)
        c.pill(a, b, 307, 5, p.c_msg)
    c.rr(969, 348, 1225, 349, 0, sep)
    for y, w in ((380, 87), (424, 62), (468, 72)):
        c.pill(1017, 1017 + w, y, 6, p.c_name)
        c.poly([(1198, y - 4), (1202, y), (1198, y + 4)], p.c_msg, line=True, width=1.6)
    c.rr(969, 502, 1225, 503, 0, sep)
    for y, w in ((534, 108), (578, 97)):
        c.pill(1017, 1017 + w, y, 6, p.c_name)
    c.rr(969, 612, 1225, 613, 0, sep)
    red = (226, 84, 80, 255)
    for y, w in ((644, 77), (688, 87)):
        c.circle(994, y, 9, red)
        c.pill(1017, 1017 + w, y, 6, red)


def draw_wm(im, sc, dark_text):
    """Плашка @QQattheme с замком в левом нижнем углу холста 1280x842 (sc — масштаб относительно него)."""
    col = (28, 28, 28) if dark_text else (238, 238, 238)
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([10 * sc, 794 * sc, 210 * sc, 831 * sc], radius=18 * sc,
                        fill=(0, 0, 0, 22) if dark_text else (255, 255, 255, 22))
    bx, by = 25 * sc, 811 * sc
    d.rounded_rectangle([bx, by, bx + 15 * sc, by + 12 * sc], radius=3 * sc, fill=col)
    d.arc([bx + 2 * sc, by - 9 * sc, bx + 13 * sc, by + 3 * sc], 180, 330, fill=col, width=max(1, int(2 * sc)))
    d.text((49 * sc, 813 * sc), R.WATERMARK, font=R._font(20 * sc), anchor="lm", fill=col)


class DesktopScene:
    def __init__(self, theme, shot=None, avatar=None, send=False, wallpaper=None, watermark=True, anim="classic"):
        self.p = Pal(theme)
        self.p.avatar, self.p.send, self.p.wall_img = avatar, bool(send), wallpaper
        self.watermark = watermark
        self.shot = shot
        self.anim = anim if anim in R.ANIMS else "classic"
        self.win = self._window()
        self._c = {}

    def _window(self):
        w, h = (WIN[2] - WIN[0]) * S, (WIN[3] - WIN[1]) * S
        if self.shot is not None:
            return cover(self.shot, w, h)
        ph = Image.new("RGB", (w, h), self.p.window[:3])
        mw, mh = (969 - 383) * S, (717 - 115) * S
        ph.paste(R._wall_image(self.p, mw, mh), ((383 - WIN[0]) * S, (115 - WIN[1]) * S))
        draw_window(Ctx(ph, WIN[0], WIN[1]), self.p, ph)
        return ph

    # --- кэши спрайтов по масштабу ---
    def _sprites(self, sc):
        if sc in self._c:
            return self._c[sc]
        win = self.win if sc == S else self.win.resize((self.win.width * sc // S, self.win.height * sc // S), Image.LANCZOS)
        W_, H_ = win.size
        mk = Image.new("L", self.win.size, 0)
        ImageDraw.Draw(mk).rounded_rectangle([0, 0, self.win.width - 1, self.win.height - 1], WR * S, fill=255)
        mk = mk if sc == S else mk.resize((W_, H_), Image.LANCZOS)
        bg = Image.new("RGB", (DW * sc, DH * sc), self.p.outer[:3])
        full = {"win": win, "mask": mk, "bg": bg}
        pieces = []
        for x0, x1 in PANELS:
            a, b = (x0 - WIN[0]) * sc, (x1 - WIN[0]) * sc
            m = 60
            sh = Image.new("L", ((x1 - x0 + 2 * m) * sc, (WIN[3] - WIN[1] + 2 * m) * sc), 0)
            ImageDraw.Draw(sh).rounded_rectangle([m * sc, (m + 10) * sc, (m + x1 - x0) * sc, (m + WIN[3] - WIN[1] + 10) * sc],
                                                  WR * sc, fill=150)
            sh = sh.filter(ImageFilter.GaussianBlur(20 * sc))
            pieces.append({"x0": x0, "img": win.crop((a, 0, b, H_)), "mask": mk.crop((a, 0, b, H_)), "sh": sh, "m": m * sc})
        full["pieces"] = pieces
        shw = Image.new("L", ((WIN[2] - WIN[0] + 120) * sc, (WIN[3] - WIN[1] + 120) * sc), 0)
        ImageDraw.Draw(shw).rounded_rectangle([60 * sc, 70 * sc, (60 + WIN[2] - WIN[0]) * sc, (70 + WIN[3] - WIN[1]) * sc],
                                              WR * sc, fill=150)
        full["shadow"] = shw.filter(ImageFilter.GaussianBlur(22 * sc))
        self._c[sc] = full
        return full

    def _wm(self, im, sc):
        """Метка-плашка с замком — рисуется ПОСЛЕДНЕЙ, поверх всего."""
        draw_wm(im, sc, lum(self.p.outer) > 150)

    def compose(self, sc, offs=None):
        sp = self._sprites(sc)
        im = sp["bg"].copy()
        if offs is None:      # собранное окно целиком
            im.paste((0, 0, 0), ((WIN[0] - 60) * sc, (WIN[1] - 60) * sc), sp["shadow"])
            im.paste(sp["win"], (WIN[0] * sc, WIN[1] * sc), sp["mask"])
        else:
            for pc, (dx, dy) in zip(sp["pieces"], offs):
                x, y = pc["x0"] * sc + int(dx * sc), WIN[1] * sc + int(dy * sc)
                im.paste((0, 0, 0), (x - pc["m"], y - pc["m"]), pc["sh"])
            for pc, (dx, dy) in zip(sp["pieces"], offs):
                x, y = pc["x0"] * sc + int(dx * sc), WIN[1] * sc + int(dy * sc)
                im.paste(pc["img"], (x, y), pc["mask"])
        if self.watermark:
            self._wm(im, sc)
        return im

    def photo(self):
        return self.compose(S).resize((DW, DH), Image.LANCZOS)

    def offsets(self, t):
        io = R.intro_off
        d = D_DIST
        if self.anim == "side":
            return [(io(t, -d, 0.0), 0.0), (0.0, io(t, d, 0.05)), (io(t, d, 0.1), 0.0)]
        if self.anim == "top":
            return [(0.0, io(t, -d, 0.0)), (0.0, io(t, -d, 0.07)), (0.0, io(t, -d, 0.14))]
        return [(0.0, io(t, d, 0.0)), (0.0, io(t, -d, 0.05)), (0.0, io(t, d, 0.1))]

    def frame(self, t, out=960):
        im = self.compose(1, self.offsets(t))
        return im.resize((out, even(out * DH / DW)), Image.LANCZOS)


def render_desktop_preview(theme, shot=None, avatar=None, send=False, wallpaper=None, watermark=True, anim="classic"):
    return DesktopScene(theme, shot, avatar, send, wallpaper, watermark, anim).photo()


def render_desktop_video(theme, out_path, seconds=59, shot=None, out=DW, avatar=None, send=False,
                         wallpaper=None, watermark=True, anim="classic"):
    sc = DesktopScene(theme, shot, avatar, send, wallpaper, watermark, anim)
    h = even(out * DH / DW)
    n_intro = int(round((0.9 + 0.1 + 0.2) * R.FPS))
    intro_len = n_intro / R.FPS
    with tempfile.TemporaryDirectory() as tmp:
        ip, lp = os.path.join(tmp, "intro.mp4"), os.path.join(tmp, "loop.mp4")
        R._encode((sc.frame(i / R.FPS, out) for i in range(n_intro)), ip, out, h=h)
        still = sc.frame(5.0, out)
        R._encode((still for _ in range(R.FPS)), lp, out, h=h)
        k = int(math.ceil(max(0.0, seconds - intro_len))) + 1
        lst = os.path.join(tmp, "l.txt")
        with open(lst, "w") as f:
            f.write(f"file '{ip}'\n" + f"file '{lp}'\n" * k)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-t", str(seconds),
                        "-c", "copy", "-movflags", "+faststart", out_path], check=True)


def render_desktop_gif(theme, out_path, shot=None, avatar=None, send=False, wallpaper=None, watermark=True,
                       anim="classic", width=R.GIF_WIDTH + 240):
    with tempfile.TemporaryDirectory() as tmp:
        mp4 = os.path.join(tmp, "a.mp4")
        render_desktop_video(theme, mp4, 4, shot, DW, avatar, send, wallpaper, watermark, anim)
        R.mp4_to_gif(mp4, out_path, width)
