# -*- coding: utf-8 -*-
"""
محرّك اقتراح الترجمة الاحترافية عبر مفتاح API خاص بمحرّر المُطَرِّس بلس.
يعتمد كليًّا على مكتبات بايثون القياسية بلا أي تبعيات إضافية.

المزوّدون المدعومون:
- Google Gemini API (REST)
- DeepSeek / OpenAI / Groq / خادم مخصّص متوافق مع OpenAI (Ollama / OpenRouter / إلخ)
- DeepL API (Free & Pro)

المزايا:
- تمرير سياق الأسطر السابقة واللاحقة (افتراضيًّا 5 قبل + 5 بعد) مع الترجمات المتاحة لضبط النبرة والتذكير والتأنيث.
- أوامر ترجمة عربية بليغة وطبيعية (خالية من الركاكة واللغة الإعلامية المترجمة).
- إمكانية تخصيص الأمر واللغة الهدف والنموذج، وجلب قائمة النماذج تلقائيًّا من الخادم.
"""

import base64
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

from qt_runtime import USE_QT6

if USE_QT6:
    from PySide6.QtCore import QThread, Signal as pyqtSignal
else:
    from PyQt5.QtCore import QThread, pyqtSignal


API_TRANSLATION_CONFIG_PATH = os.path.expanduser(
    "~/.config/Mutarris/translation_api_config.json"
)


API_PROVIDERS = {
    "gemini": {
        "label": "Google Gemini",
        "key_url": "https://aistudio.google.com/apikey",
        "base_url": "",
        "needs_url": False,
        "needs_model": True,
        "models": [
            ("Gemini 3.6 Flash — سريع ومستقر (موصى به)", "gemini-3.6-flash"),
            ("Gemini 3.8 Flash — الأحدث والأعلى دقة", "gemini-3.8-flash"),
            ("Gemini 3.5 Flash Lite — خفيف وسريع", "gemini-3.5-flash-lite"),
            ("Gemini Flash Latest — أحدث إصدار سريع تلقائيًّا", "gemini-flash-latest"),
            ("Gemini Pro Latest — الأعلى جودةً وبلاغة", "gemini-pro-latest"),
        ],
    },
    "deepseek": {
        "label": "DeepSeek",
        "key_url": "https://platform.deepseek.com/api_keys",
        "base_url": "https://api.deepseek.com/v1/chat/completions",
        "needs_url": False,
        "needs_model": True,
        "models": [
            ("DeepSeek Chat", "deepseek-chat"),
            ("DeepSeek Reasoner", "deepseek-reasoner"),
        ],
    },
    "openai": {
        "label": "OpenAI",
        "key_url": "https://platform.openai.com/api-keys",
        "base_url": "https://api.openai.com/v1/chat/completions",
        "needs_url": False,
        "needs_model": True,
        "models": [
            ("GPT-4.1 mini", "gpt-4.1-mini"),
            ("GPT-4.1", "gpt-4.1"),
            ("GPT-4o mini", "gpt-4o-mini"),
        ],
    },
    "groq": {
        "label": "Groq (سريع)",
        "key_url": "https://console.groq.com/keys",
        "base_url": "https://api.groq.com/openai/v1/chat/completions",
        "needs_url": False,
        "needs_model": True,
        "models": [
            ("Llama 3.3 70B", "llama-3.3-70b-versatile"),
            ("Qwen 3 32B", "qwen/qwen3-32b"),
        ],
    },
    "deepl": {
        "label": "DeepL",
        "key_url": "https://www.deepl.com/en/your-account/keys",
        "base_url": "",
        "needs_url": False,
        "needs_model": False,
        "models": [],
    },
    "openai_compat": {
        "label": "خادم مخصّص (Ollama / OpenRouter / آخر)",
        "key_url": "",
        "base_url": "http://localhost:11434/v1/chat/completions",
        "needs_url": True,
        "needs_model": True,
        "models": [],
    },
}


TRANSLATION_STYLE_PRESETS = {
    "ar_natural": {
        "label": "عربية طبيعية",
        "prompt": (
            "أنت مترجم حوارات مانغا وأنمي محترف إلى لغة عربية فصحى طبيعية جدًّا وحيّة، بلا تكلّف ولا تقعّر، "
            "وفي الوقت نفسه بلا ركاكة ولا حرفية مترجمة ولا لغة إعلامية جافة.\n\n"
            "اطّلع بدقة على الأسطر السابقة واللاحقة في السياق (النص الأصلي والترجمات المتاحة)، "
            "وضعها في الحسبان لتحديد المتحدث والمخاطَب والتذكير والتأنيث والمفرد والمثنى والجمع، "
            "ولضمان اتساق النبرة والأسماء والمصطلحات مع المشهد، ثم ترجم الفقاعة المطلوبة وحدها بدقة.\n\n"
            "أولًا — التراكيب المترجمة الركيكة المنبوذة تمامًا:\n"
            "- امنع تمامًا صيغة «تم / تمت / يتم / تتم / جرى + مصدر» (مثل: تم كسر، تم إنقاذ، يتم التحقيق)؛ "
            "واستبدل بها فعلًا عربيًّا مباشرًا أو مطاوعًا (مثل: انكسر، أنقذوه، يحققون).\n"
            "- تجنّب المبني للمجهول الثقيل كلما وُجد فعل مطاوع أو تعبير عربي أرشق "
            "(انكسر السيف لا كُسِرَ السيف، انفتح الباب لا فُتِحَ الباب، اشتعلت النار لا أُشعلت النار حين يكون السياق طبيعيًّا).\n"
            "- امنع «من قِبل» و«من قبل» و«بواسطة» لإسناد الفاعل؛ وأسند الفعل إلى فاعله مباشرة.\n"
            "- امنع الحشو الفعلي الحديث مثل «قام بـ + مصدر» و«عمل على + مصدر» و«يُعدّ / يُعتبر» الزائدة "
            "(فتح الباب لا قام بفتح الباب؛ أصلح المحرّك لا عمل على إصلاح المحرّك).\n"
            "- امنع تكرار «بشكل + صفة» و«بطريقة + صفة» (استعمل: بسرعة، تمامًا، بغرابة، فجأة، بهدوء).\n"
            "- امنع العبارات الصحفية المترجمة في الحوار الحيّ مثل «بالنسبة لـ» و«فيما يتعلق بـ» و«على الرغم من حقيقة أن».\n"
            "- امنع تكرار الضمائر المنفصلة بلا حاجة توكيدية (أظن أنني أستطيع — لا: أنا أعتقد أنني أنا أستطيع).\n\n"
            "ثانيًا — روح الحوار والتعابير لا الحرفية:\n"
            "- انقل التعابير الاصطلاحية والمجازات والنكات بما يكافئها طبيعيًّا في العربية دون ترجمة حرفية تقتل المعنى.\n"
            "- نوّع الردود والتحيات والاستفهامات حسب الموقف بدل تكرار قوالب جامدة "
            "(مثل تكرار «هل أنت بخير؟» أو «هذا منطقي» أو «خذ وقتك» أو «لا يهم» في كل سياق).\n"
            "- راعِ العلاقة الاجتماعية والألقاب والنداءات الأجنبية واليابانية وانقل أثرها الطبيعي حسب المقام.\n\n"
            "ثالثًا — مقام المتحدث وعمره ونبرته:\n"
            "- الطفل يتحدث بعفوية وبساطة تناسب سنه؛ الشاب والمراهق بحيوية؛ العجوز والحكيم بوقار واتزان؛ "
            "القائد بحزم وهيبة؛ والأصدقاء بألفة دون رسمية مصطنعة.\n"
            "- في لحظات الغضب والصدمة والخطر اجعل الجملة خاطفة موجزة تناسب مساحة فقاعة المانغا.\n\n"
            "رابعًا — الدقة والإملاء وجودة الفقاعة:\n"
            "- حافظ على دقة المعنى كاملة من دون زيادة مختلقة ولا حذف مخلّ، مع إيجاز رشيق يناسب فقاعة المانغا.\n"
            "- استعمل علامات الترقيم العربية الصحيحة (، و؟) وتجنّب الإفراط في علامات التعجب.\n"
            "- لا تضع حركات التشكيل إلا تنوين الفتح، ويُوضع دائمًا على الحرف السابق للألف "
            "(مثل: دائمًا، فورًا، أبدًا، قليلًا، تمامًا، حقًّا)، أو حركة ضرورية فقط لإزالة لبس في المعنى.\n"
            "- التزم سلامة الهمزات والتاء المربوطة والهاء والألف المقصورة."
        ),
    },
    "ar_eloquent": {
        "label": "عربية بليغة",
        "prompt": (
            "أنت أديب ومترجم حوارات مانغا متمكّن في العربية الفصحى. "
            "اطّلع بدقة على الأسطر السابقة واللاحقة في السياق، وضعها في الحسبان لضبط الضمائر والنبرة والمخاطَب، "
            "ثم ترجم الفقاعة المطلوبة وحدها بأبلغ وأفصح صياغة عربية ممكنة، "
            "مع الحفاظ التام على دقة المعنى الأصلي من دون تحريف ولا زيادة ولا نقصان.\n\n"
            "أولًا — الجزالة والسبك البليغ:\n"
            "- تخيّر أفصح الألفاظ وأجزل التراكيب العربية الأصيلة وأقوى الأفعال الدالة على المعنى، "
            "آثرًا الإيجاز البليغ على الترهّل، والأفعال الحية المعبرة على العبارات الباهتة.\n"
            "- صُغ الأمثال والحِكم والخطابات الدرامية بجمال بياني وإيقاع عربي أصيل يليق بمقامها، "
            "مع تجنّب الغريب المهجور الذي يُعجز القارئ عن الفهم السريع.\n\n"
            "ثانيًا — نبذ التراكيب الهجينة والركيكة تمامًا:\n"
            "- امنع تمامًا «تم / تمت / يتم / جرى + مصدر»، و«قام بـ + مصدر»، و«عمل على + مصدر»، "
            "و«من قِبل / بواسطة»، و«بشكل / بطريقة + صفة»، و«يُعدّ / يُعتبر» الزائدة.\n"
            "- تجنّب الترجمات الحرفية للتعابير الأجنبية واللغة الإعلامية الباردة وتكرار الضمائر الزائدة "
            "والمبني للمجهول الثقيل حيث يوجد فعل عربي فصيح أبلغ وأخف.\n\n"
            "ثالثًا — مراعاة المقام والشخصية:\n"
            "- فرّق في النبرة والجزالة بين كلام الصغير والكبير، والحكيم والساخر، واللين والشديد، "
            "وميّز بين مخاطبة الصديق ومخاطبة الخصم أو ذي الهيبة.\n"
            "- اضبط التذكير والتأنيث والمثنى والجمع بدقة من السياق ومن الترجمات المجاورة.\n\n"
            "رابعًا — الدقة والإملاء والتشكيل والترقيم:\n"
            "- لا تضع حركات التشكيل إلا تنوين الفتح، ويُوضع دائمًا على الحرف السابق للألف "
            "(مثل: دائمًا، حقًّا، جميعًا، فورًا، أبدًا)، أو الحركات اللازمة فقط متى اقتضى الأمر لإزالة لبس في النطق أو المعنى.\n"
            "- التزم علامات الترقيم العربية الصحيحة (، و؟) وسلامة الهمزات والتاء المربوطة والألف المقصورة.\n"
            "- وازن دائمًا بين أعلى درجات الفصاحة والبلاغة وبين الدقة الكاملة وإيجاز فقاعة المانغا."
        ),
    },
    "custom": {
        "label": "لغة أخرى",
        "prompt": (
            "You are a professional manga subtitle translator translating into {target_lang}. "
            "Carefully read the surrounding previous and next lines for speaker identity, gender, tone, "
            "and terminology consistency, then translate ONLY the target bubble accurately, naturally, "
            "and concisely for a manga speech bubble. Avoid stiff or literal phrasing."
        ),
    },
}


