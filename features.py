"""قسم "ميزاتي": المستخدم كيزيد ميزات بنفسو (اسم + كود بايثون) بلا ما يمس كود التطبيق.

الكود كيتنفذ بـ exec داخل namespace فيه:
    context = {"query": ..., "platform": ..., "user": ...}
وخاصو يحط النتيجة فمتغير سميتو result.
"""
import io
import contextlib
import time

import database


def list_features():
    return database.list_features()


def get_feature(feature_id):
    return database.get_feature(feature_id)


def add_feature(name, code):
    return database.add_feature(name, code)


def toggle_feature(feature_id, enabled):
    database.toggle_feature(feature_id, enabled)


def delete_feature(feature_id):
    database.delete_feature(feature_id)


def run_feature(feature_id, context=None):
    """كنفذو ميزة إلا كانت enabled وكنرجعو result.

    التنفيذ محدود: بلا builtins الخطرة ما أمكن، ومع قمع المخرجات.
    تنبيه: exec ديال كود المستخدم كيبقى فيه خطر، استعملو غير مع كود نتي كاتبو.
    """
    feature = database.get_feature(feature_id)
    if not feature:
        return {"ok": False, "result": "الميزة ما موجوداش."}
    if not feature["enabled"]:
        return {"ok": False, "result": "الميزة مسدودة (disabled). فعلها اللول."}

    ctx = dict(context or {})
    ctx.setdefault("query", "")
    ctx.setdefault("platform", "web")
    ctx.setdefault("user", "local")

    # builtins محدودة: حيدنا open و eval و exec و compile و input
    import builtins
    safe_builtins = {k: getattr(builtins, k) for k in dir(builtins)
                     if k not in ("open", "eval", "exec", "compile", "input", "__import__")}
    namespace = {"context": ctx, "result": None, "__builtins__": safe_builtins}

    stdout = io.StringIO()
    try:
        with contextlib.redirect_stdout(stdout):
            exec(feature["code"] or "", namespace)  # noqa: S102 - ميزة مقصودة مع تحذير
    except Exception as e:
        return {"ok": False, "result": f"وقع خطأ فالميزة: {type(e).__name__}: {e}"}

    result = namespace.get("result")
    printed = stdout.getvalue().strip()
    if result is None and printed:
        result = printed
    return {"ok": True, "result": result if result is not None else "(الكود خدم ولكن ما حط والو فـ result)"}
