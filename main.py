"""بوت محمد — تطبيق ويب Flask: لوحة تحكم، محادثة ذكية، محفظة مشفرة، ردود تلقائية، ميزاتي، و webhooks."""
import functools
import json
import os

from dotenv import load_dotenv
from flask import (Flask, abort, jsonify, redirect, render_template, request,
                   session, url_for)

load_dotenv()

import database
import features
import providers
import vault as vault_crypto

# البرومبت الرئيسي ديال البوت
SYSTEM_PROMPT = ("نتا مساعد شخصي ذكي كتهدر بكل اللغات (العربية، الدارجة المغربية، الفرنسية، "
                 "الإنجليزية، الإسبانية، وغيرها). جاوب بنفس لغة الرسالة. كون مختصر، دقيق "
                 "فالمعلومات، ودود، ومفيد. إلا ما عرفتيش شي حاجة قول ما عرفتش، ما تخترعش.")

import glob as _glob
from flask import send_file
_here = os.path.dirname(os.path.abspath(__file__))
_tpl = os.path.join(_here, "templates", "templates")
app = Flask(__name__, template_folder=_tpl if os.path.isdir(_tpl) else "templates")


@app.route("/static/icon-<int:size>.png")
def _icon(size):
    for d in (os.path.join(_here, "static"), _here):
        hits = _glob.glob(os.path.join(d, "*icon-%d.png" % size))
        if hits:
            return send_file(hits[0], mimetype="image/png")
    return ("", 404)
app.secret_key = os.environ.get("SECRET_KEY") or os.urandom(32)

database.init_db()


# ---- الدخول ----
def get_access_code():
    """كود الدخول: من قاعدة البيانات إلا تبدل، وإلا من البيئة."""
    return database.get_setting("access_code") or os.environ.get("ACCESS_CODE", "12345")


def login_required(view):
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("auth"):
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