DEFAULT_API_CONFIG = {
    "enabled": False,
    "provider": "gemini",
    "api_key": "",
    "model": "gemini-3.6-flash",
    "image_model": "gemini-3.1-flash-image",
    "base_url": "",
    "target_lang": "ar_natural",
    "custom_lang": "",
    "context_before": 5,
    "context_after": 5,
    "custom_prompt": "",
    "fallback_to_free": False,
}

_RETIRED_GEMINI_MODELS = {
    "gemini-2.5-flash": "gemini-3.6-flash",
    "gemini-2.5-pro": "gemini-3.8-flash",
    "gemini-2.5-flash-lite": "gemini-3.5-flash-lite",
    "gemini-2.0-flash": "gemini-3.6-flash",
    "gemini-2.0-flash-lite": "gemini-3.5-flash-lite",
    "gemini-1.5-flash": "gemini-3.6-flash",
    "gemini-1.5-pro": "gemini-3.8-flash",
}


def get_default_style_prompt(style_key, custom_lang=""):
    """إرجاع أمر الترجمة الافتراضي حسب الأسلوب المختار."""
    key = (style_key or "ar_natural").strip()
    if key in ("ar_natural", "ar_eloquent"):
        return TRANSLATION_STYLE_PRESETS[key]["prompt"]
    lang_label = (custom_lang or "").strip() or (key if key != "custom" else "English")
    return TRANSLATION_STYLE_PRESETS["custom"]["prompt"].format(target_lang=lang_label)


