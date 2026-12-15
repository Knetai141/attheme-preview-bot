"""Главная страница сайта: описание бота + кнопка «Перейти в бота» (SEO: мета-теги, hreflang, JSON-LD, FAQ)."""
import html
import json

NAME = "QQ Theme Preview"

TEXT = {
    "ru": {
        "title": "QQ Theme Preview — превью тем Telegram: картинка и анимация за секунды",
        "desc": "Бот для превью тем Telegram: пришли файл .attheme или .tdesktop-theme и получи красивую картинку и анимацию "
                "(MP4 или GIF) для телефона и десктопа. Свои скриншоты, обои, аватарка, редактор с PNG, TGS и эмодзи.",
        "kw": "превью темы telegram, тема телеграм, attheme, tdesktop-theme, бот для тем telegram, анимация темы, оформление канала",
        "h1": "Превью тем Telegram за секунды",
        "sub": "Пришли файл темы — бот соберёт красивое превью и анимацию для телефона и десктопа. "
               "Для постов, каналов и портфолио.",
        "cta": "Перейти в бота", "cta2": "Редактор для ПК", "nav_feat": "Возможности", "nav_how": "Как это работает", "nav_faq": "Вопросы",
        "feat_h": "Возможности",
        "feats": [
            ("Превью и анимация", "Картинка и ролик (MP4 до 59 секунд или GIF) с эффектным появлением: стандартное, сбоку или сверху."),
            ("Телефон и десктоп", "Две версии: как в Telegram на телефоне и как в Telegram Desktop. Темы .attheme и .tdesktop-theme."),
            ("Свои скриншоты и видео", "Вставь свои скриншоты или видео в рамки, смени обои и аватарку чата, переключи кнопку микрофон / отправить."),
            ("Редактор", "Веб-редактор для ПК и мини-приложение: PNG, TGS-стикеры, видео и премиум-эмодзи поверх анимации, файлы — перетаскиванием."),
            ("Русский и английский", "Бот, редактор и страницы работают на двух языках."),
            ("Метка и звёзды", "Метка @QQattheme убирается за звёзды Telegram: за один пост или по подписке на две недели."),
        ],
        "how_h": "Как это работает",
        "steps": ["Открой бота и выбери язык.", "Пришли файл темы (.attheme или .tdesktop-theme) или ссылку на него.",
                  "Получи превью и анимацию, донастрой кнопками под сообщением.", "Сохрани результат или переотправь в свой канал."],
        "faq_h": "Частые вопросы",
        "faq": [
            ("Что такое QQ Theme Preview?", "Это Telegram-бот, который делает красивые превью тем Telegram: картинку и анимацию для телефона и десктопа."),
            ("Какие темы поддерживаются?", "Android-темы (.attheme) и темы Telegram Desktop (.tdesktop-theme, .tdesktop-palette) — файлом или прямой ссылкой."),
            ("Сколько это стоит?", "Пользоваться ботом бесплатно. Метку @QQattheme можно убрать за 15 звёзд Telegram за один пост или за 150 звёзд на 14 дней."),
            ("Нужно ли что-то устанавливать?", "Нет. Всё работает в Telegram, а редактор — ещё и в браузере на компьютере."),
        ],
        "bottom_h": "Попробуй прямо сейчас", "foot_priv": "Политика конфиденциальности", "foot_terms": "Пользовательское соглашение",
        "foot_support": "Поддержка", "alt_phone": "Превью темы Telegram для телефона", "alt_desk": "Превью темы Telegram Desktop",
        "ch": "Каналы", "switch": "English", "switch_url": "/en", "lang": "ru",
    },
    "en": {
        "title": "QQ Theme Preview — Telegram theme previews: image and animation in seconds",
        "desc": "A bot for Telegram theme previews: send a .attheme or .tdesktop-theme file and get a beautiful image and animation "
                "(MP4 or GIF) for phone and desktop. Your own screenshots, wallpaper, avatar, and an editor with PNG, TGS and emoji.",
        "kw": "telegram theme preview, telegram theme, attheme, tdesktop-theme, telegram theme bot, theme animation, channel design",
        "h1": "Telegram theme previews in seconds",
        "sub": "Send a theme file — the bot builds a beautiful preview and animation for phone and desktop. "
               "For posts, channels and portfolios.",
        "cta": "Open the bot", "cta2": "PC editor", "nav_feat": "Features", "nav_how": "How it works", "nav_faq": "FAQ",
        "feat_h": "Features",
        "feats": [
            ("Preview and animation", "An image and a clip (MP4 up to 59 seconds or GIF) with a stylish intro: standard, from the side or from the top."),
            ("Phone and desktop", "Two versions: the Telegram phone look and the Telegram Desktop look. Supports .attheme and .tdesktop-theme."),
            ("Your screenshots and video", "Put your own screenshots or videos into the frames, change the wallpaper and avatar, switch the microphone / send button."),
            ("Editor", "A web editor for PC and a mini app: PNG, TGS stickers, video and premium emoji on top of the animation, drag-and-drop files."),
            ("Russian and English", "The bot, the editor and the pages work in two languages."),
            ("Mark and Stars", "The @QQattheme mark can be removed with Telegram Stars: per post or with a two-week subscription."),
        ],
        "how_h": "How it works",
        "steps": ["Open the bot and choose a language.", "Send a theme file (.attheme or .tdesktop-theme) or a link to it.",
                  "Get the preview and animation, then tweak it with the buttons under the message.", "Save the result or repost it to your channel."],
        "faq_h": "FAQ",
        "faq": [
            ("What is QQ Theme Preview?", "A Telegram bot that makes beautiful Telegram theme previews: an image and an animation for phone and desktop."),
            ("Which themes are supported?", "Android themes (.attheme) and Telegram Desktop themes (.tdesktop-theme, .tdesktop-palette) — as a file or a direct link."),
            ("How much does it cost?", "The bot is free to use. The @QQattheme mark can be removed for 15 Telegram Stars per post or 150 Stars for 14 days."),
            ("Do I need to install anything?", "No. It all works inside Telegram, and the editor also works in a desktop browser."),
        ],
        "bottom_h": "Try it now", "foot_priv": "Privacy Policy", "foot_terms": "Terms of Service",
        "foot_support": "Support", "alt_phone": "Telegram theme preview for phone", "alt_desk": "Telegram Desktop theme preview",
        "ch": "Channels", "switch": "Русский", "switch_url": "/", "lang": "en",
    },
}

