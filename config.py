import os

WM_STARS = int(os.getenv("WM_STARS", "15"))        # убрать метку на один пост
SUB_STARS = int(os.getenv("SUB_STARS", "150"))     # подписка
SUB_DAYS = int(os.getenv("SUB_DAYS", "14"))        # срок подписки (две недели)
NOWM_WINDOW = 600                                  # после отправки поста «без метки» ещё 10 минут правок бесплатно
SUPPORT_URL = os.getenv("SUPPORT_URL", "https://t.me/Luvkryacan")
CH_TG = os.getenv("CH_TG", "QQattheme")
CH_MAIN = os.getenv("CH_MAIN", "infoaboutqq")
EMOJI_PRIVACY = "5837003105228558796"
EMOJI_TERMS = "5294370717939293389"
EMOJI_CH_TG = "5222210087635968247"
EMOJI_CH_MAIN = "5445169643926887499"
_dom = os.getenv("RAILWAY_PUBLIC_DOMAIN", "")
WEBAPP_URL = (os.getenv("WEBAPP_URL") or (f"https://{_dom}" if _dom else "")).rstrip("/")

EDITOR_URL = f"{WEBAPP_URL}/editor" if WEBAPP_URL else ""   # сайт: / — описание бота, /editor — редактор