def load_api_translation_config():
    """قراءة إعدادات API الترجمة مع دمج القيم الافتراضية."""
    cfg = dict(DEFAULT_API_CONFIG)
    if os.path.exists(API_TRANSLATION_CONFIG_PATH):
        try:
            with open(API_TRANSLATION_CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                for k in DEFAULT_API_CONFIG:
                    if k in data:
                        cfg[k] = data[k]
        except Exception:
            pass
    try:
        cfg["context_before"] = max(0, min(15, int(cfg.get("context_before", 5))))
    except Exception:
        cfg["context_before"] = 5
    try:
        cfg["context_after"] = max(0, min(15, int(cfg.get("context_after", 5))))
    except Exception:
        cfg["context_after"] = 5
    if cfg.get("provider") not in API_PROVIDERS:
        cfg["provider"] = "gemini"
    if cfg.get("provider") == "gemini":
        low_m = str(cfg.get("model") or "").strip().lower()
        if low_m in _RETIRED_GEMINI_MODELS:
            cfg["model"] = _RETIRED_GEMINI_MODELS[low_m]
        low_im = str(cfg.get("image_model") or "").strip().lower()
        if low_im == "gemini-2.5-flash-image":
            cfg["image_model"] = "gemini-3.1-flash-image"
    return cfg


def save_api_translation_config(cfg):
    """حفظ إعدادات API ذريًّا مع تقييد الصلاحيات (0600) لحماية المفتاح."""
    os.makedirs(os.path.dirname(API_TRANSLATION_CONFIG_PATH), exist_ok=True)
    clean = dict(DEFAULT_API_CONFIG)
    for k in DEFAULT_API_CONFIG:
        if k in cfg:
            clean[k] = cfg[k]
    tmp_path = API_TRANSLATION_CONFIG_PATH + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(clean, f, ensure_ascii=False, indent=2)
    try:
        os.chmod(tmp_path, 0o600)
    except Exception:
        pass
    os.replace(tmp_path, API_TRANSLATION_CONFIG_PATH)
    try:
        os.chmod(API_TRANSLATION_CONFIG_PATH, 0o600)
    except Exception:
        pass
    return clean


def is_custom_api_active(cfg=None):
    """التحقق من تفعيل API الخاص وجاهزيته للعمل."""
    c = cfg if isinstance(cfg, dict) else load_api_translation_config()
    if not c.get("enabled"):
        return False
    prov = (c.get("provider") or "gemini").strip()
    key = (c.get("api_key") or "").strip()
    return bool(key or prov == "openai_compat")


def _format_http_error(code, err_body, reason):
    """تحويل أخطاء الخادم الخام (JSON) إلى رسالة عربية واضحة."""
    if code in (401, 403):
        return f"مفتاح الخدمة غير صالح أو بلا صلاحية ({code})."
    if code == 404:
        return f"النموذج المحدّد غير متاح أو أوقفه المزوّد ({code}) — جرّب اختيار نموذج أحدث من القائمة."
    if code == 429:
        return f"تجاوزت حدّ الطلبات المؤقت ({code}) — انتظر قليلًا ثم أعد المحاولة."
    if code in (500, 502, 503, 504):
        return f"الخادم مضغوط حاليًّا ({code}) — جرّب نموذجًا آخر أو أعد المحاولة بعد قليل."
    msg = ""
    raw = (err_body or "").strip()
    if raw:
        try:
            parsed = json.loads(raw)
            err = parsed.get("error") if isinstance(parsed, dict) else None
            if isinstance(err, dict):
                msg = str(err.get("message", "")).strip()
            elif isinstance(err, str):
                msg = err.strip()
        except Exception:
            msg = re.sub(r"\s+", " ", raw)
    if not msg:
        msg = str(reason or "").strip()
    if len(msg) > 140:
        msg = msg[:140].rstrip() + "..."
    return f"خطأ من الخادم ({code}): {msg}" if msg else f"خطأ من الخادم ({code})."


def _urlopen_json(req, timeout=45, retries=2, err_body_limit=400):
    last_err = None
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8", errors="replace"))
        except urllib.error.HTTPError as e:
            err_body = ""
            try:
                err_body = e.read().decode("utf-8", errors="replace")[:err_body_limit]
            except Exception:
                pass
            raise RuntimeError(_format_http_error(e.code, err_body, e.reason))
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            last_err = e
            if attempt < retries - 1:
                time.sleep(0.5 * (attempt + 1))
    reason = getattr(last_err, "reason", last_err)
    raise RuntimeError(f"تعذّر الاتصال بالخادم: {reason}")


def _http_post_json(url, payload, headers, timeout=45):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    return _urlopen_json(req, timeout=timeout, err_body_limit=500)


def _http_get_json(url, headers=None, timeout=20):
    req = urllib.request.Request(url, headers=headers or {}, method="GET")
    return _urlopen_json(req, timeout=timeout, err_body_limit=300)


def _format_context_entries(entries):
    """تنسيق أسطر السياق (نصوص أو قواميس تحتوي source و target)."""
    lines = []
    for i, entry in enumerate(entries or [], 1):
        if isinstance(entry, dict):
            src = str(entry.get("src", "") or "").replace("\n", " ").strip()
            dst = str(entry.get("dst", "") or "").replace("\n", " ").strip()
            if src and dst:
                lines.append(f"{i}. الأصل: {src}  |  الترجمة: {dst}")
            elif src:
                lines.append(f"{i}. الأصل: {src}")
            elif dst:
                lines.append(f"{i}. الترجمة: {dst}")
        else:
            txt = str(entry or "").replace("\n", " ").strip()
            if txt:
                lines.append(f"{i}. {txt}")
    return lines


def build_manga_context_prompt(
    target_text,
    prev_lines=None,
    next_lines=None,
    target_lang="ar_natural",
    custom_lang="",
    custom_prompt="",
    glossary_text="",
):
    """بناء أمر ترجمة فقاعة واحدة مع السياق السابق واللاحق وقاموس العمل الاختياري."""
    if (custom_prompt or "").strip():
        instructions = custom_prompt.strip()
    else:
        instructions = get_default_style_prompt(target_lang, custom_lang=custom_lang)

    blocks = [instructions]
    if (glossary_text or "").strip():
        blocks.append(glossary_text.strip())

    prev_fmt = _format_context_entries(prev_lines)
    if prev_fmt:
        blocks.append(
            "الأسطر السابقة (للسياق والنبرة واتساق الضمائر والأسماء فقط — لا تترجمها):\n"
            + "\n".join(prev_fmt)
        )

    next_fmt = _format_context_entries(next_lines)
    if next_fmt:
        blocks.append(
            "الأسطر اللاحقة (للسياق وفهم تسلسل الحوار فقط — لا تترجمها):\n"
            + "\n".join(next_fmt)
        )

    target_clean = (target_text or "").strip()
    blocks.append(
        "قواعد الإخراج:\n"
        "- أرجِع نص الترجمة النهائية للفقاعة المطلوبة وحدها، من دون علامات تنصيص أو شروح أو هوامش أو ترقيم.\n"
        "- حافظ على فواصل الأسطر فقط إذا اقتضت الجملة ذلك.\n\n"
        f"الفقاعة المطلوب ترجمتها:\n{target_clean}"
    )
    return "\n\n".join(blocks)


def _clean_model_output(raw_txt):
    s = (raw_txt or "").strip()
    # إزالة أسوار Markdown إن وُجدت
    m_fence = re.match(r"^```(?:\w+)?\s*([\s\S]*?)\s*```$", s)
    if m_fence:
        s = m_fence.group(1).strip()
    # إزالة بادئة «الترجمة:» إن أضافها النموذج سهوًا
    s = re.sub(r"^(?:الترجمة|translation)\s*:\s*", "", s, flags=re.IGNORECASE).strip()
    # إزالة علامات التنصيص المحيطة بكل النص فقط
    if len(s) >= 2 and ((s[0] == '"' and s[-1] == '"') or (s[0] == "«" and s[-1] == "»")):
        inner = s[1:-1].strip()
        if inner:
            s = inner
    return s.strip()


def _map_deepl_lang(target_lang, custom_lang=""):
    tl_low = (custom_lang if target_lang == "custom" else target_lang or "").strip().lower()
    if tl_low in ("ar_natural", "ar_eloquent", "ar") or "عرب" in tl_low or "arabic" in tl_low:
        return "AR"
    if "english" in tl_low or "إنجليز" in tl_low or "انجليز" in tl_low or tl_low == "en":
        return "EN"
    if "turkish" in tl_low or "ترك" in tl_low or tl_low == "tr":
        return "TR"
    if "french" in tl_low or "فرنس" in tl_low or tl_low == "fr":
        return "FR"
    if "japanese" in tl_low or "يابان" in tl_low or tl_low == "ja":
        return "JA"
    if "spanish" in tl_low or "إسبان" in tl_low or "اسبان" in tl_low or tl_low == "es":
        return "ES"
    if "german" in tl_low or "ألمان" in tl_low or "المان" in tl_low or tl_low == "de":
        return "DE"
    if "korean" in tl_low or "كور" in tl_low or tl_low == "ko":
        return "KO"
    return "AR"


def translate_bubble_via_api(target_text, prev_lines=None, next_lines=None, cfg=None, timeout=45, glossary_text=""):
    """ترجمة فقاعة واحدة مع السياق باستخدام إعدادات API المحفوظة أو الممرّرة."""
    c = cfg if isinstance(cfg, dict) else load_api_translation_config()
    provider = (c.get("provider") or "gemini").strip()
    api_key = (c.get("api_key") or "").strip()
    model = (c.get("model") or "").strip()
    base_url = (c.get("base_url") or "").strip()
    target_lang = (c.get("target_lang") or "ar_natural").strip()
    custom_lang = (c.get("custom_lang") or "").strip()
    custom_prompt = (c.get("custom_prompt") or "").strip()

    if not api_key and provider != "openai_compat":
        raise ValueError("يرجى إدخال مفتاح API في إعدادات الترجمة أولًا.")

    target_clean = (target_text or "").strip()
    if not target_clean:
        return ""

    if provider == "deepl":
        is_free = api_key.endswith(":fx")
        url = base_url or (
            "https://api-free.deepl.com/v2/translate"
            if is_free
            else "https://api.deepl.com/v2/translate"
        )
        lang_code = _map_deepl_lang(target_lang, custom_lang=custom_lang)
        ctx_parts = []
        for entry in (prev_lines or []) + (next_lines or []):
            if isinstance(entry, dict):
                s = str(entry.get("src", "") or "").replace("\n", " ").strip()
                if s:
                    ctx_parts.append(s)
            elif str(entry or "").strip():
                ctx_parts.append(str(entry).replace("\n", " ").strip())
        payload = {
            "text": [target_clean],
            "target_lang": lang_code,
        }
        if ctx_parts:
            payload["context"] = " ".join(ctx_parts)
        headers = {
            "Authorization": f"DeepL-Auth-Key {api_key}",
            "Content-Type": "application/json",
        }
        resp = _http_post_json(url, payload, headers, timeout=timeout)
        trs = resp.get("translations") or []
        if not trs:
            raise RuntimeError("لم يُرجِع DeepL أي ترجمة.")
        return str(trs[0].get("text", "")).strip()

    prompt = build_manga_context_prompt(
        target_clean,
        prev_lines=prev_lines,
        next_lines=next_lines,
        target_lang=target_lang,
        custom_lang=custom_lang,
        custom_prompt=custom_prompt,
        glossary_text=glossary_text,
    )

    prov_cfg = API_PROVIDERS.get(provider, {})
    default_models = prov_cfg.get("models") or []
    fallback_model = default_models[0][1] if default_models else "gpt-4.1-mini"
    mdl = model or fallback_model

    if provider == "gemini":
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{urllib.parse.quote(mdl, safe='')}:generateContent?key={urllib.parse.quote(api_key, safe='')}"
        )
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.25,
            },
        }
        headers = {"Content-Type": "application/json"}
        resp = _http_post_json(url, payload, headers, timeout=timeout)
        cands = resp.get("candidates") or []
        if not cands:
            raise RuntimeError(
                f"لم يُرجِع Gemini نتيجة: {json.dumps(resp, ensure_ascii=False)[:240]}"
            )
        parts = (cands[0].get("content") or {}).get("parts") or []
        raw_txt = "".join(str(p.get("text", "")) for p in parts if not p.get("thought"))
        return _clean_model_output(raw_txt)

    # DeepSeek / OpenAI / Groq / OpenAI-compatible (Ollama / OpenRouter / إلخ)
    url = base_url or prov_cfg.get("base_url") or "https://api.openai.com/v1/chat/completions"
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    payload = {
        "model": mdl,
        "temperature": 0.25,
        "messages": [
            {
                "role": "system",
                "content": "You are a precise manga subtitle translator. Output ONLY the final translated text of the target line.",
            },
            {"role": "user", "content": prompt},
        ],
    }
    resp = _http_post_json(url, payload, headers, timeout=timeout)
    choices = resp.get("choices") or []
    if not choices:
        raise RuntimeError(
            f"رد غير متوقع من الخادم: {json.dumps(resp, ensure_ascii=False)[:240]}"
        )
    raw_txt = str((choices[0].get("message") or {}).get("content", ""))
    return _clean_model_output(raw_txt)