CSS = """
:root{--bg:#0f0f11;--card:#1a1a1e;--line:#2a2a30;--tx:#f2f2f4;--mut:#9a9aa4;--ac:#e8473d}
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;background:radial-gradient(1200px 500px at 50% -120px,#2a1614 0,transparent 70%),var(--bg);color:var(--tx);
 font:16px/1.6 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
a{color:inherit}
.wrap{max-width:1040px;margin:0 auto;padding:0 20px}
header{display:flex;align-items:center;justify-content:space-between;gap:16px;padding:18px 0}
.logo{font-weight:800;letter-spacing:.3px;text-decoration:none}.logo b{color:var(--ac)}
nav{display:flex;gap:18px;align-items:center;font-size:14px;color:var(--mut)}
nav a{text-decoration:none}nav a:hover{color:var(--tx)}
.sw{border:1px solid var(--line);border-radius:999px;padding:4px 12px;color:var(--tx)}
.hero{text-align:center;padding:48px 0 26px}
h1{font-size:clamp(32px,6vw,56px);line-height:1.1;margin:0 0 16px}
.sub{max-width:660px;margin:0 auto 28px;color:var(--mut);font-size:18px}
.btns{display:flex;gap:12px;justify-content:center;flex-wrap:wrap}
.btn{display:inline-block;padding:14px 28px;border-radius:12px;background:var(--ac);color:#fff;text-decoration:none;font-weight:700;border:1px solid var(--ac)}
.btn:hover{filter:brightness(1.1)}
.btn.sec{background:transparent;border-color:var(--line);color:var(--tx);font-weight:600}
.btn.sec:hover{border-color:var(--ac)}
.shots{display:grid;grid-template-columns:minmax(0,5fr) minmax(0,7fr);gap:16px;align-items:center;margin:36px 0 10px}
.shots img{width:100%;height:auto;display:block;border-radius:16px;border:1px solid var(--line);box-shadow:0 20px 60px #0008}
h2{font-size:28px;margin:56px 0 18px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:14px}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:20px}
.card h3{margin:0 0 6px;font-size:18px}.card p{margin:0;color:var(--mut)}
ol.steps{counter-reset:s;list-style:none;padding:0;margin:0;display:grid;gap:12px}
ol.steps li{counter-increment:s;display:flex;gap:14px;align-items:center;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px 18px}
ol.steps li:before{content:counter(s);flex:0 0 34px;height:34px;border-radius:50%;background:var(--ac);display:grid;place-items:center;font-weight:800}
details{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 18px;margin-bottom:10px}
summary{cursor:pointer;font-weight:600}details p{margin:10px 0 0;color:var(--mut)}
.cta{text-align:center;padding:30px 0 10px}
footer{border-top:1px solid var(--line);margin-top:60px;padding:26px 0 40px;color:var(--mut);font-size:14px;display:flex;gap:18px;flex-wrap:wrap;justify-content:space-between}
footer a{text-decoration:none}footer a:hover{color:var(--tx)}
@media(max-width:760px){.shots{grid-template-columns:1fr}nav .hide{display:none}}
"""


