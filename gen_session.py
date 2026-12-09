"""Один раз локально: python gen_session.py → получишь TG_SESSION для Railway."""
from telethon.sync import TelegramClient
from telethon.sessions import StringSession

api_id = int(input("API_ID: "))
api_hash = input("API_HASH: ").strip()
with TelegramClient(StringSession(), api_id, api_hash) as c:   # спросит телефон и код
    print("\nTG_SESSION=" + c.session.save())
