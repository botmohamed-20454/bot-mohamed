"""مزودو الذكاء الاصطناعي: Groq وGemini (بجوج مجانيين).
ask_ai كيختار أوتوماتيك اللي عندو مفتاح، وكيدوز للآخر إلا فشل اللول."""
import os

import requests

GROQ_MODEL = "openai/gpt-oss-120b"
GEMINI_MODEL = "gemini-2.5-flash"


def _ask_groq(messages):
    """Groq API (متوافق مع OpenAI chat completions)."""
    key = os.environ.get("GROQ_API_KEY")
    if not key:
        raise RuntimeError("no groq key")
    resp = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json={"model": GROQ_MODEL, "messages": messages, "temperature": 0.7, "max_tokens": 4096},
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
        return ("لا يوجد مزود ذكاء اصطناعي يعمل حالياً. "
                "أضف GROQ_API_KEY أو GEMINI_API_KEY في ملف .env ثم أعد المحاولة. "
                f"(التفاصيل: {'; '.join(errors)})")
    for name, fn in _PROVIDERS:
        if name == provider:
            try:
                return fn(messages)
            except Exception as e:
                return f"حدثت مشكلة مع {provider}: {e}"
    return f"مزود غير معروف: {provider}"


VISION_MODEL = "qwen/qwen3.8-27b"
STT_MODEL = "whisper-large-v3"


def transcribe(audio_bytes, filename="voice.webm", mime="audio/webm"):
    """تحويل الصوت إلى نص (Groq Whisper)."""
    key = os.environ.get("GROQ_API_KEY")
    if not key:
        return ""
    resp = requests.post(
        "https://api.groq.com/openai/v1/audio/transcriptions",
        headers={"Authorization": f"Bearer {key}"},
        files={"file": (filename, audio_bytes, mime)},
        data={"model": STT_MODEL, "response_format": "json"},
        timeout=60,
    )
    resp.raise_for_status()
    return (resp.json().get("text") or "").strip()


def ask_vision(system_prompt, text, image_b64, mime="image/jpeg"):
    """فهم الصور (Groq vision)."""
    key = os.environ.get("GROQ_API_KEY")
    if not key:
        return "لا يوجد مفتاح GROQ_API_KEY."
    content = [{"type": "text", "text": text or "صف هذه الصورة واشرح ما فيها."},
               {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{image_b64}"}}]
    try:
        resp = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            json={"model": VISION_MODEL,
                  "messages": [{"role": "system", "content": system_prompt},
                               {"role": "user", "content": content}],
                  "max_tokens": 2048},
            timeout=60,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]
    except Exception as e:
        return f"تعذّر تحليل الصورة: {e}"