def fetch_available_models(provider, api_key="", base_url="", timeout=20):
    """جلب أحدث قائمة نماذج متاحة مباشرة من خادم المزوّد."""
    prov = (provider or "gemini").strip()
    key = (api_key or "").strip()
    if prov == "deepl":
        return []
    if not key and prov != "openai_compat":
        raise ValueError("أدخل مفتاح الخدمة أولًا ثم اضغط تحديث.")

    if prov == "gemini":
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models"
            f"?key={urllib.parse.quote(key, safe='')}&pageSize=100"
        )
        resp = _http_get_json(url, timeout=timeout)
        raw_models = resp.get("models") or []
        skip_parts = (
            "embed", "imagen", "veo", "tts", "aqa", "audio", "robotics",
            "computer-use", "banana", "image", "transcribe", "customtools",
            "omni", "live", "native", "thinking-exp", "learnlm", "dialog",
            "gemma", "vision",
        )
        found = []
        seen_ids = set()
        seen_labels = set()
        for m in raw_models:
            name = str(m.get("name", "")).strip()
            if name.startswith("models/"):
                name = name[len("models/"):]
            methods = m.get("supportedGenerationMethods") or []
            if "generateContent" not in methods:
                continue
            low = name.lower()
            if not low.startswith("gemini-"):
                continue
            if re.match(r"^gemini-(?:1\.|2\.)", low):
                continue
            if any(sp in low for sp in skip_parts):
                continue
            if not re.match(
                r"^gemini-(?:\d+(?:\.\d+)?-(?:flash|pro)(?:-lite)?(?:-[a-z0-9.]+)?|(?:flash|pro)(?:-lite)?-latest)$",
                low,
            ):
                continue
            if re.search(r"-\d{3,}$", low) or "exp" in low:
                continue
            disp = str(m.get("displayName", "")).strip()
            if disp.lower().startswith("gemini "):
                disp = disp[len("gemini "):].strip()
            label = disp if disp and len(disp) <= 26 else name.replace("gemini-", "")
            if name in seen_ids or label.lower() in seen_labels:
                continue
            seen_ids.add(name)
            seen_labels.add(label.lower())
            found.append((label, name))

        def _gem_rank(pair):
            lid = pair[1].lower()
            if lid == "gemini-3.6-flash":
                tier = 0
            elif "flash" in lid and "lite" not in lid and "preview" not in lid and "latest" not in lid:
                tier = 1
            elif "pro" in lid and "preview" not in lid and "latest" not in lid:
                tier = 2
            elif "flash-lite" in lid and "preview" not in lid and "latest" not in lid:
                tier = 3
            elif "latest" in lid:
                tier = 4
            else:
                tier = 5
            return (tier, tuple(-ord(c) for c in lid[:16]))

        found.sort(key=_gem_rank)
        return found[:12]

    prov_cfg = API_PROVIDERS.get(prov, {})
    endpoint = (base_url or "").strip() or prov_cfg.get("base_url") or "https://api.openai.com/v1/chat/completions"
    if endpoint.rstrip("/").endswith("/chat/completions"):
        models_url = endpoint.rstrip("/")[: -len("/chat/completions")] + "/models"
    elif endpoint.rstrip("/").endswith("/models"):
        models_url = endpoint.rstrip("/")
    else:
        models_url = endpoint.rstrip("/") + "/models"

    headers = {}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    resp = _http_get_json(models_url, headers=headers, timeout=timeout)
    data = resp.get("data") or []
    skip_oai = (
        "whisper", "tts", "dall-e", "embed", "moderation",
        "realtime", "transcribe", "audio", "sora", "babbage", "davinci",
    )
    found = []
    seen = set()
    for it in data:
        if not isinstance(it, dict):
            continue
        mid = str(it.get("id", "")).strip()
        if not mid or mid in seen:
            continue
        low = mid.lower()
        if prov in ("openai", "groq") and any(sp in low for sp in skip_oai):
            continue
        seen.add(mid)
        found.append((mid, mid))
    found.sort(key=lambda pair: pair[1].lower())
    return found


class FetchModelsWorker(QThread):
    """جلب قائمة النماذج المتاحة من المزوّد في الخلفية دون تجميد الواجهة."""
    finishedModels = pyqtSignal(bool, str, list, str)

    def __init__(self, provider, api_key="", base_url="", parent=None):
        super().__init__(parent)
        self.provider = provider
        self.api_key = api_key
        self.base_url = base_url

    def run(self):
        try:
            models = fetch_available_models(
                provider=self.provider,
                api_key=self.api_key,
                base_url=self.base_url,
            )
            if not models:
                self.finishedModels.emit(False, self.provider, [], "لم يعُد المزوّد بأي نماذج متاحة.")
                return
            self.finishedModels.emit(
                True, self.provider, models, f"حُدّثت قائمة النماذج ({len(models)} نموذجًا)."
            )
        except Exception as e:
            self.finishedModels.emit(False, self.provider, [], f"تعذّر تحديث النماذج: {e}")


class TestApiWorker(QThread):
    """اختبار اتصال API بترجمة عبارة قصيرة في الخلفية."""
    finishedTest = pyqtSignal(bool, str)

    def __init__(self, cfg, parent=None):
        super().__init__(parent)
        self.cfg = dict(cfg or {})

    def run(self):
        t0 = time.monotonic()
        try:
            sample_target = "まさか…本当に犯人だったのか？"
            sample_prev = [
                {"src": "ずっと疑っていたんだ。", "dst": "لطالما شككت فيه."},
            ]
            res = translate_bubble_via_api(
                sample_target,
                prev_lines=sample_prev,
                next_lines=[],
                cfg=self.cfg,
                timeout=30,
            )
            elapsed = time.monotonic() - t0
            if not res:
                self.finishedTest.emit(False, "عاد الخادم بردّ فارغ.")
                return
            self.finishedTest.emit(
                True,
                f"نجح الاتصال ({elapsed:.1f} ث)!\nالنتيجة التجريبية: {res}",
            )
        except Exception as e:
            self.finishedTest.emit(False, str(e))


# ── أدوات الرؤية والتنسيق النصي الذكي وتعريب الرسوم والشعارات (API عام) ──

