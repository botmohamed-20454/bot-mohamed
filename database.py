"""قاعدة البيانات SQLite ديال بوت محمد."""
import os
import sqlite3
import time

DB_PATH = os.environ.get("DB_PATH", os.path.join(os.path.dirname(os.path.abspath(__file__)), "bot.db"))


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """كنصايبو الجداول إلا ما كانوش."""
    conn = get_conn()
    c = conn.cursor()
    c.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)")
    c.execute("""CREATE TABLE IF NOT EXISTS vault (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        username TEXT,
        password BLOB,
        note TEXT
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS autocmds (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        keyword TEXT NOT NULL,
        reply TEXT NOT NULL
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        platform TEXT,
        user_id TEXT,
        role TEXT,
        content TEXT,
        ts REAL
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS features (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        code TEXT,
        enabled INTEGER DEFAULT 1,
        created_at REAL
    )""")
    conn.commit()
    conn.close()


def get_setting(key, default=None):
    conn = get_conn()
    row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    conn.close()
    return row["value"] if row else default


def set_setting(key, value):
    conn = get_conn()
    conn.execute("INSERT INTO settings (key, value) VALUES (?, ?) "
                 "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))
    conn.commit()
    conn.close()


# ---- المحفظة ----
def vault_add(name, username, enc_password, note=""):
    conn = get_conn()
    cur = conn.execute("INSERT INTO vault (name, username, password, note) VALUES (?,?,?,?)",
                       (name, username, enc_password, note))
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return new_id


def vault_list():
    conn = get_conn()
    rows = conn.execute("SELECT id, name, username, note FROM vault ORDER BY id DESC").fetchall()
    conn.close()
    return rows


def vault_get(entry_id):
    conn = get_conn()
    row = conn.execute("SELECT * FROM vault WHERE id=?", (entry_id,)).fetchone()
    conn.close()
    return row


def vault_delete(entry_id):
    conn = get_conn()
    conn.execute("DELETE FROM vault WHERE id=?", (entry_id,))
    conn.commit()
    conn.close()


# ---- الردود التلقائية ----
def autocmds_all():
    conn = get_conn()
    rows = conn.execute("SELECT * FROM autocmds ORDER BY id DESC").fetchall()
    conn.close()
    return rows


def autocmd_add(keyword, reply):
    conn = get_conn()
    conn.execute("INSERT INTO autocmds (keyword, reply) VALUES (?,?)", (keyword, reply))
    conn.commit()
    conn.close()


def autocmd_delete(cmd_id):
    conn = get_conn()
    conn.execute("DELETE FROM autocmds WHERE id=?", (cmd_id,))
    conn.commit()
    conn.close()


def autocmd_match(text):
    """كنقلبو على أول كلمة مفتاحية موجودة فالنص."""
    conn = get_conn()
    rows = conn.execute("SELECT keyword, reply FROM autocmds").fetchall()
    conn.close()
    low = text.lower()
    for row in rows:
        if row["keyword"].lower() in low:
            return row["reply"]
    return None


# ---- السجل (الذاكرة) ----
def save_history(platform, user_id, role, content):
    conn = get_conn()
    conn.execute("INSERT INTO history (platform, user_id, role, content, ts) VALUES (?,?,?,?,?)",
                 (platform, user_id, role, content, time.time()))
    conn.commit()
    conn.close()


def get_history(platform, user_id, limit=10):
    """كنجيبو آخر الرسائل ديال مستخدم معين فمنصة معينة."""
    conn = get_conn()
    rows = conn.execute(
        "SELECT role, content FROM history WHERE platform=? AND user_id=? ORDER BY id DESC LIMIT ?",
        (platform, user_id, limit)).fetchall()
    conn.close()
    return list(reversed(rows))


def stats():
    """إحصائيات بسيطة للوحة التحكم."""
    conn = get_conn()
    out = {
        "messages": conn.execute("SELECT COUNT(*) c FROM history").fetchone()["c"],
        "vault": conn.execute("SELECT COUNT(*) c FROM vault").fetchone()["c"],
        "autocmds": conn.execute("SELECT COUNT(*) c FROM autocmds").fetchone()["c"],
        "features": conn.execute("SELECT COUNT(*) c FROM features WHERE enabled=1").fetchone()["c"],
    }
    conn.close()
    return out


# ---- ميزاتي ----
def list_features():
    conn = get_conn()
    rows = conn.execute("SELECT * FROM features ORDER BY id DESC").fetchall()
    conn.close()
    return rows


def get_feature(feature_id):
    conn = get_conn()
    row = conn.execute("SELECT * FROM features WHERE id=?", (feature_id,)).fetchone()
    conn.close()
    return row


def add_feature(name, code):
    conn = get_conn()
    cur = conn.execute("INSERT INTO features (name, code, created_at) VALUES (?,?,?)",
                       (name, code, time.time()))
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return new_id


def toggle_feature(feature_id, enabled):
    conn = get_conn()
    conn.execute("UPDATE features SET enabled=? WHERE id=?", (1 if enabled else 0, feature_id))
    conn.commit()
    conn.close()


def delete_feature(feature_id):
    conn = get_conn()
    conn.execute("DELETE FROM features WHERE id=?", (feature_id,))
    conn.commit()
    conn.close()