@app.route("/", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        if request.form.get("code") == get_access_code():
            session["auth"] = True
            return redirect(url_for("dashboard"))
        error = "الكود غلط، عاود."
    return render_template("login.html", error=error)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ---- لوحة التحكم ----
@app.route("/dashboard")
@login_required
def dashboard():
    s = database.stats()
    # حالة المنصات: خضرة إلا كانت المفاتيح موجودة
    platforms = {
        "Groq AI": bool(os.environ.get("GROQ_API_KEY")),
        "Gemini AI": bool(os.environ.get("GEMINI_API_KEY")),
        "WhatsApp": bool(os.environ.get("WHATSAPP_TOKEN")),
        "Telegram": bool(os.environ.get("TELEGRAM_TOKEN")),
        "Discord": bool(os.environ.get("DISCORD_PUBLIC_KEY")),
    }
    return render_template("dashboard.html", stats=s, platforms=platforms)


@app.route("/settings", methods=["POST"])
@login_required
def settings_update():
    """تبديل كود الدخول."""
    new_code = (request.form.get("new_code") or "").strip()
    if new_code:
        database.set_setting("access_code", new_code)
    return redirect(url_for("dashboard"))


# ---- المحفظة المشفرة ----
@app.route("/vault", methods=["GET", "POST"])
@login_required
def vault_page():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        note = request.form.get("note", "").strip()
        if name and password:
            database.vault_add(name, username, vault_crypto.encrypt(password), note)
        return redirect(url_for("vault_page"))
    return render_template("vault.html", entries=database.vault_list())


@app.route("/vault/reveal/<int:entry_id>")
@login_required
def vault_reveal(entry_id):
    """كنرجعو كلمة السر مفكوكة التشفير (JSON) باش ما تبقاش فاللائحة."""
    row = database.vault_get(entry_id)
    if not row:
        abort(404)
    return jsonify({"password": vault_crypto.decrypt(row["password"])})


@app.route("/vault/delete/<int:entry_id>", methods=["POST"])
@login_required
def vault_delete(entry_id):
    database.vault_delete(entry_id)
    return redirect(url_for("vault_page"))


# ---- المحادثة ----
def handle_message(platform, user_id, text):
    """منطق الرد: 1) ردود تلقائية 2) الذكاء الاصطناعي مع الذاكرة 3) تخزين السجل."""
    text = (text or "").strip()
    if not text:
        return ""
    # 1) الردود التلقائية
    auto = database.autocmd_match(text)
    if auto:
        database.save_history(platform, user_id, "user", text)
        database.save_history(platform, user_id, "assistant", auto)
        return auto
    # 2) الذكاء الاصطناعي مع آخر 10 رسائل
    history = database.get_history(platform, user_id, limit=10)
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages.extend({"role": h["role"], "content": h["content"]} for h in history)
    messages.append({"role": "user", "content": text})
    reply = providers.ask_ai(messages)
    # 3) التخزين
    database.save_history(platform, user_id, "user", text)
    database.save_history(platform, user_id, "assistant", reply)
    return reply


@app.route("/chat", methods=["GET", "POST"])
@login_required
def chat():
    if request.method == "POST":
        data = request.get_json(silent=True) or request.form
        text = data.get("message", "")
        reply = handle_message("web", "local", text)
        return jsonify({"reply": reply})
    history = database.get_history("web", "local", limit=50)
    return render_template("chat.html", history=history)


# ---- الردود التلقائية ----
@app.route("/autocmds", methods=["GET", "POST"])
@login_required
def autocmds():
    if request.method == "POST":
        keyword = request.form.get("keyword", "").strip()
        reply = request.form.get("reply", "").strip()
        if keyword and reply:
            database.autocmd_add(keyword, reply)
        return redirect(url_for("autocmds"))
    return render_template("autocmds.html", cmds=database.autocmds_all())


@app.route("/autocmds/delete/<int:cmd_id>", methods=["POST"])
@login_required
def autocmd_delete(cmd_id):
    database.autocmd_delete(cmd_id)
    return redirect(url_for("autocmds"))


# ---- ميزاتي ----
@app.route("/features", methods=["GET", "POST"])
@login_required
def features_page():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        code = request.form.get("code", "")
        if name and code.strip():
            features.add_feature(name, code)
        return redirect(url_for("features_page"))
    return render_template("features.html", feats=features.list_features())


@app.route("/features/run/<int:feature_id>", methods=["POST"])
@login_required
def feature_run(feature_id):
    data = request.get_json(silent=True) or request.form
    query = data.get("query", "")
    result = features.run_feature(feature_id, {"query": query, "platform": "web", "user": "local"})
    return jsonify(result)


@app.route("/features/toggle/<int:feature_id>", methods=["POST"])
@login_required
def feature_toggle(feature_id):
    f = features.get_feature(feature_id)
    if f:
        features.toggle_feature(feature_id, not f["enabled"])
    return redirect(url_for("features_page"))


@app.route("/features/delete/<int:feature_id>", methods=["POST"])
@login_required
def feature_delete(feature_id):
    features.delete_feature(feature_id)
    return redirect(url_for("features_page"))


# ---- Webhooks ديال المنصات ----
@app.route("/webhook/whatsapp", methods=["GET"])
def whatsapp_verify():
    """التحقق ديال Meta: كيرد challenge إلا تطابق التوكن."""
    if request.args.get("hub.verify_token") == os.environ.get("WHATSAPP_VERIFY_TOKEN"):
        return request.args.get("hub.challenge", "")
    return "Forbidden", 403


@app.route("/webhook/whatsapp", methods=["POST"])
def whatsapp_webhook():
    """كنستقبلو رسايل WhatsApp وكنردو."""
    data = request.get_json(silent=True) or {}
    try:
        for entry in data.get("entry", []):
            for change in entry.get("changes", []):
                for msg in change.get("value", {}).get("messages", []):
                    user_id = msg.get("from")
                    text = msg.get("text", {}).get("body", "")
                    if user_id and text:
                        reply = handle_message("whatsapp", user_id, text)
                        _whatsapp_send(user_id, reply)
    except Exception as e:
        app.logger.error(f"whatsapp webhook error: {e}")
    return jsonify({"status": "ok"})


def _whatsapp_send(to, text):
    token = os.environ.get("WHATSAPP_TOKEN")
    phone_id = os.environ.get("WHATSAPP_PHONE_ID")
    if not (token and phone_id):
        return
    import requests as rq
    rq.post(f"https://graph.facebook.com/v21.0/{phone_id}/messages",
            headers={"Authorization": f"Bearer {token}"},
            json={"messaging_product": "whatsapp", "to": to,
                  "type": "text", "text": {"body": text}}, timeout=15)


@app.route("/webhook/telegram", methods=["POST"])
def telegram_webhook():
    """كنستقبلو رسايل Telegram وكنردو."""
    data = request.get_json(silent=True) or {}
    msg = data.get("message") or {}
    chat_id = (msg.get("chat") or {}).get("id")
    text = msg.get("text", "")
    if chat_id and text:
        reply = handle_message("telegram", str(chat_id), text)
        _telegram_send(chat_id, reply)
    return jsonify({"status": "ok"})


def _telegram_send(chat_id, text):
    token = os.environ.get("TELEGRAM_TOKEN")
    if not token:
        return
    import requests as rq
    rq.post(f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": text}, timeout=15)


@app.route("/webhook/discord", methods=["POST"])
def discord_webhook():
    """Discord interactions (slash commands)."""
    pub = os.environ.get("DISCORD_PUBLIC_KEY", "")
    try:
        from nacl.signing import VerifyKey  # PyNaCl: تحقق من توقيع Discord
        vk = VerifyKey(bytes.fromhex(pub))
        vk.verify(bytes.fromhex(request.headers.get("X-Signature-Ed25519", "")),
                  (request.headers.get("X-Signature-Timestamp", "") + request.get_data(as_text=True)).encode())
    except Exception:
        return "Invalid signature", 401
    data = request.get_json(silent=True) or {}
    if data.get("type") == 1:  # PING
        return jsonify({"type": 1})
    content = (data.get("data", {}).get("options") or [{}])[0].get("value", "")
    reply = handle_message("discord", str(data.get("member", {}).get("user", {}).get("id", "?")), content)
    return jsonify({"type": 4, "data": {"content": reply}})


# ---- صحة التطبيق (باش يبقى خدام 24/24 مع monitoring) ----
@app.route("/health")
def health():
    return jsonify({"status": "ok"})


# ---- PWA (باش يتنصب كتطبيق على التلفون) ----
@app.route("/manifest.json")
def manifest():
    return jsonify({
        "name": "بوت محمد",
        "short_name": "بوت محمد",
        "description": "مساعد شخصي ذكي: محادثة، محفظة مشفرة، ردود تلقائية وميزاتي",
        "start_url": "/dashboard",
        "display": "standalone",
        "dir": "rtl",
        "lang": "ar",
        "background_color": "#0b1220",
        "theme_color": "#22c55e",
        "icons": [
            {"src": "/static/icon-192.png", "sizes": "192x192", "type": "image/png"},
            {"src": "/static/icon-512.png", "sizes": "512x512", "type": "image/png"},
        ],
    })


@app.route("/sw.js")
def service_worker():
    # service worker بسيط: كيخبّي الصفحات الثابتة باش التطبيق يفتح بسرعة
    js = """
const CACHE = 'bot-mohamed-v1';
self.addEventListener('install', e => self.skipWaiting());
self.addEventListener('activate', e => e.waitUntil(clients.claim()));
self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET') return;
  e.respondWith(fetch(e.request).catch(() => caches.match(e.request)));
});
"""
    return app.response_class(js, mimetype="application/javascript")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
