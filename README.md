# بوت محمد 🤖

مساعد شخصي ذكي: تطبيق ويب Flask + SQLite، كيهدر بكل اللغات، فيه لوحة تحكم، محادثة ذكية،
محفظة كلمات سر مشفرة، ردود تلقائية، وقسم "ميزاتي" فين تزيد ميزات بنفسك بلا ما تمس الكود.

## التشغيل المحلي

```bash
pip install -r requirements.txt
cp .env.example .env    # وبدّل القيم
python main.py
```

من بعد حل المتصفح فـ http://localhost:5000 ودخل بالكود (الافتراضي: `12345`).

للإنتاج (كيخدم 24/24):

```bash
gunicorn main:app --bind 0.0.0.0:5000 --workers 2 --threads 4 --timeout 60
```

## المفاتيح (.env)

- `ACCESS_CODE` — كود الدخول للوحة التحكم.
- `SECRET_KEY` — سر الجلسات ديال Flask.
- `VAULT_KEY` — مفتاح تشفير المحفظة (Fernet + PBKDF2, 200000 دورة). ما تضيعوش، بلا بيه ما تفكش التشفير.
- `GROQ_API_KEY` — مجاني من https://console.groq.com (النموذج llama-3.3-70b-versatile).
- `GEMINI_API_KEY` — مجاني من https://aistudio.google.com (النموذج gemini-2.0-flash).
  البوت كيختار أوتوماتيك اللي عندو مفتاح، وكيدوز للآخر إلا فشل اللول.
- مفاتيح WhatsApp / Telegram / Discord اختيارية باش تربط البوت بالمنصات.

## النشر فـ Render (مجاني)

1. سير لـ https://render.com وسجل دخولك.
2. دير New → Web Service، وربط مستودع Git فيه هاد الملفات (ولا ارفعهم لـ GitHub اللول).
3. Render كيقرا `render.yaml` أوتوماتيك، ولا اختار:
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `gunicorn main:app --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 60`
4. زيد متغيرات البيئة (على الأقل `ACCESS_CODE` و `VAULT_KEY` و `GROQ_API_KEY`).
5. دير Deploy. غادي يعطيك رابط بحال `https://bot-mohamed.onrender.com`.
6. الصحة: `/health` كيرجع `{"status":"ok"}` — استعملو مع UptimeRobot (مجاني) باش يبقى السيرفر فيقظ 24/24.

## تنصيبو كتطبيق على التلفون (PWA)

حل الرابط ديال Render فالمتصفح ديال التلفون:
- **Android (Chrome):** قائمة ⋮ → "تنصيب التطبيق" / "Add to Home screen".
- **iPhone (Safari):** زر المشاركة → "Add to Home Screen".

كيولي عندك أيقونة بحال أي تطبيق، وكيخدم بملء الشاشة.

## ربط Webhooks

### WhatsApp (Meta)
1. سير لـ https://developers.facebook.com وصاوب تطبيق، وزيد منتج WhatsApp.
2. فـ Configuration → Webhook: URL = `https://YOUR-APP.onrender.com/webhook/whatsapp`
   و Verify Token = نفس `WHATSAPP_VERIFY_TOKEN` ديالك.
3. فعل الاشتراك فـ `messages`.
4. حط `WHATSAPP_TOKEN` و `WHATSAPP_PHONE_ID` فـ .env.

### Telegram
1. هدر مع @BotFather فتيليغرام وصاوب بوت، غادي يعطيك التوكن.
2. حطو فـ `TELEGRAM_TOKEN`.
3. سجل الـ webhook:
   ```
   https://api.telegram.org/bot<TOKEN>/setWebhook?url=https://YOUR-APP.onrender.com/webhook/telegram
   ```

## البنية

```
bot-mohamed/
├── main.py          # الروابط والمنطق
├── database.py      # SQLite: settings, vault, autocmds, history, features
├── vault.py         # تشفير Fernet + PBKDF2HMAC (SHA256, 200000)
├── providers.py     # Groq + Gemini مع fallback أوتوماتيك
├── features.py      # تنفيذ ميزات المستخدم (exec محدود + تحذير)
├── requirements.txt
├── Procfile
├── render.yaml
├── .env.example
└── templates/       # واجهة RTL عربية، dark theme، responsive
```

## الأمان

- كلمات السر فالمحفظة مشفرة (Fernet) وما كتخزنش بصيغة مقروءة.
- ما كاين حتى سر فالكود، كولشي فـ .env.
- تنفيذ "ميزاتي" محدود (بلا open/eval/exec/استيراد) ولكن exec كيبقى حساس:
  زيد غير كود كتثق فيه.