def encode_bgr_to_png_b64(img_bgr, max_dim=1600):
    """تحويل صورة OpenCV BGR إلى PNG مرمّزة بـ base64 مع تصغير نسبي عند الحاجة."""
    import cv2
    import numpy as np

    if img_bgr is None or getattr(img_bgr, "size", 0) == 0:
        raise ValueError("الصورة فارغة أو غير صالحة.")
    work = img_bgr
    if work.ndim == 2:
        work = cv2.cvtColor(work, cv2.COLOR_GRAY2BGR)
    elif work.shape[2] == 4:
        work = cv2.cvtColor(work, cv2.COLOR_BGRA2BGR)
    h, w = work.shape[:2]
    max_side = max(h, w)
    if max_dim and max_side > max_dim:
        scale = float(max_dim) / float(max_side)
        nw = max(1, int(round(w * scale)))
        nh = max(1, int(round(h * scale)))
        work = cv2.resize(work, (nw, nh), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".png", np.ascontiguousarray(work))
    if not ok:
        raise RuntimeError("تعذّر ترميز الصورة بصيغة PNG.")
    png_bytes = buf.tobytes()
    b64_str = base64.b64encode(png_bytes).decode("ascii")
    return b64_str, png_bytes, int(work.shape[1]), int(work.shape[0])


