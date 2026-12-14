"""Мини-хранилище (SQLite): язык, оплаченные посты (кредиты), подписка, журнал платежей.
На Railway подключи Volume и укажи DATA_DIR (например /data), иначе файл пропадёт при деплое."""
import os
import sqlite3
import threading
import time

DB_PATH = os.getenv("DB_PATH") or os.path.join(os.getenv("DATA_DIR", "data"), "bot.db")
_lock = threading.Lock()
_db: sqlite3.Connection | None = None


def init():
    global _db
    os.makedirs(os.path.dirname(os.path.abspath(DB_PATH)), exist_ok=True)
    _db = sqlite3.connect(DB_PATH, check_same_thread=False)
    _db.execute("CREATE TABLE IF NOT EXISTS users(uid INTEGER PRIMARY KEY, lang TEXT, credits INTEGER NOT NULL DEFAULT 0,"
                " sub_until INTEGER NOT NULL DEFAULT 0, created INTEGER NOT NULL)")
    _db.execute("CREATE TABLE IF NOT EXISTS payments(charge_id TEXT PRIMARY KEY, uid INTEGER, kind TEXT, stars INTEGER, ts INTEGER)")
    _db.execute("CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT)")
    _db.commit()


def get_setting(key: str, default=None):
    with _lock:
        r = _db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return r[0] if r else default


def set_setting(key: str, value):
    with _lock:
        _db.execute("INSERT INTO settings(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                    (key, str(value)))
        _db.commit()


def _row(uid):
    r = _db.execute("SELECT lang, credits, sub_until FROM users WHERE uid=?", (uid,)).fetchone()
    if r is None:
        _db.execute("INSERT INTO users(uid, created) VALUES(?, ?)", (uid, int(time.time())))
        _db.commit()
        return None, 0, 0
    return r


def get(uid: int) -> dict:
    with _lock:
        lang, credits, sub = _row(uid)
    return {"lang": lang, "credits": credits, "sub_until": sub, "sub_active": sub > time.time()}


def set_lang(uid: int, lang: str):
    with _lock:
        _row(uid)
        _db.execute("UPDATE users SET lang=? WHERE uid=?", (lang, uid))
        _db.commit()


def add_credit(uid: int, n: int = 1):
    with _lock:
        _row(uid)
        _db.execute("UPDATE users SET credits=credits+? WHERE uid=?", (n, uid))
        _db.commit()


def consume_credit(uid: int) -> bool:
    with _lock:
        _row(uid)
        cur = _db.execute("UPDATE users SET credits=credits-1 WHERE uid=? AND credits>0", (uid,))
        _db.commit()
        return cur.rowcount > 0


def extend_sub(uid: int, days: int) -> int:
    with _lock:
        _, _, sub = _row(uid)
        until = int(max(sub, time.time()) + days * 86400)
        _db.execute("UPDATE users SET sub_until=? WHERE uid=?", (until, uid))
        _db.commit()
        return until


def record_payment(charge_id: str, uid: int, kind: str, stars: int) -> bool:
    """False, если этот платёж уже учтён (защита от повторной выдачи)."""
    with _lock:
        try:
            _db.execute("INSERT INTO payments VALUES(?,?,?,?,?)", (charge_id, uid, kind, stars, int(time.time())))
            _db.commit()
            return True
        except sqlite3.IntegrityError:
            return False
