"""مزودو الذكاء الاصطناعي: Groq وGemini (بجوج مجانيين).
ask_ai كيختار أوتوماتيك اللي عندو مفتاح، وكيدوز للآخر إلا فشل اللول."""
import os

import requests

GROQ_MODEL = "llama-3.3-70b-versatile"
GEMINI_MODEL = "gemini-2.0-flash"


def _ask_groq(messages):
    """Groq API (متوافق مع OpenAI chat completions)."""
    key = os.environ.get("GROQ_API_KEY")
    if not key:
        raise RuntimeError("no groq key")
    resp = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json={"model": GROQ_MODEL, "messages": messages, "temperature": 0.7, "max_tokens": 1024},
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]


def _ask_gemini(messages):
    """Gemini API (generateContent)."""
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("no gemini key")
    # كنحولو الرسائل لصيغة Gemini
    contents = []
    system_text = ""
    for m in messages:
        if m["role"] == "system":
            system_text = m["content"]
        else:
            contents.append({
                "role": "user" if m["role"] == "user" else "model",
                "parts": [{"text": m["content"]}],
            })
    payload = {"contents": contents}
    if system_text:
        payload["systemInstruction"] = {"parts": [{"text": system_text}]}
    resp = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent?key={key}",
        headers={"Content-Type": "application/json"},
        json=payload,
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()["candidates"][0]["content"]["parts"][0]["text"]


# الترتيب ديال المزودين
_PROVIDERS = [("groq", _ask_groq), ("gemini", _ask_gemini)]


def ask_ai(messages, provider="auto"):
    """كيسول الذكاء الاصطناعي. provider="auto" كيجرب المزودين بالترتيب."""
    if provider == "auto":
        errors = []
        for name, fn in _PROVIDERS:
            try:
                return fn(messages)
            except Exception as e:  # فشل هاد المزود، داز للي بعدو
                errors.append(f"{name}: {e}")
        return ("ما كاين حتى مزود ذكاء اصطناعي خدام دابا. "
                "زيد GROQ_API_KEY ولا GEMINI_API_KEY فملف البيئة (.env) وعاود المحاولة. "
                f"(تفاصيل: {'; '.join(errors)})")
    for name, fn in _PROVIDERS:
        if name == provider:
            try:
                return fn(messages)
            except Exception as e:
                return f"وقع مشكل مع {provider}: {e}"
    return f"مزود غير معروف: {provider}"