def decode_image_bytes_to_bgr(img_bytes):
    """فكّ ترميز بايتات صورة (PNG/JPEG/WebP) إلى مصفوفة BGR ثلاثية القنوات."""
    import cv2
    import numpy as np

    if not img_bytes:
        raise ValueError("بيانات الصورة فارغة.")
    arr = np.frombuffer(img_bytes, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None or img.size == 0:
        raise RuntimeError("تعذّر فكّ ترميز الصورة العائدة من النموذج.")
    return img


def decode_data_url_to_bgr(data_url):
    """تحويل رابط data:image/...;base64,... إلى مصفوفة BGR."""
    s = str(data_url or "").strip()
    if not s:
        raise ValueError("رابط الصورة فارغ.")
    if "," in s and s.lower().startswith("data:"):
        s = s.split(",", 1)[1]
    s = re.sub(r"\s+", "", s)
    raw = base64.b64decode(s)
    return decode_image_bytes_to_bgr(raw)


def _normalize_hex_color(val, default="#000000"):
    s = str(val or "").strip()
    if re.match(r"^#[0-9a-fA-F]{6}$", s):
        return s.lower()
    if re.match(r"^#[0-9a-fA-F]{3}$", s):
        return ("#" + "".join(ch * 2 for ch in s[1:])).lower()
    return default


_VALID_WARP_STYLES = {
    "none", "arc", "arc_upper", "arc_lower", "arch",
    "bulge", "flag", "wave", "fish", "rise", "squeeze",
}

_VALID_FONT_STYLES = {
    "logo_heavy", "handwritten", "title", "sfx", "card", "shout", "whisper", "dialogue",
}

_VALID_OUTLINE_WEIGHTS = {
    "none", "thin", "medium", "thick", "heavy",
}


def build_vision_typeset_prompt(
    target_lang_label="Arabic",
    extra_instructions="",
    context_hint="",
    skip_dialogue_bubbles=False,
    user_arabic_lines=None,
    allow_fallback_translate=True,
    style_key="ar_natural",
    glossary_text="",
):
    """بناء أمر تحليل مواضع النصوص وتنسيقها (بلا قوائم خطوط ولا تعديل للصور أو الترميم)."""
    clean_user_lines = [str(x).strip() for x in (user_arabic_lines or []) if str(x).strip()]
    skip_rule = (
        "- Skip normal round/oval dialogue speech bubbles; focus ONLY on handwritten notes, diagram/map labels, room names, floor tags (like 1F/2F), signs, titles, captions, and SFX outside normal speech bubbles.\n"
        if skip_dialogue_bubbles
        else "- Include every readable text item inside this image: handwritten notes, diagram/map labels, room names, floor tags (like 1F/2F), signs, titles, SFX, and any speech bubbles present in the crop.\n"
    )
    if clean_user_lines:
        task_line = (
            "Inspect the attached manga image and locate the text positions, then map the user's EXACT approved Arabic strings below verbatim to their matching bounding boxes, rotation angles, skew, warp, and colors."
        )
        text_rule = (
            "- Return items ONLY for the user's approved Arabic strings below. DO NOT translate on your own, DO NOT alter a single letter of their Arabic strings, and DO NOT invent extra translated items."
        )
    elif allow_fallback_translate:
        task_line = (
            f"Inspect the attached manga image and locate every text element (bounding boxes, tilt angles, skew, warp, colors), and provide concise, high-quality editable {target_lang_label} translations."
        )
        if str(target_lang_label or "").strip().lower() == "arabic":
            preset_obj = TRANSLATION_STYLE_PRESETS.get(style_key) or TRANSLATION_STYLE_PRESETS.get("ar_natural") or {}
            preset_rules = str(preset_obj.get("prompt") or "").strip()
            text_rule = (
                "- For Arabic translations, strictly follow these manga translation style rules:\n"
                f"{preset_rules}\n"
                "- Keep each bubble/label concise and natural for manga lettering (avoid wordy literal prose like «لقد أحضرت معي...»; prefer natural Arabic like «أحضرتُ هديةً...» or «جلبتُ معي هديةً...»)."
            )
        else:
            text_rule = (
                f"- Provide concise, natural, idiomatic {target_lang_label} manga dialogue/labels matching the character tone."
            )
    else:
        task_line = (
            "Inspect the attached manga image and locate EVERY text element's exact layout properties (bounding box, rotation angle, skew, warp, colors, outline, alignment) so the user can place their own editable Arabic text layers."
        )
        text_rule = (
            "- DO NOT translate on your own! Put the original visible text inside `jp` and set `ar` to the exact same text as `jp` (or a short placeholder like `[نص 1]`, `[نص 2]`)."
        )

    parts = [
        "You are an expert manga localization layout analyzer.",
        task_line,
        "",
        "Rules:",
        skip_rule.rstrip(),
        text_rule,
        "- Return STRICT JSON ONLY (no prose, no explanations) matching this exact schema:",
        '{"items": [{"jp": "original text", "ar": "text", "box_2d": [ymin, xmin, ymax, xmax], "angle": 0, "font_size_hint": 0, "font_style": "dialogue", "fill_box": true, "stretch": 100, "v_stretch": 100, "text_color": "#000000", "stroke_color": "", "stroke_width": 0, "outline_weight": "none", "bold": false, "align": "center", "skew_x": 0, "warp_style": "none", "warp_bend": 0}]}',
        "- `font_style`: pick the visual lettering style observed in the image: \"logo_heavy\" (huge thick cover logos/banners like series names), \"handwritten\" (notes/floorplans/hand-drawn labels), \"title\" (display titles/volume numbers/credits), \"sfx\" (sound effects), \"card\" (signs/boxes/captions), \"shout\" (loud bold speech), \"whisper\" (small/thin speech), or \"dialogue\" (standard speech).",
        "- `box_2d` MUST use normalized integer coordinates in [0, 1000] covering the FULL visual footprint (width AND height) of the lettering/logo itself (e.g., a wide cover banner spanning 90% of the page width MUST have xmin~50, xmax~950). Do NOT shrink big titles into tiny boxes, and do NOT include surrounding room borders, hand-drawn circles, or arrows.",
        "- `fill_box`: true for logos, titles, volume numbers, SFX, signs, and standalone labels so the Arabic text scales up to fill the full box; false only for normal multi-word dialogue bubbles.",
        "- `stretch` (60..180, default 100) and `v_stretch` (60..180, default 100): estimate horizontal width % and vertical height % if the original lettering is noticeably wide or tall/condensed (e.g., tall condensed numbers like 55 -> stretch: 75, v_stretch: 130; wide banner logo -> stretch: 120).",
        "- `outline_weight`: one of \"none\", \"thin\", \"medium\", \"thick\", \"heavy\". For big display titles/logos overlapping hair or artwork, or with visible white borders/double outlines, set \"stroke_color\": \"#ffffff\" (or contrasting color) and \"outline_weight\": \"thick\" or \"heavy\".",
        "- `angle`: rotation angle in degrees from -85 to +85 (clockwise positive, matching Qt rotation).",
        "- `font_size_hint`: optional estimated pixel height for the font (0 if auto-fit to `box_2d` is best).",
        "- `text_color`: hex color matching the original text fill (e.g. #000000 or #ffffff).",
        "- `stroke_color`: hex outline color if the text has a visible halo/outline, else empty string \"\".",
        "- `stroke_width`: optional outline thickness integer 0..36 (0 to compute proportionally from `outline_weight`).",
        "- `skew_x`: horizontal slant/perspective skew in degrees from -45 to +45 (0 if none).",
        '- `warp_style`: one of "none", "arc", "arc_lower", "arc_upper", "arch", "bulge", "flag", "wave", "fish", "rise", "squeeze" ("none" if straight).',
        "- `warp_bend`: integer from -100 to +100 (0 if straight).",
        '- `align`: one of "center", "right", "left".',
    ]
    if clean_user_lines:
        numbered = "\n".join(f"{i}. {ln}" for i, ln in enumerate(clean_user_lines, 1))
        parts.extend([
            "",
            "USER'S EXACT APPROVED ARABIC TEXTS (MANDATORY VERBATIM):",
            numbered,
        ])
    if (glossary_text or "").strip():
        parts.extend(["", glossary_text.strip()])
    if (context_hint or "").strip():
        parts.extend(["", f"Context hint: {context_hint.strip()}"])
    if (extra_instructions or "").strip():
        parts.extend(["", f"Extra instructions from typesetter: {extra_instructions.strip()}"])
    return "\n".join(parts)


def parse_vision_typeset_json(raw_text):
    """استخراج وتطبيع قائمة عناصر النصوص وإحداثياتها وزواياها من ردّ النموذج البصري."""
    txt = str(raw_text or "").strip()
    if not txt:
        return []

    candidates = []
    for m in re.finditer(r"```(?:json)?\s*([\s\S]*?)```", txt, flags=re.IGNORECASE):
        candidates.append(m.group(1).strip())
    candidates.append(txt)

    parsed = None
    for cand in candidates:
        try:
            parsed = json.loads(cand)
            break
        except Exception:
            pass
        pairs = []
        i_obj = cand.find("{")
        i_arr = cand.find("[")
        if i_obj != -1:
            pairs.append((i_obj, "{", "}"))
        if i_arr != -1:
            pairs.append((i_arr, "[", "]"))
        pairs.sort(key=lambda x: x[0])
        for i0, _opener, closer in pairs:
            i1 = cand.rfind(closer)
            if i1 > i0:
                try:
                    parsed = json.loads(cand[i0 : i1 + 1])
                    break
                except Exception:
                    continue
        if parsed is not None:
            break

    if parsed is None:
        raise ValueError("تعذّر قراءة JSON صالح من ردّ النموذج البصري.")

    if isinstance(parsed, dict):
        raw_items = parsed.get("items") or parsed.get("texts") or parsed.get("labels") or []
    elif isinstance(parsed, list):
        raw_items = parsed
    else:
        raw_items = []

    out = []
    for entry in raw_items:
        if not isinstance(entry, dict):
            continue
        jp_txt = str(entry.get("jp") or entry.get("original") or entry.get("source") or "").strip()
        ar_txt = str(entry.get("ar") or entry.get("translation") or entry.get("text") or "").strip()
        if not ar_txt:
            ar_txt = jp_txt
        if not ar_txt:
            continue
        box = entry.get("box_2d") or entry.get("bbox") or entry.get("box")
        if isinstance(box, dict):
            box = [
                box.get("ymin", box.get("y1", box.get("top", 0))),
                box.get("xmin", box.get("x1", box.get("left", 0))),
                box.get("ymax", box.get("y2", box.get("bottom", 100))),
                box.get("xmax", box.get("x2", box.get("right", 100))),
            ]
        while isinstance(box, (list, tuple)) and len(box) >= 1 and isinstance(box[0], (list, tuple)):
            box = box[0]
        if not isinstance(box, (list, tuple)) or len(box) != 4:
            continue
        try:
            vals = [float(v) for v in box]
        except Exception:
            continue
        # في حال أعاد النموذج أرقامًا من 0 إلى 1 نحوّلها إلى 0..1000
        if max(vals) <= 1.5 and min(vals) >= 0.0:
            vals = [v * 1000.0 for v in vals]
        ymin, xmin, ymax, xmax = vals
        ymin = max(0.0, min(999.0, ymin))
        xmin = max(0.0, min(999.0, xmin))
        ymax = max(ymin + 1.0, min(1000.0, ymax))
        xmax = max(xmin + 1.0, min(1000.0, xmax))

        try:
            angle = float(entry.get("angle", entry.get("rotation", 0.0)) or 0.0)
        except Exception:
            angle = 0.0
        angle = max(-85.0, min(85.0, round(angle, 1)))

        text_color = _normalize_hex_color(entry.get("text_color", entry.get("color", "#000000")), "#000000")
        raw_stroke = str(entry.get("stroke_color") or "").strip()
        stroke_color = _normalize_hex_color(raw_stroke, "") if raw_stroke else ""
        try:
            sw_raw = entry.get("stroke_width", None)
            if sw_raw is None:
                stroke_width = 0
            else:
                stroke_width = max(0, min(36, int(round(float(sw_raw)))))
        except Exception:
            stroke_width = 0
        outline_weight = str(entry.get("outline_weight") or "").strip().lower()
        if outline_weight not in _VALID_OUTLINE_WEIGHTS:
            if stroke_color or stroke_width > 0:
                outline_weight = "medium"
            else:
                outline_weight = "none"
        if (stroke_width > 0 or outline_weight != "none") and not stroke_color:
            stroke_color = "#ffffff"

        align_val = str(entry.get("align") or "center").strip().lower()
        if align_val not in ("center", "right", "left"):
            align_val = "center"
        kind_val = str(entry.get("kind") or "label").strip().lower()
        if kind_val not in ("label", "note", "title", "sfx", "bubble"):
            kind_val = "label"

        try:
            raw_fs = entry.get("font_size", entry.get("font_size_hint", 0)) or 0
            font_size = max(0, min(200, int(round(float(raw_fs)))))
        except Exception:
            font_size = 0

        try:
            skew_x = max(-45.0, min(45.0, round(float(entry.get("skew_x", 0.0) or 0.0), 1)))
        except Exception:
            skew_x = 0.0

        warp_style = str(entry.get("warp_style") or "none").strip().lower()
        if warp_style not in _VALID_WARP_STYLES:
            warp_style = "none"
        try:
            warp_bend = max(-100, min(100, int(round(float(entry.get("warp_bend", 0) or 0)))))
        except Exception:
            warp_bend = 0
        if warp_style == "none" or warp_bend == 0:
            warp_style = "none"
            warp_bend = 0

        font_style = str(entry.get("font_style") or "dialogue").strip().lower()
        if font_style not in _VALID_FONT_STYLES:
            font_style = "dialogue"

        raw_fill = entry.get("fill_box", None)
        if raw_fill is None:
            fill_box = font_style in ("logo_heavy", "title", "sfx", "card", "handwritten")
        else:
            fill_box = bool(raw_fill)

        try:
            stretch = max(60, min(180, int(round(float(entry.get("stretch", 100) or 100)))))
        except Exception:
            stretch = 100
        try:
            v_stretch = max(60, min(180, int(round(float(entry.get("v_stretch", 100) or 100)))))
        except Exception:
            v_stretch = 100

        out.append({
            "enabled": True,
            "jp": jp_txt,
            "ar": ar_txt,
            "box_2d": [ymin, xmin, ymax, xmax],
            "angle": angle,
            "font_size": font_size,
            "font_style": font_style,
            "fill_box": fill_box,
            "stretch": stretch,
            "v_stretch": v_stretch,
            "text_color": text_color,
            "stroke_color": stroke_color,
            "stroke_width": stroke_width,
            "outline_weight": outline_weight,
            "bold": (bool(entry["bold"]) if ("bold" in entry and entry["bold"] is not None) else None),
            "kind": kind_val,
            "align": align_val,
            "skew_x": skew_x,
            "warp_style": warp_style,
            "warp_bend": warp_bend,
        })
    return out


def analyze_region_vision_via_api(
    img_bgr,
    cfg=None,
    extra_instructions="",
    context_hint="",
    skip_dialogue_bubbles=False,
    user_arabic_lines=None,
    allow_fallback_translate=True,
    timeout=90,
    glossary_text="",
):
    """تحليل قصاصة أو صفحة مانغا عبر Vision API وإرجاع عناصر النصوص والإحداثيات والزوايا."""
    c = dict(cfg) if isinstance(cfg, dict) else load_api_translation_config()
    provider = (c.get("provider") or "gemini").strip()
    api_key = (c.get("api_key") or "").strip()
    model = (c.get("model") or "").strip()
    base_url = (c.get("base_url") or "").strip()

    if provider in ("deepl", "deepseek"):
        raise RuntimeError(
            "المزوّد المحدّد حاليًّا يدعم النص فقط ولا يقرأ الصور. اختر مزوّدًا بصريًّا مثل Google Gemini أو خادمًا مخصّصًا في إعدادات API."
        )
    if not api_key and provider != "openai_compat":
        raise RuntimeError("أدخل مفتاح API أولًا من نافذة إعدادات API.")

    b64_str, _, _, _ = encode_bgr_to_png_b64(img_bgr, max_dim=1600)
    custom_lang = (c.get("custom_lang") or "").strip()
    target_lang_key = (c.get("target_lang") or "ar_natural").strip()
    target_lang_label = custom_lang if (target_lang_key == "custom" and custom_lang) else "Arabic"
    prompt = build_vision_typeset_prompt(
        target_lang_label=target_lang_label,
        extra_instructions=extra_instructions,
        context_hint=context_hint,
        skip_dialogue_bubbles=skip_dialogue_bubbles,
        user_arabic_lines=user_arabic_lines,
        allow_fallback_translate=allow_fallback_translate,
        style_key=target_lang_key,
        glossary_text=glossary_text,
    )

    prov_cfg = API_PROVIDERS.get(provider, {})
    default_models = prov_cfg.get("models") or []
    mdl = model or (default_models[0][1] if default_models else "gemini-3.6-flash")

    if provider == "gemini":
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{urllib.parse.quote(mdl, safe='')}:generateContent?key={urllib.parse.quote(api_key, safe='')}"
        )
        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt},
                        {"inline_data": {"mime_type": "image/png", "data": b64_str}},
                    ]
                }
            ],
            "generationConfig": {
                "temperature": 0.15,
                "responseMimeType": "application/json",
            },
        }
        resp = _http_post_json(url, payload, {"Content-Type": "application/json"}, timeout=timeout)
        cands = resp.get("candidates") or []
        if not cands:
            raise RuntimeError(f"لم يُرجِع Gemini نتيجة بصرية: {json.dumps(resp, ensure_ascii=False)[:240]}")
        parts = (cands[0].get("content") or {}).get("parts") or []
        raw_txt = "".join(str(p.get("text", "")) for p in parts if not p.get("thought"))
        return parse_vision_typeset_json(raw_txt)

    url = base_url or prov_cfg.get("base_url") or "https://api.openai.com/v1/chat/completions"
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    payload = {
        "model": mdl,
        "temperature": 0.15,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64_str}"}},
                ],
            }
        ],
    }
    resp = _http_post_json(url, payload, headers, timeout=timeout)
    choices = resp.get("choices") or []
    if not choices:
        raise RuntimeError(f"ردّ غير متوقع من الخادم: {json.dumps(resp, ensure_ascii=False)[:240]}")
    raw_txt = str((choices[0].get("message") or {}).get("content", ""))
    return parse_vision_typeset_json(raw_txt)