def render_landing(lang: str, base: str, bot_username: str | None, support_url: str, ch_tg: str, ch_main: str,
                   verify: str = "") -> str:
    t = TEXT[lang]
    base = base.rstrip("/")
    bot_url = f"https://t.me/{bot_username}" if bot_username else support_url
    url_self = f"{base}/" if lang == "ru" else f"{base}/en"
    e = html.escape
    ld = [
        {"@context": "https://schema.org", "@type": "SoftwareApplication", "name": NAME, "description": t["desc"],
         "applicationCategory": "MultimediaApplication", "operatingSystem": "Telegram", "url": url_self,
         "inLanguage": ["ru", "en"], "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
         "image": f"{base}/static/landing/preview-phone.jpg"},
        {"@context": "https://schema.org", "@type": "FAQPage",
         "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in t["faq"]]},
    ]
    feats = "".join(f"<div class='card'><h3>{e(h)}</h3><p>{e(p)}</p></div>" for h, p in t["feats"])
    steps = "".join(f"<li>{e(s)}</li>" for s in t["steps"])
    faq = "".join(f"<details><summary>{e(q)}</summary><p>{e(a)}</p></details>" for q, a in t["faq"])
    return f"""<!doctype html>
<html lang="{t['lang']}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(t['title'])}</title>
<meta name="description" content="{e(t['desc'])}">
<meta name="keywords" content="{e(t['kw'])}">
<link rel="canonical" href="{url_self}">
<link rel="alternate" hreflang="ru" href="{base}/">
<link rel="alternate" hreflang="en" href="{base}/en">
<link rel="alternate" hreflang="x-default" href="{base}/">
<meta property="og:type" content="website"><meta property="og:site_name" content="{NAME}">
<meta property="og:title" content="{e(t['title'])}"><meta property="og:description" content="{e(t['desc'])}">
<meta property="og:url" content="{url_self}"><meta property="og:image" content="{base}/static/landing/preview-phone.jpg">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#0f0f11">
{verify}
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='14' fill='%23e8473d'/%3E%3Ctext x='32' y='43' font-size='30' font-family='sans-serif' font-weight='800' text-anchor='middle' fill='white'%3EQQ%3C/text%3E%3C/svg%3E">
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
<style>{CSS}</style></head>
<body><div class="wrap">
<header><a class="logo" href="{url_self}"><b>QQ</b> Theme Preview</a>
<nav><a class="hide" href="#features">{e(t['nav_feat'])}</a><a class="hide" href="#how">{e(t['nav_how'])}</a><a class="hide" href="#faq">{e(t['nav_faq'])}</a>
<a class="sw" href="{t['switch_url']}" hreflang="{'en' if lang == 'ru' else 'ru'}">{t['switch']}</a></nav></header>
<main>
<section class="hero"><h1>{e(t['h1'])}</h1><p class="sub">{e(t['sub'])}</p>
<div class="btns"><a class="btn" href="{bot_url}" rel="noopener">{e(t['cta'])}</a><a class="btn sec" href="/editor">{e(t['cta2'])}</a></div>
<div class="shots"><img src="/static/landing/preview-phone.jpg" width="820" height="820" alt="{e(t['alt_phone'])}" fetchpriority="high">
<img src="/static/landing/preview-desktop.jpg" width="960" height="632" alt="{e(t['alt_desk'])}" loading="lazy"></div></section>
<section id="features"><h2>{e(t['feat_h'])}</h2><div class="grid">{feats}</div></section>
<section id="how"><h2>{e(t['how_h'])}</h2><ol class="steps">{steps}</ol></section>
<section id="faq"><h2>{e(t['faq_h'])}</h2>{faq}</section>
<section class="cta"><h2>{e(t['bottom_h'])}</h2><div class="btns"><a class="btn" href="{bot_url}" rel="noopener">{e(t['cta'])}</a></div></section>
</main>
<footer><div>{NAME} · {e(t['ch'])}: <a href="https://t.me/{ch_tg}" rel="noopener">@{ch_tg}</a> · <a href="https://t.me/{ch_main}" rel="noopener">@{ch_main}</a></div>
<div><a href="/privacy?lang={t['lang']}">{e(t['foot_priv'])}</a> · <a href="/terms?lang={t['lang']}">{e(t['foot_terms'])}</a> · <a href="{support_url}" rel="noopener">{e(t['foot_support'])}</a></div></footer>
</div></body></html>"""