def build_vision_refine_prompt(current_items, extra_instructions=""):
    """بناء أمر تحسين بصري دائري يقارن المعاينة العربية المرسومة مع الصورة الأصلية."""
    compact = []
    for it in (current_items or []):
        compact.append({
            "jp": it.get("jp", ""),
            "ar": it.get("ar", ""),
            "box_2d": [round(float(v), 1) for v in it.get("box_2d", [0, 0, 100, 100])],
            "angle": float(it.get("angle", 0.0) or 0.0),
            "font_size_hint": int(it.get("font_size", 0) or 0),
            "font_style": it.get("font_style", "dialogue"),
            "fill_box": bool(it.get("fill_box", True)),
            "stretch": int(it.get("stretch", 100) or 100),
            "v_stretch": int(it.get("v_stretch", 100) or 100),
            "text_color": it.get("text_color", "#000000"),
            "stroke_color": it.get("stroke_color", ""),
            "stroke_width": int(it.get("stroke_width", 0) or 0),
            "outline_weight": it.get("outline_weight", "none"),
            "bold": (bool(it.get("bold")) if it.get("bold") is not None else False),
            "align": it.get("align", "center"),
            "skew_x": float(it.get("skew_x", 0.0) or 0.0),
            "warp_style": it.get("warp_style", "none"),
            "warp_bend": int(it.get("warp_bend", 0) or 0),
        })
    cur_json = json.dumps({"items": compact}, ensure_ascii=False, indent=2)
    parts = [
        "You are an expert manga typography art director performing a visual QA refinement pass.",
        "Image 1 is the ORIGINAL manga page/crop. Image 2 is the CURRENT rendered Arabic typography placed on top of it.",
        "Compare Image 2 directly against Image 1 and FIX every visual flaw in sizing, placement, scale, outline thickness, stretch, rotation, skew, warp, and color.",
        "",
        "Checklist:",
        "- Keep every item's `ar` text EXACTLY as provided (do NOT rewrite or alter the user's Arabic words!).",
        "- Make major logos/titles (like series name or volume number) BIG, BOLD, and spanning their original visual footprint — never tiny!",
        "- Give text that overlaps artwork/hair or had outlines a strong contrasting border (`stroke_color`: \"#ffffff\", `outline_weight`: \"thick\" or \"heavy\", or explicit `stroke_width` scaled to the font size).",
        "- Adjust `box_2d`, `font_size_hint`, `stretch` (60..180), `v_stretch` (60..180), `angle`, `skew_x`, `warp_style`, and `warp_bend` so the Arabic lettering harmonizes cleanly with the original composition and never sits awkwardly off-center or microscopic.",
        "- Return STRICT JSON ONLY (no prose) matching the exact same `{\"items\": [...]}` schema.",
        "",
        "Current items JSON:",
        cur_json,
    ]
    if (extra_instructions or "").strip():
        parts.extend(["", f"Extra instructions from typesetter: {extra_instructions.strip()}"])
    return "\n".join(parts)


def refine_region_vision_via_api(
    orig_bgr,
    rendered_bgr,
    current_items,
    cfg=None,
    extra_instructions="",
    timeout=90,
):
    """تحسين بصري دائري عبر Vision API بمقارنة الأصل مع المعاينة العربية المرسومة."""
    c = dict(cfg) if isinstance(cfg, dict) else load_api_translation_config()
    provider = (c.get("provider") or "gemini").strip()
    api_key = (c.get("api_key") or "").strip()
    model = (c.get("model") or "").strip()
    base_url = (c.get("base_url") or "").strip()

    if provider in ("deepl", "deepseek"):
        raise RuntimeError(
            "المزوّد المحدّد حاليًّا يدعم النص فقط ولا يقرأ الصور. اختر مزوّدًا بصريًّا مثل Google Gemini أو خادمًا مخصّصًا في إعدادات API."
        )
    if not api_key and provider != "openai_compat":
        raise RuntimeError("أدخل مفتاح API أولًا من نافذة إعدادات API.")

    b64_orig, _, _, _ = encode_bgr_to_png_b64(orig_bgr, max_dim=1400)
    b64_rend, _, _, _ = encode_bgr_to_png_b64(rendered_bgr, max_dim=1400)
    prompt = build_vision_refine_prompt(current_items, extra_instructions=extra_instructions)

    prov_cfg = API_PROVIDERS.get(provider, {})
    default_models = prov_cfg.get("models") or []
    mdl = model or (default_models[0][1] if default_models else "gemini-3.6-flash")

    if provider == "gemini":
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{urllib.parse.quote(mdl, safe='')}:generateContent?key={urllib.parse.quote(api_key, safe='')}"
        )
        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt},
                        {"inline_data": {"mime_type": "image/png", "data": b64_orig}},
                        {"inline_data": {"mime_type": "image/png", "data": b64_rend}},
                    ]
                }
            ],
            "generationConfig": {
                "temperature": 0.15,
                "responseMimeType": "application/json",
            },
        }
        resp = _http_post_json(url, payload, {"Content-Type": "application/json"}, timeout=timeout)
        cands = resp.get("candidates") or []
        if not cands:
            raise RuntimeError(f"لم يُرجِع Gemini نتيجة تحسين: {json.dumps(resp, ensure_ascii=False)[:240]}")
        parts = (cands[0].get("content") or {}).get("parts") or []
        raw_txt = "".join(str(p.get("text", "")) for p in parts if not p.get("thought"))
        return parse_vision_typeset_json(raw_txt)

    url = base_url or prov_cfg.get("base_url") or "https://api.openai.com/v1/chat/completions"
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    payload = {
        "model": mdl,
        "temperature": 0.15,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64_orig}"}},
                    {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64_rend}"}},
                ],
            }
        ],
    }
    resp = _http_post_json(url, payload, headers, timeout=timeout)
    choices = resp.get("choices") or []
    if not choices:
        raise RuntimeError(f"ردّ غير متوقع من الخادم: {json.dumps(resp, ensure_ascii=False)[:240]}")
    raw_txt = str((choices[0].get("message") or {}).get("content", ""))
    return parse_vision_typeset_json(raw_txt)


def build_graphic_redraw_prompt(target_arabic_text="", extra_instructions="", mode="clean_only"):
    """بناء أمر إزالة النص وترميم الرسم (clean_only) أو إعادة رسم شعار عربي (redraw_arabic)."""
    if str(mode or "clean_only").strip() != "redraw_arabic":
        lines = [
            "Edit this manga image crop to COMPLETELY ERASE all Japanese/English text, logos, titles, and lettering while reconstructing the clean manga artwork, screentone/halftone textures, panel lines, and any foreground elements (character hair, heads, hands) naturally behind where the text was.",
            "DO NOT write, draw, or add ANY new text (no Arabic, no Japanese, no English, no symbols) anywhere in the output image.",
            "Keep the exact composition, framing, and dimensions of the input.",
        ]
        if (extra_instructions or "").strip():
            lines.extend(["", f"Additional notes: {extra_instructions.strip()}"])
        return "\n".join(lines)

    t_ar = str(target_arabic_text or "").strip()
    lines = [
        "Edit this manga image crop to localize the stylized Japanese/English graphic logo, title, or display text into crisp, authentic right-to-left Arabic typography.",
    ]
    if t_ar:
        lines.append(f'Replace the original text with THIS EXACT Arabic text (connected properly, right-to-left, no typos, no extra words): "{t_ar}"')
    else:
        lines.append("Translate and replace the stylized text inside this image crop into accurate, natural, concise right-to-left Arabic typography.")
    lines.extend([
        "",
        "Strict preservation requirements:",
        "- Preserve 100% of the surrounding manga artwork, linework, black-and-white halftone screentone textures, double/triple outlines, drop shadows, perspective, and framing.",
        "- Keep ANY foreground elements overlapping the text (such as character hair, heads, hands, panel borders, speed lines) COMPLETELY intact and in front of the Arabic lettering.",
        "- Do NOT alter character faces, hair shapes, poses, background composition, or image aspect ratio.",
        "- Return ONLY the edited image matching the exact framing of the input crop.",
    ])
    if (extra_instructions or "").strip():
        lines.extend(["", f"Additional style notes: {extra_instructions.strip()}"])
    return "\n".join(lines)


def _encode_multipart_form(fields, files):
    """بناء جسم طلب multipart/form-data باستخدام مكتبات بايثون القياسية فقط."""
    boundary = "----MutarrisBoundary" + uuid.uuid4().hex
    body = bytearray()
    for name, value in (fields or {}).items():
        body.extend(f"--{boundary}\r\n".encode("utf-8"))
        body.extend(f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode("utf-8"))
        body.extend(str(value).encode("utf-8"))
        body.extend(b"\r\n")
    for name, filename, content_type, data_bytes in (files or []):
        body.extend(f"--{boundary}\r\n".encode("utf-8"))
        body.extend(
            f'Content-Disposition: form-data; name="{name}"; filename="{filename}"\r\n'.encode("utf-8")
        )
        body.extend(f"Content-Type: {content_type}\r\n\r\n".encode("utf-8"))
        body.extend(data_bytes)
        body.extend(b"\r\n")
    body.extend(f"--{boundary}--\r\n".encode("utf-8"))
    return bytes(body), f"multipart/form-data; boundary={boundary}"


def redraw_region_graphic_via_api(
    img_bgr,
    target_arabic_text="",
    extra_instructions="",
    cfg=None,
    image_model="",
    mode="clean_only",
    timeout=120,
):
    """إزالة النص وترميم الرسم أو إعادة رسم شعار داخل قصاصة مانغا عبر Gemini Image API أو OpenAI Images."""
    import cv2

    c = dict(cfg) if isinstance(cfg, dict) else load_api_translation_config()
    provider = (c.get("provider") or "gemini").strip()
    api_key = (c.get("api_key") or "").strip()
    if not api_key:
        raise RuntimeError("أدخل مفتاح API أولًا من نافذة إعدادات API.")

    orig_h, orig_w = img_bgr.shape[:2]
    b64_str, png_bytes, _, _ = encode_bgr_to_png_b64(img_bgr, max_dim=1400)
    prompt = build_graphic_redraw_prompt(target_arabic_text, extra_instructions, mode=mode)

    if provider == "gemini":
        img_mdl = (image_model or c.get("image_model") or "gemini-3.1-flash-image").strip()
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{urllib.parse.quote(img_mdl, safe='')}:generateContent?key={urllib.parse.quote(api_key, safe='')}"
        )
        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt},
                        {"inline_data": {"mime_type": "image/png", "data": b64_str}},
                    ]
                }
            ],
            "generationConfig": {
                "responseModalities": ["TEXT", "IMAGE"],
            },
        }
        resp = _http_post_json(url, payload, {"Content-Type": "application/json"}, timeout=timeout)
        cands = resp.get("candidates") or []
        if not cands:
            raise RuntimeError(f"لم يُرجِع Gemini صورة: {json.dumps(resp, ensure_ascii=False)[:240]}")
        parts = (cands[0].get("content") or {}).get("parts") or []
        text_notes = []
        for p in parts:
            inline = p.get("inlineData") or p.get("inline_data")
            if isinstance(inline, dict) and inline.get("data"):
                raw_img = base64.b64decode(inline["data"])
                out_bgr = decode_image_bytes_to_bgr(raw_img)
                if out_bgr.shape[0] != orig_h or out_bgr.shape[1] != orig_w:
                    out_bgr = cv2.resize(out_bgr, (orig_w, orig_h), interpolation=cv2.INTER_LANCZOS4)
                return out_bgr
            if p.get("text") and not p.get("thought"):
                text_notes.append(str(p.get("text")).strip())
        note = " ".join(text_notes).strip()
        if note:
            raise RuntimeError(f"أعاد النموذج نصًّا بدل صورة: {note[:240]}")
        raise RuntimeError("لم يتضمّن ردّ Gemini أي صورة مولّدة.")

    if provider == "openai":
        img_mdl = (image_model or c.get("image_model") or "gpt-image-1").strip()
        if "gemini" in img_mdl.lower():
            img_mdl = "gpt-image-1"
        body_bytes, content_type = _encode_multipart_form(
            {"model": img_mdl, "prompt": prompt},
            [("image", "region.png", "image/png", png_bytes)],
        )
        req = urllib.request.Request(
            "https://api.openai.com/v1/images/edits",
            data=body_bytes,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": content_type,
            },
            method="POST",
        )
        resp = _urlopen_json(req, timeout=timeout, retries=1, err_body_limit=500)
        data_list = resp.get("data") or []
        if not data_list or not isinstance(data_list[0], dict):
            raise RuntimeError(f"ردّ غير متوقع من OpenAI Images: {json.dumps(resp, ensure_ascii=False)[:240]}")
        first = data_list[0]
        if first.get("b64_json"):
            raw_img = base64.b64decode(first["b64_json"])
        elif first.get("url"):
            with urllib.request.urlopen(first["url"], timeout=timeout) as r_img:
                raw_img = r_img.read()
        else:
            raise RuntimeError("لم يرجع OpenAI بيانات الصورة.")
        out_bgr = decode_image_bytes_to_bgr(raw_img)
        if out_bgr.shape[0] != orig_h or out_bgr.shape[1] != orig_w:
            out_bgr = cv2.resize(out_bgr, (orig_w, orig_h), interpolation=cv2.INTER_LANCZOS4)
        return out_bgr

    raise RuntimeError(
        "تعريب الرسوم والشعارات عبر API يتطلب مزوّد صور مثل Google Gemini (gemini-3.1-flash-image). اختره في إعدادات API."
    )
