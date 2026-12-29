# -*- coding: utf-8 -*-
"""
محرك استخراج ومطابقة نصوص فقاعات المانغا مع ملفات ترجمة الأنمي (SRT / ASS)
يدعم:
- استخراج النصوص اليابانية آليًا من الفقاعات عبر نموذج Manga-OCR (ONNX) مع التخزين المؤقت
- ترتيب الفقاعات بصريًا وفق إطارات المانغا (بما في ذلك الإطارات المائلة والطولية)
- تحليل ملفات الترجمة بصيغتي SRT و ASS/SSA وتصفية الملاحظات والشعارات
- مطابقة ذكية (دمج M:1، تقسيم موزون 1:N، حفظ الرموز التعبيرية ♡ والمؤثرات الصوتية)
- تحديد الفوارق اللفظية بين نص المانغا ونص الحلقة لتلوينها بالأحمر
"""

import os
import sys
import re
import json
import html
import hashlib
from difflib import SequenceMatcher

import cv2
import numpy as np
from PIL import Image

try:
    import onnxruntime as ort
except ImportError:
    ort = None

try:
    import pykakasi
    import jaconv
    _KKS = pykakasi.kakasi()
except ImportError:
    _KKS = None
    jaconv = None


EXPRESSIVE_SYMBOLS = ['♡', '♥', '♪', '♬', '★', '☆']

VOCAL_SFX_DICT = {
    'オッホン': 'احم...',
    'オルホン': 'احم...',
    'オルルボン': 'احم...',
    'ゴホ': 'كح...',
    'ゴホッ': 'كح!',
    'エヘン': 'احم...',
    'フーッ': 'فووو...',
    'フー': 'فووو...',
    'ふーっ': 'فووو...',
    'ふー': 'فووو...',
    'ふぅ': 'فووو...',
    'ゴク': 'بلع...',
    'ごく': 'بلع...',
    'ハァ': 'هاه...',
    'はぁ': 'هاه...',
    'はあ': 'هاه...',
    'ヒッ': 'هييك!',
    'ひっ': 'هييك!',
    'キャー': 'كيااا!',
    'ぎゃー': 'غيااا!',
    'ギャー': 'غيااا!',
}

MANGA_EXPRESSIONS_DICT = {
    'ウソ': 'كذب...',
    '嘘': 'كذب...',
    'うそ': 'كذب...',
    'うそっ': 'مستحيل!',
    'ウソッ': 'مستحيل!',
    'えっ': 'إيه؟',
    'え': 'إيه؟',
    'ええ': 'نعم...',
    'ええっ': 'إيه؟!',
    'エッ': 'إيه؟',
    'エエッ': 'إيه؟!',
    'ああ': 'آه...',
    'あ': 'آه...',
    'あっ': 'آه!',
    'アッ': 'آه!',
    'あぁ': 'آه...',
    'うん': 'أجل...',
    'うむ': 'همم...',
    'はい': 'نعم...',
    'いいえ': 'لا...',
    'いや': 'لا...',
    'いやっ': 'لا!',
    'ハッ': 'هاه!',
    'はっ': 'هاه!',
    'ふん': 'همف...',
    'フン': 'همف...',
    'へえ': 'حقًا...',
    'へー': 'حقًا...',
    'ホー': 'هو...',
    'ほほう': 'هوهو...',
    'ほー': 'هو...',
    'なるほど': 'فهمت...',
    'どうして': 'لماذا؟',
    'なんで': 'لماذا؟',
    '何で': 'لماذا؟',
    'まさか': 'لا يعقل...',
    'バカ': 'أحمق...',
    'ばか': 'أحمق...',
    '助けて': 'النجدة!',
    'やめて': 'توقف!',
    'しまっ': 'تبًا!',
    'しまった': 'تبًا!',
    'くそ': 'سحقًا...',
    'クソ': 'سحقًا...',
    'おい': 'مهلًا...',
    'オイ': 'مهلًا...',
    'ちょっと': 'لحظة...',
    '待って': 'انتظر...',
    'まて': 'انتظر...',
    '誰だ': 'من هناك؟',
    'だれ': 'من؟',
    '何だ': 'ما هذا؟',
    'なんだ': 'ما هذا؟',
    '何': 'ماذا؟',
    'なに': 'ماذا؟',
    'ナニ': 'ماذا؟',
    'なんやと': 'ماذا؟',
    'なんやて': 'ماذا قلت؟',
    'ホンマ': 'حقًا؟',
    'ほんま': 'حقًا؟',
    'せやかて': 'لكن...',
    'アホ': 'أحمق...',
    'あほ': 'أحمق...',
    'そうだ': 'صحيح...',
    'そうか': 'هكذا إذًا...',
    'そっか': 'فهمت...',
    'たしかに': 'بالتأكيد...',
    'ごめん': 'آسف...',
    'すまん': 'معذرة...',
    'ありがとう': 'شكرًا...',
    'お': 'أوه...',
    'オゥ': 'أوه...',
}

SMALL_TO_BIG = str.maketrans(
    'ぁぃぅぇぉァィゥェォゃゅょャュョ',
    'あいうえおあいうえおやゆよやゆよ'
)


from functools import lru_cache


@lru_cache(maxsize=16384)
def to_hiragana(text):
    if not text:
        return ''
    if _KKS is None or jaconv is None:
        return text
    res = _KKS.convert(text)
    hira = ''.join(item['hira'] for item in res)
    return jaconv.z2h(hira, kana=False, digit=True, ascii=True)


def extract_expressive_symbols(jp_text):
    if not jp_text:
        return []
    return [sym for sym in EXPRESSIVE_SYMBOLS if sym in jp_text]


@lru_cache(maxsize=16384)
def strip_cc_annotations(text):
    """إزالة أسماء المتحدثين والمؤثرات الصوتية والفوريغانا المدمجة من نصوص الحلقة اليابانية"""
    if not text:
        return ''
    t = re.sub(r'（[^）]*）', '', text)
    t = re.sub(r'\([^\)]*\)', '', t)

    if _KKS is not None:
        def _strip_furi(m):
            kanji = m.group(1)
            after = m.group(2)
            after_nospace = re.sub(r'[\s　]+', '', after)
            k_hira = ''.join(item['hira'] for item in _KKS.convert(kanji))
            if k_hira and after_nospace.startswith(k_hira):
                consumed = 0
                idx = 0
                while idx < len(after) and consumed < len(k_hira):
                    if after[idx] not in ' 　':
                        consumed += 1
                    idx += 1
                return kanji + after[idx:]
            return m.group(0)

        t = re.sub(r'([\u4e00-\u9fff]+)([\u3040-\u309f\s　]+)', _strip_furi, t)

    t = re.sub(r'水無怜奈みずなし[\s　]*れな', '水無怜奈', t)
    t = re.sub(r'昇岳寺しょうがくじ', '昇岳寺', t)
    t = re.sub(r'買こうて', '買うて', t)
    t = re.sub(r'日売にちうり', '日売', t)
    return t.strip()


@lru_cache(maxsize=16384)
def normalize_jp_for_match(text):
    if not text:
        return ''
    t = strip_cc_annotations(text)
    if jaconv is not None:
        t = jaconv.z2h(t, kana=False, digit=True, ascii=True)
    if len(t) > 10:
        t = re.sub(r'^(?:オッホン|オルホン|オルルボン|ゴホッ?)', '', t)
    t = t.replace('うわあ', 'わあ').replace('わぁ', 'わあ')
    t = t.replace('ありがとォ', 'ありがとう').replace('ありがとぉ', 'ありがとう')
    t = t.replace('なんじゃねえのか', 'なんじゃないのか')
    t = t.replace('どーした', 'どうした').replace('ホー', 'ほう').replace('ホゥ', 'ほう')
    t = t.replace('開鎖', '閉鎖')
    t = t.translate(str.maketrans('ぁぃぅぇぉ', 'あいうえお'))
    t = re.sub(r'[\s\n\r\t―ー—～〜…・、。！？!?\.\,♡♥♪♬★☆「」『』“”\"\'`]+', '', t)
    return t


SMALL_KANA_NORM_TABLE = str.maketrans(
    'ぁぃぅぇぉゃゅょゎァィゥェォャュョヮヵヶ',
    'あいうえおやゆよわあいうえおやゆよわかけ'
)

@lru_cache(maxsize=16384)
def normalize_jp_kana(text):
    t = normalize_jp_for_match(text)
    hira = to_hiragana(t)
    hira = hira.translate(SMALL_KANA_NORM_TABLE)
    hira = re.sub(r'([あいうえお])\1+', r'\1', hira)
    hira = hira.replace('っ', '')
    return hira


def jp_similarity(bubble_jp, anime_jp):
    """حساب نسبة التشابه الصوتي والدلالي بين نص الفقاعة ونص الأنمي"""
    b_raw = normalize_jp_for_match(bubble_jp)
    a_raw = normalize_jp_for_match(anime_jp)
    if not b_raw or not a_raw:
        return 0.0

    b_kana = normalize_jp_kana(bubble_jp)
    a_kana = normalize_jp_kana(anime_jp)

    r_raw = SequenceMatcher(None, b_raw, a_raw).ratio()
    r_kana = SequenceMatcher(None, b_kana, a_kana).ratio() if (b_kana and a_kana) else 0.0
    base = max(r_raw, r_kana)

    if len(b_kana) >= 3 and (b_kana in a_kana or b_raw in a_raw):
        containment = min(0.92, 0.78 + 0.14 * (len(b_kana) / max(1, len(a_kana))))
        base = max(base, containment)
    elif b_kana and a_kana:
        m = SequenceMatcher(None, b_kana, a_kana).find_longest_match(0, len(b_kana), 0, len(a_kana))
        if m.size >= max(4, int(len(b_kana) * 0.75)):
            part_score = (m.size / max(1, len(b_kana))) * 0.85
            base = max(base, part_score)

    return base


def full_span_similarity(bubble_jp, anime_jp):
    b_raw = normalize_jp_for_match(bubble_jp)
    a_raw = normalize_jp_for_match(anime_jp)
    if not b_raw or not a_raw:
        return 0.0
    b_kana = normalize_jp_kana(bubble_jp)
    a_kana = normalize_jp_kana(anime_jp)
    r_raw = SequenceMatcher(None, b_raw, a_raw).ratio()
    r_kana = SequenceMatcher(None, b_kana, a_kana).ratio() if (b_kana and a_kana) else 0.0
    return max(r_raw, r_kana)


_TXT_PAGE_HEADER_RE = re.compile(
    r'^\s*(?:[-=_*#~•\[\(【「〈《]+)?\s*'
    r'(?:'
    r'(?:الصفحة|صفحة|ص\.?)\s*[:：\-]?\s*([0-9٠-٩]+)'
    r'|(?:page|pg\.?|p\.?)\s*[:：\-]?\s*(\d+)'
    r'|(?:ページ)\s*[:：\-]?\s*([0-9０-９]+)'
    r'|([0-9０-９]+)\s*(?:ページ|頁)'
    r')'
    r'\s*(?:[-=_*#~•\]\)】」〉》]+)?\s*$',
    re.IGNORECASE
)


def _parse_plain_text_script(text, lang=None):
    """
    تحليل ملفات النص العادي (.txt) الموازية (مقسّمة بعناوين الصفحات أو سطرًا بسطر)
    وإنتاج عناصر متوافقة مع محرك المطابقة بتوقيتات افتراضية منظّمة.
    """
    raw_lines = text.splitlines()
    page_blocks = []  # list of (page_label, [line_str, ...])
    cur_page_label = None
    cur_lines = []
    has_page_headers = False

    for raw_line in raw_lines:
        line = raw_line.strip()
        if not line:
            continue
        if re.match(r'^[-=_*~•]{3,}$', line):
            continue
        m_page = _TXT_PAGE_HEADER_RE.match(line)
        if m_page:
            if cur_lines:
                page_blocks.append((cur_page_label, cur_lines))
                cur_lines = []
            has_page_headers = True
            cur_page_label = next((g for g in m_page.groups() if g), None)
            continue
        cur_lines.append(line)

    if cur_lines:
        page_blocks.append((cur_page_label, cur_lines))

    if not page_blocks:
        return []

    subs = []
    PAGE_SLOT_MS = 1_000_000
    for block_idx, (p_label, lines_in_page) in enumerate(page_blocks):
        base_ms = block_idx * PAGE_SLOT_MS if has_page_headers else 0
        for line_idx, content in enumerate(lines_in_page):
            if has_page_headers:
                s_ms = base_ms + line_idx * 10_000
                e_ms = s_ms + 5_000
                t_str = f"TXT P{p_label or (block_idx + 1)} #{line_idx + 1}"
            else:
                s_ms = len(subs) * 10_000
                e_ms = s_ms + 5_000
                t_str = f"TXT #{len(subs) + 1}"
            subs.append({
                'idx': len(subs),
                'num': str(len(subs) + 1),
                'start': s_ms,
                'end': e_ms,
                'time_str': t_str,
                'text': content,
                'is_plain_txt': True,
                'txt_page_block': block_idx if has_page_headers else -1,
                'txt_page_label': str(p_label) if p_label is not None else '',
                'txt_line_in_page': line_idx,
            })
    return subs


def _sync_parallel_txt_timings(jp_subs, ar_subs):
    """
    مزامنة التوقيتات الافتراضية لملفّي TXT موازيين (ياباني + عربي):
    - عند تطابق عدد الصفحات في الملفين، يُربط كل مقطع صفحة بنظيره بدقة 1:1 (أو تناسبيًا إن اختلف عدد أسطر صفحة واحدة فقط دون ترحيل الخطأ لبقية الصفحات).
    - عند غياب عناوين الصفحات أو اختلاف عددها، يُربط الملفان تسلسليًا 1:1 أو تناسبيًا.
    """
    if not jp_subs or not ar_subs:
        return jp_subs, ar_subs
    if not (jp_subs[0].get('is_plain_txt') and ar_subs[0].get('is_plain_txt')):
        return jp_subs, ar_subs

    jp_out = [dict(s) for s in jp_subs]
    ar_out = [dict(s) for s in ar_subs]

    jp_has_pages = any(s.get('txt_page_block', -1) >= 0 for s in jp_out)
    ar_has_pages = any(s.get('txt_page_block', -1) >= 0 for s in ar_out)

    if jp_has_pages and ar_has_pages:
        jp_blocks = {}
        for s in jp_out:
            jp_blocks.setdefault(s.get('txt_page_block', 0), []).append(s)
        ar_blocks = {}
        for s in ar_out:
            ar_blocks.setdefault(s.get('txt_page_block', 0), []).append(s)

        jp_keys = sorted(jp_blocks.keys())
        ar_keys = sorted(ar_blocks.keys())
        if len(jp_keys) == len(ar_keys) and len(jp_keys) > 0:
            PAGE_SLOT_MS = 1_000_000
            PROP_SLOT_MS = 500_000
            for pos, (jk, ak) in enumerate(zip(jp_keys, ar_keys)):
                j_list = jp_blocks[jk]
                a_list = ar_blocks[ak]
                base = pos * PAGE_SLOT_MS
                if len(j_list) == len(a_list):
                    for k, item in enumerate(j_list):
                        item['start'] = base + k * 10_000
                        item['end'] = item['start'] + 5_000
                    for k, item in enumerate(a_list):
                        item['start'] = base + k * 10_000
                        item['end'] = item['start'] + 5_000
                else:
                    nj = max(1, len(j_list))
                    na = max(1, len(a_list))
                    step_j = PROP_SLOT_MS / float(nj)
                    step_a = PROP_SLOT_MS / float(na)
                    pad_j = min(100.0, step_j * 0.1)
                    pad_a = min(100.0, step_a * 0.1)
                    for k, item in enumerate(j_list):
                        item['start'] = int(base + k * step_j + pad_j)
                        item['end'] = max(item['start'] + 500, int(base + (k + 1) * step_j - pad_j))
                    for k, item in enumerate(a_list):
                        item['start'] = int(base + k * step_a + pad_a)
                        item['end'] = max(item['start'] + 500, int(base + (k + 1) * step_a - pad_a))
            return jp_out, ar_out

    # بديل تسلسلي عندما لا تتوفر عناوين صفحات متطابقة في الملفين
    if len(jp_out) == len(ar_out):
        for k, item in enumerate(jp_out):
            item['start'] = k * 10_000
            item['end'] = item['start'] + 5_000
        for k, item in enumerate(ar_out):
            item['start'] = k * 10_000
            item['end'] = item['start'] + 5_000
    else:
        total_ms = max(len(jp_out), len(ar_out)) * 10_000
        step_j = total_ms / float(len(jp_out))
        step_a = total_ms / float(len(ar_out))
        pad_j = min(100.0, step_j * 0.1)
        pad_a = min(100.0, step_a * 0.1)
        for k, item in enumerate(jp_out):
            item['start'] = int(k * step_j + pad_j)
            item['end'] = max(item['start'] + 500, int((k + 1) * step_j - pad_j))
        for k, item in enumerate(ar_out):
            item['start'] = int(k * step_a + pad_a)
            item['end'] = max(item['start'] + 500, int((k + 1) * step_a - pad_a))
    return jp_out, ar_out


_ASS_ARABIC_CHAR_RE = re.compile(r'[\u0600-\u06FF]')
_ASS_BIDI_MARK_RE = re.compile(r'[\u202b\u202e\u2067\u200f]')
_ASS_VISUAL_LTR_LEAD_RE = re.compile(r'^([!؟?\.\…\:\،\؛]+)(?=\s*[\u0600-\u06FF«"\'،\؛])')


def _detect_ass_visual_rtl_mode(texts):
    """اكتشاف ما إذا كان ملف ASS العربي يستخدم الترتيب البصري (LTR) لوضع علامات الترقيم في بداية السطر."""
    if not texts:
        return False
    lead_hits = 0
    trail_hits = 0
    for txt in texts:
        for raw_ln in (txt or '').splitlines():
            ln = raw_ln.strip()
            if not ln or not _ASS_ARABIC_CHAR_RE.search(ln) or _ASS_BIDI_MARK_RE.search(ln):
                continue
            check = ln[1:].lstrip() if (ln.startswith('«') and ln[1:].count('«') > ln[1:].count('»')) else ln
            if _ASS_VISUAL_LTR_LEAD_RE.match(check):
                lead_hits += 1
            elif re.search(r'[!؟?\.\…\:\،\؛]+$', ln):
                trail_hits += 1
    return lead_hits >= 3 and lead_hits >= max(3, int(0.25 * (lead_hits + trail_hits)))


def fix_ass_visual_rtl_arabic_line(line):
    """تحويل السطر العربي ذي الترقيم البصري (Aegisub visual-LTR) إلى ترتيبه المنطقي الصحيح."""
    if not line or not _ASS_ARABIC_CHAR_RE.search(line) or _ASS_BIDI_MARK_RE.search(line):
        return line
    s = line.strip()
    if not s:
        return line

    close_guillemet = False
    if s.startswith('«'):
        tail = s[1:]
        if tail.count('«') > tail.count('»'):
            close_guillemet = True
            s = tail

    m = _ASS_VISUAL_LTR_LEAD_RE.match(s)
    if not m and not close_guillemet:
        return line

    lead_punct = m.group(1) if m else ''
    rest = (s[m.end():] if m else s).strip()
    if not rest:
        return line

    # في الترتيب البصري، تُعكس سلسلة علامات الترقيم الختامية (مثل "!..." ← "...!")
    fixed_punct = lead_punct[::-1]
    if close_guillemet:
        return f"{rest}»{fixed_punct}"
    return f"{rest}{fixed_punct}"


def fix_ass_visual_rtl_arabic_text(text):
    """إصلاح علامات الترقيم المعكوسة بصريًّا في نص عربي متعدد الأسطر مستخرج من ملف ASS."""
    if not text:
        return text
    return '\n'.join(fix_ass_visual_rtl_arabic_line(ln) for ln in text.splitlines())


def _interval_overlap_ms(jp_intervals, ar_intervals, shift_ms):
    """حساب مجموع التداخل الزمني (مللي ثانية) بعد إزاحة التوقيت العربي بمقدار -shift_ms."""
    total = 0
    j_idx = 0
    n_j = len(jp_intervals)
    for a_s, a_e in ar_intervals:
        s = a_s - shift_ms
        e = a_e - shift_ms
        if e <= 0:
            continue
        while j_idx < n_j and jp_intervals[j_idx][1] <= s:
            j_idx += 1
        k = j_idx
        while k < n_j and jp_intervals[k][0] < e:
            ov = min(e, jp_intervals[k][1]) - max(s, jp_intervals[k][0])
            if ov > 0:
                total += ov
            k += 1
    return total


def _fft_best_shift(jp_intervals, ar_intervals, bin_ms=100, center_shift_ms=0, half_window_ms=180_000):
    """إيجاد أفضل إزاحة زمنية عبر الارتباط المتبادل (FFT) لمتجهات النشاط الحواري."""
    if not jp_intervals or not ar_intervals:
        return 0, 0.0, 0.0, 0.0
    max_t = max(
        max(e for _, e in jp_intervals),
        max(e for _, e in ar_intervals),
    ) + 5000
    n_bins = int(max_t // bin_ms) + 2
    if n_bins < 8:
        return 0, 0.0, 0.0, 0.0

    j_vec = np.zeros(n_bins, dtype=np.float32)
    a_vec = np.zeros(n_bins, dtype=np.float32)
    for s, e in jp_intervals:
        i1 = max(0, int(s // bin_ms))
        i2 = min(n_bins, max(i1 + 1, int(e // bin_ms) + 1))
        j_vec[i1:i2] = 1.0
    for s, e in ar_intervals:
        i1 = max(0, int(s // bin_ms))
        i2 = min(n_bins, max(i1 + 1, int(e // bin_ms) + 1))
        a_vec[i1:i2] = 1.0

    j_std = float(np.std(j_vec))
    a_std = float(np.std(a_vec))
    if j_std < 1e-6 or a_std < 1e-6:
        return 0, 0.0, 0.0, 0.0

    j_c = (j_vec - float(np.mean(j_vec))) / j_std
    a_c = (a_vec - float(np.mean(a_vec))) / a_std
    norm = float(n_bins)

    n_fft = 1 << (2 * n_bins - 1).bit_length()
    cc = np.fft.irfft(np.fft.rfft(a_c, n_fft) * np.conj(np.fft.rfft(j_c, n_fft)), n_fft) / norm

    min_lag = int(round((center_shift_ms - half_window_ms) / float(bin_ms)))
    max_lag = int(round((center_shift_ms + half_window_ms) / float(bin_ms)))
    min_lag = max(-(n_bins - 2), min_lag)
    max_lag = min(n_bins - 2, max_lag)
    if min_lag > max_lag:
        return 0, 0.0, 0.0, 0.0

    lags = np.arange(min_lag, max_lag + 1)
    vals = cc[lags % n_fft]
    best_pos = int(np.argmax(vals))
    best_lag = int(lags[best_pos])
    best_r = float(vals[best_pos])

    zero_lag = int(round(center_shift_ms / float(bin_ms)))
    zero_r = float(cc[zero_lag % n_fft])

    med = float(np.median(vals))
    mad = float(np.median(np.abs(vals - med)))
    sigma = max(1e-6, 1.4826 * mad)
    z_score = (best_r - med) / sigma

    shift_ms = best_lag * bin_ms
    # تنقيح دقيق ضمن ±300 مللي ثانية بخطوة 25 مللي ثانية عبر التداخل الفعلي
    fine_best_s = shift_ms
    fine_best_ov = _interval_overlap_ms(jp_intervals, ar_intervals, shift_ms)
    for d in range(-300, 301, 25):
        if d == 0:
            continue
        cand_s = shift_ms + d
        ov = _interval_overlap_ms(jp_intervals, ar_intervals, cand_s)
        if ov > fine_best_ov:
            fine_best_ov = ov
            fine_best_s = cand_s

    return int(fine_best_s), best_r, zero_r, float(z_score)


def _split_ar_into_acts(ar_subs, min_gap_ms=20_000):
    """تقسيم سطور الترجمة العربية عند الفجوات الزمنية الكبيرة (مقدمة / جسم الحلقة / ما بعد النهاية)."""
    if not ar_subs:
        return []
    ordered = sorted(range(len(ar_subs)), key=lambda idx: (ar_subs[idx]['start'], ar_subs[idx]['end']))
    acts = []
    cur = [ordered[0]]
    prev_end = ar_subs[ordered[0]]['end']
    for idx in ordered[1:]:
        s = ar_subs[idx]['start']
        e = ar_subs[idx]['end']
        if s - prev_end >= min_gap_ms:
            acts.append(cur)
            cur = [idx]
            prev_end = e
        else:
            cur.append(idx)
            if e > prev_end:
                prev_end = e
    if cur:
        acts.append(cur)
    return acts


def sync_jp_ar_subtitles(jp_subs, ar_subs):
    """
    مزامنة توقيتات ملف الترجمة العربي تلقائيًّا مع ملف الترجمة الياباني (عبر FFT + تنقيح المقاطع).
    يعيد: (قائمة ar_subs المزامَنة بنسخة جديدة، مقدار الإزاحة العامة المطبّقة بالمللي ثانية).
    """
    if not jp_subs or not ar_subs:
        return ar_subs, 0
    if jp_subs[0].get('is_plain_txt') or ar_subs[0].get('is_plain_txt'):
        return ar_subs, 0

    jp_intervals = sorted(
        [(int(s['start']), int(s['end'])) for s in jp_subs if normalize_jp_for_match(s.get('text', '')) and s.get('end', 0) > s.get('start', 0)],
        key=lambda x: (x[0], x[1])
    )
    ar_all_intervals = sorted(
        [(int(a['start']), int(a['end'])) for a in ar_subs if a.get('end', 0) > a.get('start', 0)],
        key=lambda x: (x[0], x[1])
    )
    if len(jp_intervals) < 5 or len(ar_all_intervals) < 5:
        return ar_subs, 0

    global_shift, best_r, zero_r, z_score = _fft_best_shift(
        jp_intervals, ar_all_intervals, bin_ms=100, center_shift_ms=0, half_window_ms=180_000
    )
    if abs(global_shift) >= 300 and z_score >= 4.0 and best_r >= zero_r + 0.03:
        applied_global = int(global_shift)
    else:
        applied_global = 0

    # تقسيم المقاطع عند الصمت الطويل، ثم فحص المقاطع الطويلة بحثًا عن فاصل إعلاني مختلف الإزاحة
    raw_acts = _split_ar_into_acts(ar_subs, min_gap_ms=20_000)
    acts = []
    for act in raw_acts:
        if len(act) >= 40:
            t_start = ar_subs[act[0]]['start']
            t_end = max(ar_subs[i]['end'] for i in act)
            if t_end - t_start >= 300_000:
                mid = len(act) // 2
                iv_1 = [(int(ar_subs[i]['start']), int(ar_subs[i]['end'])) for i in act[:mid]]
                iv_2 = [(int(ar_subs[i]['start']), int(ar_subs[i]['end'])) for i in act[mid:]]
                s1, _, _, z1 = _fft_best_shift(jp_intervals, iv_1, bin_ms=100, center_shift_ms=applied_global, half_window_ms=30_000)
                s2, _, _, z2 = _fft_best_shift(jp_intervals, iv_2, bin_ms=100, center_shift_ms=applied_global, half_window_ms=30_000)
                if z1 >= 4.0 and z2 >= 4.0 and abs(s1 - s2) >= 1500:
                    lo = int(len(act) * 0.30)
                    hi = int(len(act) * 0.70)
                    best_cut = mid
                    best_gap = -1
                    for k in range(max(1, lo), min(len(act), hi)):
                        gap = ar_subs[act[k]]['start'] - ar_subs[act[k - 1]]['end']
                        if gap > best_gap:
                            best_gap = gap
                            best_cut = k
                    acts.append(act[:best_cut])
                    acts.append(act[best_cut:])
                    continue
        acts.append(act)

    # حساب الإزاحة الأنسب لكل مقطع
    shifts_by_idx = {}
    for act in acts:
        act_shift = applied_global
        if len(act) >= 4:
            act_iv = sorted(
                [(int(ar_subs[i]['start']), int(ar_subs[i]['end'])) for i in act if ar_subs[i].get('end', 0) > ar_subs[i].get('start', 0)],
                key=lambda x: (x[0], x[1])
            )
            act_dur = (act_iv[-1][1] - act_iv[0][0]) if act_iv else 0
            if act_iv:
                base_ov = _interval_overlap_ms(jp_intervals, act_iv, applied_global)
                candidates = [
                    _fft_best_shift(jp_intervals, act_iv, bin_ms=100, center_shift_ms=applied_global, half_window_ms=45_000)
                ]
                if act_iv[0][0] < 45_000 and act_dur < 45_000 and abs(applied_global) >= 1000:
                    candidates.append(
                        _fft_best_shift(jp_intervals, act_iv, bin_ms=100, center_shift_ms=0, half_window_ms=15_000)
                    )
                best_cand_shift = act_shift
                best_cand_ov = base_ov
                for cand_s, _, _, cand_z in candidates:
                    if cand_z < 3.5 or abs(cand_s - applied_global) < 300:
                        continue
                    cand_ov = _interval_overlap_ms(jp_intervals, act_iv, cand_s)
                    if cand_ov > best_cand_ov and (base_ov == 0 or cand_ov >= base_ov * 1.15):
                        best_cand_ov = cand_ov
                        best_cand_shift = int(cand_s)
                act_shift = best_cand_shift
        for i in act:
            shifts_by_idx[i] = act_shift

    if not any(v != 0 for v in shifts_by_idx.values()):
        return ar_subs, 0

    synced = []
    for i, a in enumerate(ar_subs):
        sh = shifts_by_idx.get(i, applied_global)
        na = dict(a)
        if sh != 0:
            ns = max(0, int(a['start']) - sh)
            ne = max(ns + 1, int(a['end']) - sh)
            na['start'] = ns
            na['end'] = ne
        synced.append(na)
    return synced, applied_global


def parse_subtitle_file(path, lang=None):
    """
    تحليل ملفات الترجمة بصيغتي SRT و ASS/SSA واستخراج الأسطر الحوارية مع توقيتها بالمللي ثانية
    وتصفية الملاحظات والتعريفات والشعارات تلقائيًا.
    """
    if not path or not os.path.exists(path):
        return []
    with open(path, 'r', encoding='utf-8-sig', errors='ignore') as f:
        text = f.read()

    ext = os.path.splitext(path)[1].lower()
    subs = []

    # دعم صيغة ASS / SSA
    if ext in ('.ass', '.ssa') or '[Events]' in text:
        in_events = False
        format_cols = ['layer', 'start', 'end', 'style', 'name', 'marginl', 'marginr', 'marginv', 'effect', 'text']
        skip_styles = (
            'sign', 'credit', 'note', 'title', 'karaoke', 'kara', 'logo', 'romaji',
            '[rom', 'rom]', '[artr]', '[tr]', 'lyric', 'song', 'insert', 'kanji',
            'furigana', 'namecard', 'preview', 'next hint', "don'tmiss", 'eyecatch',
            'caption', 'ملاحظات', 'شعار', 'شارة', 'أغنية', 'كاريوكي',
        )
        skip_op_ed_re = re.compile(r'\b(?:op|ed)\b', re.IGNORECASE)
        skip_effect_re = re.compile(r'karaoke|fx|template|text_shake|syl|code|furigana', re.IGNORECASE)
        vector_tag_re = re.compile(r'\{[^}]*\\p[1-9]')
        karaoke_tag_re = re.compile(r'\\(?:k|kf|ko|K)\d')

        for raw_line in text.splitlines():
            line = raw_line.strip()
            if line.lower().startswith('[events]'):
                in_events = True
                continue
            if in_events and line.startswith('[') and line.endswith(']'):
                break
            if in_events and line.lower().startswith('format:'):
                cols = [c.strip().lower() for c in line.split(':', 1)[1].split(',')]
                if cols:
                    format_cols = cols
                continue
            if in_events and line.lower().startswith('dialogue:'):
                payload = line.split(':', 1)[1].lstrip()
                parts = payload.split(',', len(format_cols) - 1)
                if len(parts) < len(format_cols):
                    continue
                row = dict(zip(format_cols, parts))
                style_name = row.get('style', '').strip().lower()
                if any(sk in style_name for sk in skip_styles) or skip_op_ed_re.search(style_name):
                    continue
                effect_val = row.get('effect', '').strip()
                if effect_val and skip_effect_re.search(effect_val):
                    continue
                content = row.get('text', '').strip()
                if vector_tag_re.search(content) or karaoke_tag_re.search(content):
                    continue
                if re.search(r'\{\\an9|\\fnHacen Casablanca|\\pos\(|\\move\(', content):
                    continue
                content_clean = re.sub(r'\{[^\}]*\}', '', content)
                content_clean = content_clean.replace('\\N', '\n').replace('\\n', '\n').replace('\\h', ' ').strip()
                if not content_clean:
                    continue
                m_s = re.match(r'(\d+):(\d+):(\d+)[\.\,](\d+)', row.get('start', '').strip())
                m_e = re.match(r'(\d+):(\d+):(\d+)[\.\,](\d+)', row.get('end', '').strip())
                if m_s and m_e:
                    ms_mul_s = 10 if len(m_s.group(4)) == 2 else (1 if len(m_s.group(4)) == 3 else 100)
                    ms_mul_e = 10 if len(m_e.group(4)) == 2 else (1 if len(m_e.group(4)) == 3 else 100)
                    s_ms = int(m_s.group(1))*3600000 + int(m_s.group(2))*60000 + int(m_s.group(3))*1000 + int(m_s.group(4))*ms_mul_s
                    e_ms = int(m_e.group(1))*3600000 + int(m_e.group(2))*60000 + int(m_e.group(3))*1000 + int(m_e.group(4))*ms_mul_e
                    subs.append({
                        'idx': len(subs),
                        'num': str(len(subs) + 1),
                        'start': s_ms,
                        'end': e_ms,
                        'time_str': f"{row.get('start', '')} --> {row.get('end', '')}",
                        'text': content_clean
                    })
        if subs:
            if _detect_ass_visual_rtl_mode([s['text'] for s in subs]):
                for s in subs:
                    s['text'] = fix_ass_visual_rtl_arabic_text(s['text'])
            subs.sort(key=lambda s: (s['start'], s['end']))
            # دمج الأسطر المتتالية المتطابقة تمامًا (مثل تأثيرات \clip المتكررة)
            merged_subs = []
            for s in subs:
                if (
                    merged_subs
                    and merged_subs[-1]['text'] == s['text']
                    and s['start'] <= merged_subs[-1]['end'] + 150
                ):
                    merged_subs[-1]['end'] = max(merged_subs[-1]['end'], s['end'])
                else:
                    merged_subs.append(s)
            for idx_m, s in enumerate(merged_subs):
                s['idx'] = idx_m
                s['num'] = str(idx_m + 1)
            return merged_subs

    # دعم صيغة SRT القياسية
    blocks = re.split(r'\n\s*\n', text.strip())
    for b in blocks:
        lines = [l.strip() for l in b.strip().splitlines() if l.strip()]
        if len(lines) < 2:
            continue
        time_line_idx = -1
        for i, l in enumerate(lines):
            if '-->' in l:
                time_line_idx = i
                break
        if time_line_idx == -1:
            continue
        num = lines[0] if time_line_idx > 0 else str(len(subs) + 1)
        times = lines[time_line_idx]
        content = '\n'.join(lines[time_line_idx + 1:])
        if re.search(r'\{\\an9|\\fnHacen Casablanca', content):
            continue
        has_style_tag = bool(re.search(r'<font\s+color=|\{\\an[789]', content))
        content_clean = re.sub(r'\{[^\}]*\}', '', content)
        content_clean = re.sub(r'<[^>]*>', '', content_clean).strip()
        if not content_clean:
            continue
        if has_style_tag and re.match(
            r'^(?:ملاحظة|معلومة|تنويه|ملخص\s+الجرائد|ترجمة|توقيت|محاكاة|إنتاج|تنسيق)\s*(?:\(\d+\))?\s*[:：]',
            content_clean
        ):
            continue
        m = re.match(r'(\d+):(\d+):(\d+)[,\.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,\.](\d+)', times)
        if m:
            s_ms = int(m.group(1))*3600000 + int(m.group(2))*60000 + int(m.group(3))*1000 + int(m.group(4))
            e_ms = int(m.group(5))*3600000 + int(m.group(6))*60000 + int(m.group(7))*1000 + int(m.group(8))
            subs.append({
                'idx': len(subs),
                'num': num,
                'start': s_ms,
                'end': e_ms,
                'time_str': times,
                'text': content_clean
            })

    if subs:
        return subs

    # دعم ملفات النص العادي (.txt) بدون طوابع زمنية
    if ext == '.txt' or (not subs and text.strip()):
        return _parse_plain_text_script(text, lang=lang)

    return subs


def split_jp_by_bubbles(anime_jp, bubble_jps):
    """تقسيم النص الياباني للحلقة على عدة فقاعات مانغا متتالية وفق أفضل نقطة قطع"""
    s = re.sub(r'\s*/\s*', ' ', anime_jp).strip()
    n = len(bubble_jps)
    if n <= 1 or not s:
        return [s]

    if n == 2:
        b1, b2 = bubble_jps[0], bubble_jps[1]
        b1_k = normalize_jp_kana(b1)
        b2_k = normalize_jp_kana(b2)
        best_pos = max(1, len(s) // 2)
        best_score = -1e9
        for pos in range(1, len(s)):
            left = s[:pos].strip()
            right = s[pos:].strip()
            if not left or not right:
                continue
            l_k = normalize_jp_kana(left)
            r_k = normalize_jp_kana(right)
            sc1 = SequenceMatcher(None, b1_k, l_k).ratio() if (b1_k and l_k) else 0.0
            sc2 = SequenceMatcher(None, b2_k, r_k).ratio() if (b2_k and r_k) else 0.0
            bonus = 0.35 if (s[pos - 1] in ' 　、。！？…—' or s[pos] in ' 　') else 0.0
            if len(b2_k) >= 2 and r_k.startswith(b2_k[:2]):
                bonus += 0.12
            if len(b1_k) >= 2 and l_k.endswith(b1_k[-2:]):
                bonus += 0.12
            tot = sc1 + sc2 + bonus
            if tot > best_score:
                best_score = tot
                best_pos = pos
        return [s[:best_pos].strip(), s[best_pos:].strip()]

    first_two = split_jp_by_bubbles(s, [bubble_jps[0], ''.join(bubble_jps[1:])])
    return [first_two[0]] + split_jp_by_bubbles(first_two[1], bubble_jps[1:])


def split_arabic_proportionally(ar_text, weights):
    """تقسيم الترجمة العربية الموحدة على عدة فقاعات مع احترام شرطات الحوار وعلامات الترقيم"""
    n = len(weights)
    if n <= 1 or not ar_text.strip():
        return [ar_text]

    lines = [l.strip() for l in ar_text.splitlines() if l.strip()]
    dash_lines = [re.sub(r'^[\-\–\—•]\s*', '', l).strip() for l in lines if re.match(r'^[\-\–\—•]', l)]
    if len(dash_lines) == n:
        return dash_lines

    flat = re.sub(r'^[\-\–\—•]\s*', '', ' '.join(lines)).strip()
    total_w = float(sum(weights)) or 1.0

    if n == 2:
        target_ratio = weights[0] / total_w
        target_char = int(round(len(flat) * target_ratio))
        min_frac = max(0.05, min(0.18, target_ratio * 0.5))
        max_frac = min(0.95, max(0.82, 1.0 - (1.0 - target_ratio) * 0.5))

        punct_candidates = []
        for m in re.finditer(r'[،!؟\.\؛…]+\s+', flat):
            split_pos = m.end()
            if min_frac * len(flat) <= split_pos <= max_frac * len(flat):
                dist = abs(split_pos - target_char)
                if dist <= 0.48 * len(flat):
                    punct_candidates.append((dist, split_pos))
        if punct_candidates:
            punct_candidates.sort(key=lambda x: x[0])
            best_pos = punct_candidates[0][1]
            return [flat[:best_pos].strip(), flat[best_pos:].strip()]

        space_candidates = []
        for m in re.finditer(r'\s+', flat):
            split_pos = m.start()
            if 0.05 * len(flat) <= split_pos <= 0.95 * len(flat):
                space_candidates.append((abs(split_pos - target_char), split_pos, m.end()))
        if space_candidates:
            space_candidates.sort(key=lambda x: x[0])
            _, s_start, s_end = space_candidates[0]
            return [flat[:s_start].strip(), flat[s_end:].strip()]

        w_clean = re.sub(r'[^\w\u0600-\u06FF]', '', flat)
        if len(w_clean) >= 2:
            return [w_clean[0] + 'ـ...', flat]
        return [flat, '']

    first_two = split_arabic_proportionally(flat, [weights[0], sum(weights[1:])])
    return [first_two[0]] + split_arabic_proportionally(first_two[1], weights[1:])


def build_phonetic_map(text):
    """بناء خريطة القراءة الصوتية لكل حرف في النص الياباني لتحديد الفوارق الحقيقية فقط"""
    if not text or _KKS is None or jaconv is None:
        return text or '', [(i, i + 1) for i in range(len(text or ''))]

    special_patterns = [
        (r'1人|１人|一人', 'ひとり'),
        (r'2人|２人|二人', 'ふたり'),
        (r'1本|１本|一本', 'いっぽん'),
        (r'10年|１０年', 'じゅうねん'),
        (r'50年|５０年', 'ごじゅうねん'),
        (r'200円|２００円', 'にひゃくえん'),
        (r'8畳|８畳', 'はちじょう'),
        (r'4部屋|４部屋', 'よんへや'),
        (r'TV|テレビ', 'てれび'),
        (r'HP|ホームページ', 'ほーむぺーじ'),
        (r'FBI|ＦＢＩ', 'えふびーあい'),
        (r'大怪我|大ケガ', 'おおけが'),
        (r'開鎖|閉鎖', 'へいさ'),
        (r'オッホン|オルホン|オルルボン', 'おっほん'),
        (r'うわあ|わぁーーっ|わぁ|わあ', 'わあ'),
        (r'ありがとォ|ありがとう', 'ありがとう'),
        (r'ふぅー|フーッ|フ〜', 'ふー'),
        (r'ホー|ホゥ|ほう', 'ほう'),
        (r'どーした|どうした', 'どうした'),
        (r'オメー|おめえ', 'おめえ'),
        (r'じゃねー|じゃねえ', 'じゃねえ'),
        (r'できねぇ|できない|できねえ', 'できない'),
        (r'思えねぇ|思えねえ', 'おもえねえ'),
        (r'越されねえ|越されない', 'こされねえ'),
        (r'仲間じゃねぇ|仲間じゃねえ', 'なかまじゃねえ'),
        (r'でけぇ|でけえ', 'でけえ'),
        (r'みてぇ|みてえ', 'みてえ'),
        (r'ご飯|ごはん', 'ごはん'),
        (r'本当に|ホントに', 'ほんとに'),
        (r'伝えた後|伝えたあと', 'つたえたあと'),
        (r'遠の昔|とうの昔', 'とうのむかし'),
        (r'0|０|〇|零', 'ぜろ'),
        (r'1|１|一', 'いち'),
        (r'2|２|二', 'に'),
        (r'3|３|三', 'さん'),
        (r'4|４|四', 'よん'),
        (r'5|５|五', 'ご'),
        (r'6|６|六', 'ろく'),
        (r'7|７|七', 'なな'),
        (r'8|８|八', 'はち'),
        (r'9|９|九', 'きゅう'),
    ]
    special_map = {}
    for pat, reading in special_patterns:
        for m in re.finditer(pat, text):
            for p in range(m.start(), m.end()):
                if p not in special_map:
                    special_map[p] = (m.start(), m.end(), reading)

    norm_chars = []
    char_map = []
    pos = 0
    n = len(text)
    while pos < n:
        if pos in special_map:
            s_start, s_end, hira = special_map[pos]
            if pos == s_start:
                seg_len = s_end - s_start
                h_len = len(hira)
                for i, ch in enumerate(hira):
                    c_start = s_start + int(i * seg_len / h_len)
                    c_end = s_start + max(int((i + 1) * seg_len / h_len), 1)
                    norm_chars.append(ch)
                    char_map.append((c_start, s_end if i == h_len - 1 else min(s_end, max(c_start + 1, c_end))))
            pos = s_end
            continue

        nxt_spec = pos
        while nxt_spec < n and nxt_spec not in special_map:
            nxt_spec += 1
        chunk = text[pos:nxt_spec]
        cur = pos
        for item in _KKS.convert(chunk):
            orig = item['orig']
            o_len = len(orig)
            s_start, s_end = cur, cur + o_len
            cur = s_end
            for sub_m in re.finditer(r'[♡♥♪♬★☆]+|[\u4e00-\u9fff\u3040-\u309f\u30a1-\u30fa\u30fc-\u30ffa-zA-Z0-9０-９]+', orig):
                sub_orig = sub_m.group(0)
                sub_start = s_start + sub_m.start()
                sub_end = s_start + sub_m.end()
                if re.match(r'^[♡♥♪♬★☆]+$', sub_orig):
                    hira = sub_orig
                else:
                    raw_h = item['hira'] if sub_orig == orig else ''.join(x['hira'] for x in _KKS.convert(sub_orig))
                    hira = jaconv.z2h(raw_h, kana=False, digit=True, ascii=True).lower()
                    hira = hira.translate(SMALL_TO_BIG)
                    hira = re.sub(r'[ー―—〜～っッ]', '', hira)
                if not hira:
                    continue
                seg_len = sub_end - sub_start
                h_len = len(hira)
                for i, ch in enumerate(hira):
                    c_start = sub_start + int(i * seg_len / h_len)
                    c_end = sub_start + max(int((i + 1) * seg_len / h_len), 1)
                    norm_chars.append(ch)
                    char_map.append((c_start, sub_end if i == h_len - 1 else min(sub_end, max(c_start + 1, c_end))))
        pos = nxt_spec

    return ''.join(norm_chars), char_map


def get_diff_masks(manga_jp, anime_jp):
    """إرجاع أقنعة الأحرف المختلفة لفظيًا بين نص الفقاعة ونص الحلقة"""
    if not anime_jp or anime_jp == '—':
        return [True] * len(manga_jp or ''), []
    m_norm, m_map = build_phonetic_map(manga_jp)
    a_norm, a_map = build_phonetic_map(anime_jp)
    m_diff = [False] * len(manga_jp)
    a_diff = [False] * len(anime_jp)
    sm = SequenceMatcher(None, m_norm, a_norm, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag in ('replace', 'delete'):
            for idx in range(i1, i2):
                for p in range(m_map[idx][0], m_map[idx][1]):
                    m_diff[p] = True
        if tag in ('replace', 'insert'):
            for idx in range(j1, j2):
                for p in range(a_map[idx][0], a_map[idx][1]):
                    a_diff[p] = True
    return m_diff, a_diff


def format_diff_rich_html(text, mask):
    """تنسيق النص بصيغة HTML لعرض الفوارق باللون الأحمر الغامق داخل جدول البرنامج"""
    if not text or text == '—':
        return '<span style="color:#78909c;">—</span>'
    if not mask:
        return html.escape(text)
    out = []
    i = 0
    n = len(text)
    while i < n:
        if mask[i]:
            j = i
            while j < n and mask[j]:
                j += 1
            seg = html.escape(text[i:j])
            out.append(f'<span style="color:#ff5252; font-weight:bold; background-color:rgba(255,82,82,0.16);">{seg}</span>')
            i = j
        else:
            out.append(html.escape(text[i]))
            i += 1
    return ''.join(out)


class MangaOCROnnx:
    """محرك قراءة النصوص اليابانية للفقاعات (Manga-OCR ONNX) بدون الحاجة إلى PyTorch"""
    _instance = None

    @classmethod
    def get_instance(cls, model_dir=None):
        if cls._instance is None:
            if model_dir is None:
                candidates = []
                if getattr(sys, "frozen", False):
                    exe_dir = os.path.dirname(sys.executable)
                    candidates.append(os.path.join(exe_dir, "models", "manga_ocr"))
                    meipass = getattr(sys, "_MEIPASS", "")
                    if meipass:
                        candidates.append(os.path.join(meipass, "models", "manga_ocr"))
                base_dir = os.path.dirname(os.path.abspath(__file__))
                candidates.append(os.path.join(base_dir, "models", "manga_ocr"))
                candidates.append(os.path.expanduser("~/.cache/CleanManga/models/manga_ocr"))
                model_dir = candidates[0]
                for cand in candidates:
                    if os.path.isdir(cand) and os.path.exists(os.path.join(cand, "vocab.txt")):
                        model_dir = cand
                        break
            cls._instance = cls(model_dir)
        return cls._instance

    def __init__(self, model_dir):
        self.model_dir = model_dir
        self.available = False
        self.vocab = []
        self.encoder = None
        self.decoder = None
        if ort is None:
            return
        vocab_path = os.path.join(model_dir, 'vocab.txt')
        enc_path = os.path.join(model_dir, 'encoder_model.onnx')
        dec_path = os.path.join(model_dir, 'decoder_model.onnx')
        if os.path.exists(vocab_path) and os.path.exists(enc_path) and os.path.exists(dec_path):
            with open(vocab_path, 'r', encoding='utf-8') as f:
                self.vocab = [line.rstrip('\n') for line in f]
            sess_opts = ort.SessionOptions()
            sess_opts.intra_op_num_threads = max(1, (os.cpu_count() or 4) - 1)
            self.encoder = ort.InferenceSession(enc_path, sess_opts, providers=['CPUExecutionProvider'])
            self.decoder = ort.InferenceSession(dec_path, sess_opts, providers=['CPUExecutionProvider'])
            self.available = True

    def __call__(self, img_bgr_or_pil):
        if not self.available:
            return ''
        if isinstance(img_bgr_or_pil, np.ndarray):
            img_rgb = cv2.cvtColor(img_bgr_or_pil, cv2.COLOR_BGR2RGB)
            pil_img = Image.fromarray(img_rgb)
        else:
            pil_img = img_bgr_or_pil
        img = pil_img.convert('L').convert('RGB').resize((224, 224), Image.Resampling.BILINEAR)
        arr = np.asarray(img, dtype=np.float32) / 255.0
        arr = (arr - 0.5) / 0.5
        arr = np.transpose(arr, (2, 0, 1))[None, ...]

        enc_hidden = self.encoder.run(None, {'pixel_values': arr})[0]
        token_ids = [2]
        for _ in range(160):
            inp_ids = np.array([token_ids], dtype=np.int64)
            logits = self.decoder.run(None, {
                'input_ids': inp_ids,
                'encoder_hidden_states': enc_hidden
            })[0]
            next_id = int(np.argmax(logits[0, -1]))
            if next_id == 3:
                break
            token_ids.append(next_id)

        tokens = []
        for tid in token_ids[1:]:
            if 0 <= tid < len(self.vocab):
                tok = self.vocab[tid]
                if tok not in ('[PAD]', '[UNK]', '[CLS]', '[SEP]', '[MASK]'):
                    tokens.append(tok.replace('##', ''))
        text = ''.join(tokens)
        text = re.sub(r'\s+', '', text)
        return jaconv.z2h(text, kana=False, digit=True, ascii=True) if jaconv else text


def crop_bubble_interior(img_bgr, solid_mask, bx, by, bw, bh):
    """قص النص الداخلي للفقاعة مع مسح حدود الفقاعة السوداء لضمان دقة قراءة Manga-OCR"""
    h_img, w_img = img_bgr.shape[:2]
    x1 = max(0, int(bx))
    y1 = max(0, int(by))
    x2 = min(w_img, int(bx + bw))
    y2 = min(h_img, int(by + bh))
    crop = img_bgr[y1:y2, x1:x2].copy()
    if solid_mask is not None:
        m_crop = solid_mask[y1:y2, x1:x2]
        if m_crop.shape[:2] == crop.shape[:2]:
            k_erode = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
            m_inner = cv2.erode(m_crop, k_erode, iterations=1)
            if np.count_nonzero(m_inner) > 50:
                crop[m_inner == 0] = (255, 255, 255)
            else:
                crop[m_crop == 0] = (255, 255, 255)
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    dark_y, dark_x = np.where(gray < 200)
    if len(dark_x) > 5 and len(dark_y) > 5:
        pad = 6
        tx1 = max(0, int(np.min(dark_x)) - pad)
        ty1 = max(0, int(np.min(dark_y)) - pad)
        tx2 = min(crop.shape[1], int(np.max(dark_x)) + pad + 1)
        ty2 = min(crop.shape[0], int(np.max(dark_y)) + pad + 1)
        crop = crop[ty1:ty2, tx1:tx2]
    return cv2.copyMakeBorder(crop, 8, 8, 8, 8, cv2.BORDER_CONSTANT, value=(255, 255, 255))


def _create_line_kernel(length, angle_deg):
    ks = max(9, int(length) | 1)
    kern = np.zeros((ks, ks), dtype=np.uint8)
    c = ks // 2
    rad = np.deg2rad(angle_deg)
    dx = int(round(np.cos(rad) * c))
    dy = int(round(np.sin(rad) * c))
    cv2.line(kern, (c - dx, c - dy), (c + dx, c + dy), 1, thickness=2)
    return kern


from functools import cmp_to_key


def detect_ordered_panels_v2(img_bgr):
    """كشف إطارات صفحة المانغا (بما فيها المائلة والطولية) وترتيبها بالترتيب الياباني (يمين-لليسار، أعلى-لأسفل)"""
    H, W = img_bgr.shape[:2]
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY) if len(img_bgr.shape) == 3 else img_bgr
    _, binary = cv2.threshold(gray, 70, 255, cv2.THRESH_BINARY_INV)
    combined = np.zeros_like(binary)
    for angle in [0, 5, -5, 8, -8, 82, -82, 85, -85, 90]:
        length = max(35, int(min(W, H) * 0.06))
        k = np.zeros((length, length), dtype=np.uint8)
        rad = np.deg2rad(angle)
        cx, cy = length // 2, length // 2
        x1 = int(round(cx - (length // 2 - 1) * np.cos(rad)))
        y1 = int(round(cy - (length // 2 - 1) * np.sin(rad)))
        x2 = int(round(cx + (length // 2 - 1) * np.cos(rad)))
        y2 = int(round(cy + (length // 2 - 1) * np.sin(rad)))
        cv2.line(k, (x1, y1), (x2, y2), 1, 1)
        opened = cv2.morphologyEx(binary, cv2.MORPH_OPEN, k)
        combined = cv2.bitwise_or(combined, opened)

    contours, _ = cv2.findContours(combined, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    raw_panels = []
    for c in contours:
        x, y, w, h = cv2.boundingRect(c)
        if w >= W * 0.12 and h >= H * 0.08 and (w * h) >= (W * H * 0.03):
            raw_panels.append((x, y, w, h, cv2.convexHull(c)))

    panels = []
    for i, (x1, y1, w1, h1, h_c1) in enumerate(raw_panels):
        contained = False
        for j, (x2, y2, w2, h2, h_c2) in enumerate(raw_panels):
            if i != j and (w2 * h2) > (w1 * h1):
                ix1, iy1 = max(x1, x2), max(y1, y2)
                ix2, iy2 = min(x1 + w1, x2 + w2), min(y1 + h1, y2 + h2)
                if ix2 > ix1 and iy2 > iy1:
                    inter = (ix2 - ix1) * (iy2 - iy1)
                    if inter / float(w1 * h1) > 0.70:
                        contained = True
                        break
        if not contained:
            panels.append((x1, y1, w1, h1, h_c1))

    def cmp_panel(a, b):
        ax, ay, aw, ah, _ = a
        bx, by, bw, bh, _ = b
        if ay + ah <= by + 35:
            return -1
        if by + bh <= ay + 35:
            return 1
        acx = ax + aw / 2.0
        bcx = bx + bw / 2.0
        return -1 if acx > bcx else 1

    panels.sort(key=cmp_to_key(cmp_panel))
    return panels


def sort_page_bubbles_panel_aware(img_bgr, bubble_records):
    """ترتيب فقاعات الصفحة وفق الإطارات أولًا ثم من اليمين لليسار ومن الأعلى للأسفل داخل كل إطار"""
    H, W = img_bgr.shape[:2]
    panels = detect_ordered_panels_v2(img_bgr)
    assigned = {i: [] for i in range(len(panels) + 1)}

    for b in bubble_records:
        bx, by, bw, bh = int(b['bx']), int(b['by']), int(b['bw']), int(b['bh'])
        # استبعاد أرقام الصفحات الصغيرة الملتصقة بحافة الورقة الخارجية
        if (by <= 2 or bx <= 2 or bx + bw >= W - 2) and bw < 50 and bh < 65:
            continue
        cx, cy = float(b['cx']), float(b['cy'])
        best_p = len(panels)
        best_d = -1e9
        for pi, (px, py, pw, ph, hull) in enumerate(panels):
            d = cv2.pointPolygonTest(hull, (cx, cy), True)
            if d >= -8.0:
                best_p = pi
                break
            if d > best_d:
                best_d = d
                best_p = pi
        assigned[best_p].append(b)

    def cmp_b(a, b):
        ax, ay, aw, ah = a['bx'], a['by'], a['bw'], a['bh']
        bx, by, bw, bh = b['bx'], b['by'], b['bw'], b['bh']
        h_ov = max(0, min(ax + aw, bx + bw) - max(ax, bx))
        if ay + ah <= by + 10 and h_ov > min(aw, bw) * 0.25:
            return -1
        if by + bh <= ay + 10 and h_ov > min(aw, bw) * 0.25:
            return 1
        acx, bcx = ax + aw / 2.0, bx + bw / 2.0
        if abs(acx - bcx) > 20:
            return -1 if acx > bcx else 1
        return -1 if ay < by else 1

    sorted_bubbles = []
    for pi in range(len(panels) + 1):
        grp = assigned[pi]
        grp.sort(key=cmp_to_key(cmp_b))
        sorted_bubbles.extend(grp)
    return sorted_bubbles


def find_overlapping_ar_subs(ar_subs, start_ms, end_ms):
    dur = max(1, end_ms - start_ms)
    matched = []
    for ar in ar_subs:
        ar_dur = max(1, ar['end'] - ar['start'])
        inter = max(0, min(end_ms, ar['end']) - max(start_ms, ar['start']))
        if inter >= 450 or (inter / float(ar_dur)) >= 0.30 or (inter / float(dur)) >= 0.35:
            matched.append(ar)
    if not matched:
        mid = (start_ms + end_ms) / 2.0
        best_ar = None
        best_d = 1200.0
        for ar in ar_subs:
            if ar['start'] - 800 <= mid <= ar['end'] + 800:
                ar_mid = (ar['start'] + ar['end']) / 2.0
                d = abs(mid - ar_mid)
                if d < best_d:
                    best_d = d
                    best_ar = ar
        if best_ar is not None:
            matched.append(best_ar)
    return matched


def inject_manga_expressions(ar_text, manga_jp):
    if not ar_text:
        return ar_text
    out = ar_text.strip()
    if len(manga_jp) > 10 and re.match(r'^(?:オッホン|オルホン|オルルボン)', manga_jp):
        if 'احم' not in out and 'كح' not in out:
            out = 'احم... ' + out
    syms = extract_expressive_symbols(manga_jp)
    for sym in syms:
        if sym not in out:
            out = out + ' ' + sym
    return out


_TRANSLATION_CACHE = {}
_TRANSLATION_CACHE_PATH = os.path.expanduser("~/.config/CleanManga/translation_suggestions_cache.json")
try:
    if os.path.exists(_TRANSLATION_CACHE_PATH):
        with open(_TRANSLATION_CACHE_PATH, "r", encoding="utf-8") as _f_tc:
            _loaded_tc = json.load(_f_tc)
            if isinstance(_loaded_tc, dict):
                _TRANSLATION_CACHE.update(_loaded_tc)
except Exception:
    pass


def _save_translation_cache():
    try:
        os.makedirs(os.path.dirname(_TRANSLATION_CACHE_PATH), exist_ok=True)
        tmp_tc = _TRANSLATION_CACHE_PATH + ".tmp"
        with open(tmp_tc, "w", encoding="utf-8") as _f_tc:
            json.dump(_TRANSLATION_CACHE, _f_tc, ensure_ascii=False, indent=2)
        os.replace(tmp_tc, _TRANSLATION_CACHE_PATH)
    except Exception:
        pass


def suggest_manga_translation(jp_text):
    """
    اقتراح ترجمة عربية ذكية لفقاعة مانغا:
    1. فحص قاموس المؤثرات والتنهدات والأصوات البشرية (SFX).
    2. فحص قاموس التعجبات والتفاعلات الشهيرة في المانغا وحوارات الشخصيات.
    3. الاتصال بمحركات الترجمة السحابية المتعددة (clients5 + gtx + MyMemory) لتفادي حظر HTTP 429.
    """
    if not jp_text:
        return ''
    jp_clean = jp_text.strip()
    if not jp_clean:
        return ''
    if jp_clean in _TRANSLATION_CACHE and _TRANSLATION_CACHE[jp_clean]:
        return _TRANSLATION_CACHE[jp_clean]

    core_punct_stripped = re.sub(r'[…\.!\?？！。、]+$', '', jp_clean).strip()
    for d in (VOCAL_SFX_DICT, MANGA_EXPRESSIONS_DICT):
        if jp_clean in d:
            res = inject_manga_expressions(d[jp_clean], jp_clean)
            _TRANSLATION_CACHE[jp_clean] = res
            return res
        if core_punct_stripped in d:
            res = inject_manga_expressions(d[core_punct_stripped], jp_clean)
            _TRANSLATION_CACHE[jp_clean] = res
            return res
        for k, v in d.items():
            if k == core_punct_stripped or (len(k) >= 2 and k in jp_clean and len(jp_clean) <= len(k) + 3):
                res = inject_manga_expressions(v, jp_clean)
                _TRANSLATION_CACHE[jp_clean] = res
                return res

    import urllib.request, urllib.parse

    # المحرك 1: clients5.google.com (سريع ولا يخضع لحظر 429 الخاص بـ gtx)
    try:
        url1 = f'https://clients5.google.com/translate_a/t?client=dict-chrome-ex&sl=ja&tl=ar&q={urllib.parse.quote(jp_clean)}'
        req1 = urllib.request.Request(url1, headers={'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) Chrome/122.0.0.0'})
        with urllib.request.urlopen(req1, timeout=4.5) as resp:
            data = json.loads(resp.read().decode('utf-8'))
            trans = ''
            if isinstance(data, list) and data:
                if isinstance(data[0], str):
                    trans = ' '.join(str(x) for x in data if x).strip()
                elif isinstance(data[0], list):
                    trans = ''.join(str(p[0]) for p in data[0] if p and p[0]).strip()
            if trans:
                trans = inject_manga_expressions(trans, jp_clean)
                _TRANSLATION_CACHE[jp_clean] = trans
                _save_translation_cache()
                return trans
    except Exception:
        pass

    # المحرك 2: translate.googleapis.com (client=gtx)
    try:
        url2 = f'https://translate.googleapis.com/translate_a/single?client=gtx&sl=ja&tl=ar&dt=t&q={urllib.parse.quote(jp_clean)}'
        req2 = urllib.request.Request(url2, headers={'User-Agent': 'Mozilla/5.0 (CleanManga AI Translator)'})
        with urllib.request.urlopen(req2, timeout=4.0) as resp:
            data = json.loads(resp.read().decode('utf-8'))
            parts = []
            if data and isinstance(data, list) and len(data) > 0 and isinstance(data[0], list):
                for p in data[0]:
                    if p and len(p) > 0 and p[0]:
                        parts.append(p[0])
            trans = ''.join(parts).strip()
            if trans:
                trans = inject_manga_expressions(trans, jp_clean)
                _TRANSLATION_CACHE[jp_clean] = trans
                _save_translation_cache()
                return trans
    except Exception:
        pass

    # المحرك 3: MyMemory API كبديل احتياطي ثالث
    try:
        url3 = f'https://api.mymemory.translated.net/get?q={urllib.parse.quote(jp_clean)}&langpair=ja|ar'
        req3 = urllib.request.Request(url3, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req3, timeout=4.5) as resp:
            data = json.loads(resp.read().decode('utf-8'))
            trans = (data.get('responseData', {}) or {}).get('translatedText', '').strip()
            if trans and 'MYMEMORY WARNING' not in trans.upper():
                trans = inject_manga_expressions(trans, jp_clean)
                _TRANSLATION_CACHE[jp_clean] = trans
                _save_translation_cache()
                return trans
    except Exception:
        pass

    return ''


def _split_multispeaker_cc_subs(jp_subs):
    """
    تقسيم سطور ترجمة الأنمي اليابانية (CC) التي تجمع متحدثَين أو أكثر في بطاقة زمنية واحدة
    (مثل: （蘭）そうね \\n （コナン）あっ もしかして—)
    إلى سطور متتابعة بتوقيت نسبي حتى لا تطغى جملة المتحدث الثاني على فقاعة المتحدث الأول القصيرة.
    """
    if not jp_subs:
        return jp_subs
    speaker_hdr_re = re.compile(r'^\s*[（\(][^）\)]{1,24}[）\)]\s*(.*)$')
    out = []
    for s in jp_subs:
        raw_txt = s.get('text') or ''
        lines = [ln.strip() for ln in raw_txt.splitlines() if ln.strip()]
        if len(lines) < 2:
            ns = dict(s)
            ns['idx'] = len(out)
            out.append(ns)
            continue

        turns = []
        for ln in lines:
            if speaker_hdr_re.match(ln):
                if turns and normalize_jp_for_match(turns[-1]):
                    turns.append(ln)
                elif turns:
                    turns[-1] = turns[-1] + '\n' + ln
                else:
                    turns.append(ln)
            else:
                if turns:
                    turns[-1] = turns[-1] + '\n' + ln
                else:
                    turns.append(ln)

        weights = [len(normalize_jp_for_match(t)) for t in turns]
        if len(turns) < 2 or sum(1 for w in weights if w > 0) < 2:
            ns = dict(s)
            ns['idx'] = len(out)
            out.append(ns)
            continue

        valid_turns = [(t, max(1, w)) for t, w in zip(turns, weights) if w > 0]
        s_ms = int(s.get('start', 0))
        e_ms = int(s.get('end', s_ms))
        dur = max(0, e_ms - s_ms)
        total_w = float(sum(w for _, w in valid_turns)) or 1.0
        cur_ms = s_ms
        for t_idx, (t_txt, w) in enumerate(valid_turns):
            if t_idx == len(valid_turns) - 1:
                nxt_ms = e_ms
            else:
                nxt_ms = cur_ms + int(round(dur * (w / total_w)))
            ns = dict(s)
            ns['idx'] = len(out)
            ns['start'] = cur_ms
            ns['end'] = max(cur_ms, nxt_ms)
            ns['text'] = t_txt
            out.append(ns)
            cur_ms = nxt_ms
    return out


def _merge_duplicate_cc_subs(jp_subs, max_gap_ms=150):
    """
    دمج بطاقات CC اليابانية المتلاصقة ذات النص المنطوق المتطابق تمامًا
    (شائع في ترجمات Amazon Prime CC حين يظهر أو يختفي مؤثر صوتي متزامن فيقسم السطر الواحد إلى بطاقتين متتاليتين).
    """
    if not jp_subs:
        return jp_subs
    out = []
    for s in jp_subs:
        ns = dict(s)
        norm = normalize_jp_for_match(ns.get('text', ''))
        merged = False
        if norm:
            s_start = int(ns.get('start', 0))
            s_end = int(ns.get('end', s_start))
            for back in range(1, min(4, len(out)) + 1):
                prev = out[-back]
                prev_norm = normalize_jp_for_match(prev.get('text', ''))
                if prev_norm != norm:
                    continue
                p_start = int(prev.get('start', 0))
                p_end = int(prev.get('end', p_start))
                if s_start <= p_end + max_gap_ms and s_end >= p_start:
                    prev['start'] = min(p_start, s_start)
                    prev['end'] = max(p_end, s_end)
                    merged = True
                    break
        if not merged:
            out.append(ns)
    for idx, item in enumerate(out):
        item['idx'] = idx
    return out


def _trim_span_edge_noise(jp_subs, k_start, span_len):
    """إزالة أسطر المؤثرات الصوتية غير المنطوقة (مثل '（携帯電話の操作音）') من طرفي النطاق."""
    while span_len > 1 and not normalize_jp_for_match(jp_subs[k_start]['text']):
        k_start += 1
        span_len -= 1
    while span_len > 1 and not normalize_jp_for_match(jp_subs[k_start + span_len - 1]['text']):
        span_len -= 1
    return k_start, span_len


def build_manga_only_results(chapter_data):
    """
    بناء صفوف جدول الترجمة مباشرة من فقاعات الفصل دون ملفات ترجمة للحلقة:
    تُعرض كل فقاعة بنصها الأصلي وبحالة MANGA_ONLY ("غير موجود في الأنمي").
    """
    results = []
    for p_str in sorted(chapter_data.keys(), key=lambda x: int(x) if str(x).isdigit() else 999):
        p_val = int(p_str) if str(p_str).isdigit() else p_str
        for b_i, b in enumerate(chapter_data[p_str] or []):
            m_jp_raw = (b.get('jp_text') or '').replace('\n', ' ').strip()
            results.append({
                'page': p_val,
                'file_path': b.get('file_path', ''),
                'bubble_idx': b.get('bubble_idx', b_i + 1),
                'bbox': b.get('bbox'),
                'box_rect': b.get('box_rect'),
                'poly_pts': b.get('poly_pts'),
                'is_inverted': b.get('is_inverted', False),
                'needs_bleach': b.get('needs_bleach', True),
                'bubble_shape': b.get('bubble_shape', 'oval'),
                'manga_jp': m_jp_raw,
                'anime_jp': '—',
                'anime_ar': '',
                'score': 0.0,
                'status': 'MANGA_ONLY',
                'ar_nums': [],
                'jp_nums': [],
                'manga_jp_html': format_diff_rich_html(m_jp_raw, [False] * len(m_jp_raw)) if m_jp_raw else '<span style="color:#78909c;">—</span>',
                'anime_jp_html': '<span style="color:#78909c;">—</span>',
                'has_diff': False,
            })
    return results


def align_chapter_to_episode(chapter_data, jp_subs, ar_subs, page_meta=None):
    """
    المطابقة الشاملة بين فقاعات الفصل وملفي الترجمة اليابانية والعربية للحلقة.
    تُرجع قائمة قواميس لكل فقاعة تحتوي على النصوص، نسبة التطابق، وأقنعة الفوارق الحمراء.
    """
    all_bubbles = []
    for p_str in sorted(chapter_data.keys(), key=lambda x: int(x) if str(x).isdigit() else 999):
        for b in chapter_data[p_str]:
            b_copy = dict(b)
            b_copy['page'] = int(p_str) if str(p_str).isdigit() else p_str
            all_bubbles.append(b_copy)

    if not all_bubbles:
        return []
    if not jp_subs:
        return build_manga_only_results(chapter_data)

    jp_subs, ar_subs = _sync_parallel_txt_timings(jp_subs, ar_subs)
    jp_subs = _split_multispeaker_cc_subs(jp_subs)
    jp_subs = _merge_duplicate_cc_subs(jp_subs)
    ar_subs, _auto_shift_ms = sync_jp_ar_subtitles(jp_subs, ar_subs)

    long_start_bubbles = [b for b in all_bubbles[:15] if len(normalize_jp_for_match(b.get('jp_text', ''))) >= 6][:5]
    best_start_idx = 0
    best_start_score = -1.0
    if long_start_bubbles and len(jp_subs) > 10:
        for k in range(len(jp_subs) - 10):
            window_txt = ' '.join(s['text'] for s in jp_subs[k:k+10])
            sc = sum(jp_similarity(b['jp_text'], window_txt) for b in long_start_bubbles)
            if sc > best_start_score:
                best_start_score = sc
                best_start_idx = k

    cur_jp_idx = max(0, best_start_idx - 2)
    used_jp_indices = set()
    results = []
    i = 0
    n_b = len(all_bubbles)

    def _span_has_used(k_start, span_len):
        return any((k_start + offset) in used_jp_indices for offset in range(span_len))

    _jp_has_spoken = [bool(normalize_jp_for_match(s['text'])) for s in jp_subs]

    def _spoken_sub_count(k_start, span_len):
        return sum(1 for j in range(k_start, k_start + span_len) if _jp_has_spoken[j])

    def _span_edges_spoken(k_start, span_len):
        return span_len >= 1 and _jp_has_spoken[k_start] and _jp_has_spoken[k_start + span_len - 1]

    def _dist_penalty(k_start):
        if k_start < cur_jp_idx:
            return 0.06 * (cur_jp_idx - k_start)
        d = k_start - cur_jp_idx
        return 0.004 * d if d <= 2 else (0.008 + 0.012 * (d - 2))

    while i < n_b:
        b = all_bubbles[i]
        b_jp = b.get('jp_text', '')
        b_clean = normalize_jp_for_match(b_jp)
        b_kana = normalize_jp_kana(b_jp)

        # 1. فحص ما إذا كانت الفقاعة الحالية والتي تليها تشتركان في سطر أنمي واحد (تقسيم 1:2)
        if i + 1 < n_b:
            b_next = all_bubbles[i + 1]
            b_next_jp = b_next.get('jp_text', '')
            b_next_kana = normalize_jp_kana(b_next_jp)
            combined_manga_jp = b_jp + b_next_jp

            best_single_sc = 0.0
            best_single_span = None
            for k in range(max(0, cur_jp_idx - 2), min(len(jp_subs), cur_jp_idx + 16)):
                for L in range(1, 5):
                    if k + L <= len(jp_subs) and _span_edges_spoken(k, L) and not _span_has_used(k, L):
                        span_txt = ' '.join(s['text'] for s in jp_subs[k:k+L])
                        sp_cnt = _spoken_sub_count(k, L)
                        sc = full_span_similarity(b_jp, span_txt) - 0.022 * max(0, sp_cnt - 1) - _dist_penalty(k)
                        if sc > best_single_sc:
                            best_single_sc = sc
                            best_single_span = (k, L)

            best_pair_sc = 0.0
            best_pair_span = None
            for k in range(max(0, cur_jp_idx - 2), min(len(jp_subs), cur_jp_idx + 16)):
                for L in range(1, 5):
                    if k + L <= len(jp_subs) and _span_edges_spoken(k, L) and not _span_has_used(k, L):
                        span_txt = ' '.join(s['text'] for s in jp_subs[k:k+L])
                        sp_cnt = _spoken_sub_count(k, L)
                        sc = full_span_similarity(combined_manga_jp, span_txt) - 0.015 * max(0, sp_cnt - 1) - _dist_penalty(k)
                        if sc > best_pair_sc:
                            best_pair_sc = sc
                            best_pair_span = (k, L)

            prefix_pair_match = False
            if best_pair_span is not None and len(b_kana) <= 5 and len(b_next_kana) >= 3:
                pk, pL = best_pair_span
                span_kana = normalize_jp_kana(' '.join(s['text'] for s in jp_subs[pk:pk+pL]))
                if (span_kana.startswith(b_kana[:max(2, len(b_kana))]) or (len(b_kana) == 1 and b_next_kana.startswith(b_kana))) and best_pair_sc >= 0.68 and best_single_sc < 0.60:
                    prefix_pair_match = True

            same_ar_target = False
            if best_single_span is not None and best_single_sc >= 0.55:
                k1, L1 = best_single_span
                ar1 = find_overlapping_ar_subs(ar_subs, jp_subs[k1]['start'], jp_subs[k1+L1-1]['end'])
                best_n_sc = 0.0
                best_n_span = None
                for k2 in range(max(0, k1), min(len(jp_subs), k1 + 4)):
                    for L2 in range(1, 4):
                        if k2 + L2 <= len(jp_subs) and not _span_has_used(k2, L2):
                            sp_cnt2 = _spoken_sub_count(k2, L2)
                            sc2 = full_span_similarity(b_next_jp, ' '.join(s['text'] for s in jp_subs[k2:k2+L2])) - 0.022 * max(0, sp_cnt2 - 1)
                            if sc2 > best_n_sc:
                                best_n_sc = sc2
                                best_n_span = (k2, L2)
                if best_n_span and best_n_sc >= 0.55:
                    k2, L2 = best_n_span
                    ar2 = find_overlapping_ar_subs(ar_subs, jp_subs[k2]['start'], jp_subs[k2+L2-1]['end'])
                    if ar1 and ar2 and [a['num'] for a in ar1] == [a['num'] for a in ar2]:
                        same_ar_target = True
                        best_pair_span = (min(k1, k2), max(k1 + L1, k2 + L2) - min(k1, k2))
                        best_pair_sc = max(best_pair_sc, (best_single_sc + best_n_sc) / 2.0)

            # كشف سطر أنمي واحد يجمع الفقاعة الحالية وجزءًا مختصرًا/مُعاد صياغته من الفقاعة التالية
            leftover_pair_match = False
            if best_single_span is not None and best_single_sc >= 0.50 and not same_ar_target:
                k1, L1 = best_single_span
                span_subs_1 = jp_subs[k1:k1+L1]
                jp_raw_1 = ' '.join(strip_cc_annotations(s['text']).replace('\n', ' ').strip() for s in span_subs_1)
                parts_1 = split_jp_by_bubbles(jp_raw_1, [b_jp, b_next_jp])
                if len(parts_1) == 2 and parts_1[0] and parts_1[1]:
                    full_before_1 = full_span_similarity(b_jp, jp_raw_1)
                    full_p1 = full_span_similarity(b_jp, parts_1[0])
                    sim_p1 = jp_similarity(b_jp, parts_1[0])
                    sim_p2 = jp_similarity(b_next_jp, parts_1[1])
                    p2_k = normalize_jp_kana(parts_1[1])
                    lcs_p2 = (
                        SequenceMatcher(None, b_next_kana, p2_k).find_longest_match(0, len(b_next_kana), 0, len(p2_k)).size
                        if (b_next_kana and p2_k) else 0
                    )
                    best_after_sc = 0.0
                    for k2 in range(k1 + L1, min(len(jp_subs), k1 + L1 + 3)):
                        for L2 in range(1, 3):
                            if k2 + L2 <= len(jp_subs) and not _span_has_used(k2, L2):
                                sc_a = full_span_similarity(b_next_jp, ' '.join(s['text'] for s in jp_subs[k2:k2+L2]))
                                if sc_a > best_after_sc:
                                    best_after_sc = sc_a
                    if (
                        full_p1 >= full_before_1 + 0.08
                        and sim_p1 >= 0.65
                        and ((sim_p2 >= 0.38 and lcs_p2 >= 3) or sim_p2 >= 0.52)
                        and best_after_sc < max(0.55, sim_p2 + 0.12)
                    ):
                        leftover_pair_match = True
                        best_pair_span = (k1, L1)
                        best_pair_sc = max(best_pair_sc, (sim_p1 + sim_p2) / 2.0)

            pair_parts_valid = False
            jp_parts_tmp = []
            if best_pair_span:
                pk, pL = best_pair_span
                span_subs_tmp = jp_subs[pk:pk+pL]
                jp_raw_tmp = ' '.join(strip_cc_annotations(s['text']).replace('\n', ' ').strip() for s in span_subs_tmp)
                jp_parts_tmp = split_jp_by_bubbles(jp_raw_tmp, [b_jp, b_next_jp])
                sim1 = jp_similarity(b_jp, jp_parts_tmp[0])
                sim2 = jp_similarity(b_next_jp, jp_parts_tmp[1] if len(jp_parts_tmp) > 1 else '')
                if ((sim1 >= 0.52 or prefix_pair_match) and sim2 >= 0.52) or leftover_pair_match:
                    pair_parts_valid = True

            # لا تدمج سطرين مستقلين تمامًا بترجمتين عربيتين منفصلتين في SPLIT_1/SPLIT_2
            independent_separate_subs = False
            if best_pair_span and pair_parts_valid and not same_ar_target and not leftover_pair_match:
                pk, pL = best_pair_span
                if pL >= 2 and len(jp_parts_tmp) == 2:
                    split_full_sum = (
                        full_span_similarity(b_jp, jp_parts_tmp[0])
                        + full_span_similarity(b_next_jp, jp_parts_tmp[1])
                    )
                    req_l = 0.68 if len(b_clean) <= 4 else 0.58
                    req_r = 0.68 if len(normalize_jp_for_match(b_next_jp)) <= 4 else 0.58
                    for cut in range(1, pL):
                        left_txt = ' '.join(s['text'] for s in jp_subs[pk:pk+cut])
                        right_txt = ' '.join(s['text'] for s in jp_subs[pk+cut:pk+pL])
                        sc_l = full_span_similarity(b_jp, left_txt)
                        sc_r = full_span_similarity(b_next_jp, right_txt)
                        if sc_l >= req_l and sc_r >= req_r and (sc_l + sc_r) >= split_full_sum - 0.08:
                            ar_l = find_overlapping_ar_subs(ar_subs, jp_subs[pk]['start'], jp_subs[pk+cut-1]['end'])
                            ar_r = find_overlapping_ar_subs(ar_subs, jp_subs[pk+cut]['start'], jp_subs[pk+pL-1]['end'])
                            if ar_l and ar_r and set(a['num'] for a in ar_l).isdisjoint(set(a['num'] for a in ar_r)):
                                independent_separate_subs = True
                                break

            if best_pair_span and pair_parts_valid and not independent_separate_subs and (
                (best_pair_sc >= 0.65 and best_pair_sc > best_single_sc + 0.08)
                or prefix_pair_match
                or same_ar_target
                or leftover_pair_match
            ):
                pk, pL = _trim_span_edge_noise(jp_subs, *best_pair_span)
                span_subs = jp_subs[pk:pk+pL]
                start_ms, end_ms = span_subs[0]['start'], span_subs[-1]['end']
                ar_matched = find_overlapping_ar_subs(ar_subs, start_ms, end_ms)
                ar_combined = '\n'.join(a['text'] for a in ar_matched)

                w1 = max(1, len(normalize_jp_for_match(b_jp)))
                w2 = max(1, len(normalize_jp_for_match(b_next_jp)))
                ar_parts = split_arabic_proportionally(ar_combined, [w1, w2])

                jp_raw_combined = ' '.join(strip_cc_annotations(s['text']).replace('\n', ' ').strip() for s in span_subs)
                jp_parts = split_jp_by_bubbles(jp_raw_combined, [b_jp, b_next_jp])
                sc_pct = round(min(100.0, max(best_pair_sc, jp_similarity(combined_manga_jp, jp_raw_combined)) * 100.0), 1)
                ar_nums = [a['num'] for a in ar_matched]
                jp_nums = [s['idx'] for s in span_subs]

                results.append({
                    'page': b['page'],
                    'file_path': b.get('file_path', ''),
                    'bubble_idx': b['bubble_idx'],
                    'bbox': b.get('bbox'),
                    'box_rect': b.get('box_rect'),
                    'poly_pts': b.get('poly_pts'),
                    'is_inverted': b.get('is_inverted', False),
                    'needs_bleach': b.get('needs_bleach', True),
                    'bubble_shape': b.get('bubble_shape', 'oval'),
                    'manga_jp': b_jp,
                    'anime_jp': jp_parts[0],
                    'anime_ar': inject_manga_expressions(ar_parts[0], b_jp),
                    'score': sc_pct,
                    'status': 'SPLIT_1',
                    'ar_nums': ar_nums,
                    'jp_nums': jp_nums
                })
                results.append({
                    'page': b_next['page'],
                    'file_path': b_next.get('file_path', ''),
                    'bubble_idx': b_next['bubble_idx'],
                    'bbox': b_next.get('bbox'),
                    'box_rect': b_next.get('box_rect'),
                    'poly_pts': b_next.get('poly_pts'),
                    'is_inverted': b_next.get('is_inverted', False),
                    'needs_bleach': b_next.get('needs_bleach', True),
                    'bubble_shape': b_next.get('bubble_shape', 'oval'),
                    'manga_jp': b_next_jp,
                    'anime_jp': jp_parts[1] if len(jp_parts) > 1 else jp_raw_combined,
                    'anime_ar': inject_manga_expressions(ar_parts[1] if len(ar_parts) > 1 else '', b_next_jp),
                    'score': sc_pct,
                    'status': 'SPLIT_2',
                    'ar_nums': ar_nums,
                    'jp_nums': jp_nums
                })
                used_jp_indices.update(range(pk, pk + pL))
                cur_jp_idx = max(cur_jp_idx, pk + pL)
                i += 2
                continue

        # 2. المطابقة المباشرة أو دمج عدة أسطر أنمي (1..5) لفقاعة واحدة
        best_sc = 0.0
        best_span = None
        if len(b_clean) <= 4:
            for k in range(cur_jp_idx, min(len(jp_subs), cur_jp_idx + 4)):
                if not _span_edges_spoken(k, 1) or _span_has_used(k, 1):
                    continue
                sc = full_span_similarity(b_jp, jp_subs[k]['text']) - 0.01 * max(0, k - cur_jp_idx)
                if sc > best_sc:
                    best_sc = sc
                    best_span = (k, 1)
            min_thresh = 0.68
        else:
            for k in range(max(0, cur_jp_idx - 2), min(len(jp_subs), cur_jp_idx + 18)):
                for L in range(1, 6):
                    if k + L <= len(jp_subs) and _span_edges_spoken(k, L) and not _span_has_used(k, L):
                        span_txt = ' '.join(s['text'] for s in jp_subs[k:k+L])
                        sc_full = full_span_similarity(b_jp, span_txt)
                        sc_part = jp_similarity(b_jp, span_txt) if L == 1 else sc_full
                        raw_sc = max(sc_full, sc_part * 0.90)
                        dist_fwd = max(0, k - cur_jp_idx)
                        dist_bwd = max(0, cur_jp_idx - k)
                        if dist_bwd > 0 or dist_fwd > 5:
                            req_raw = 0.68
                        elif dist_fwd >= 3:
                            req_raw = 0.58
                        else:
                            req_raw = 0.45
                        if raw_sc < req_raw:
                            continue
                        sp_cnt = _spoken_sub_count(k, L)
                        sc = raw_sc - 0.022 * max(0, sp_cnt - 1) - _dist_penalty(k)
                        if sc > best_sc:
                            best_sc = sc
                            best_span = (k, L)
            if best_sc < 0.55 and len(b_clean) >= 8:
                for k in range(max(0, cur_jp_idx - 12), min(len(jp_subs), cur_jp_idx + 35)):
                    for L in range(1, 5):
                        if k + L <= len(jp_subs) and _span_edges_spoken(k, L) and not _span_has_used(k, L):
                            span_txt = ' '.join(s['text'] for s in jp_subs[k:k+L])
                            sp_cnt = _spoken_sub_count(k, L)
                            sc = full_span_similarity(b_jp, span_txt) - 0.022 * max(0, sp_cnt - 1)
                            if sc > best_sc and sc >= 0.72:
                                best_sc = sc
                                best_span = (k, L)
            min_thresh = 0.45

        if best_span is None or best_sc < min_thresh:
            results.append({
                'page': b['page'],
                'file_path': b.get('file_path', ''),
                'bubble_idx': b['bubble_idx'],
                'bbox': b.get('bbox'),
                'box_rect': b.get('box_rect'),
                'poly_pts': b.get('poly_pts'),
                'is_inverted': b.get('is_inverted', False),
                'needs_bleach': b.get('needs_bleach', True),
                'bubble_shape': b.get('bubble_shape', 'oval'),
                'manga_jp': b_jp,
                'anime_jp': '—',
                'anime_ar': '',
                'score': round(best_sc * 100.0, 1) if best_sc > 0 else 0.0,
                'status': 'MANGA_ONLY',
                'ar_nums': [],
                'jp_nums': []
            })
            i += 1
            continue

        bk, bL = _trim_span_edge_noise(jp_subs, *best_span)
        span_subs = jp_subs[bk:bk+bL]
        start_ms, end_ms = span_subs[0]['start'], span_subs[-1]['end']
        ar_matched = find_overlapping_ar_subs(ar_subs, start_ms, end_ms)
        ar_combined = ' '.join(a['text'].replace('\n', ' ') for a in ar_matched)
        jp_raw_combined = ' '.join(strip_cc_annotations(s['text']).replace('\n', ' ').strip() for s in span_subs)
        sc_pct = round(min(100.0, jp_similarity(b_jp, jp_raw_combined) * 100.0), 1)

        results.append({
            'page': b['page'],
            'file_path': b.get('file_path', ''),
            'bubble_idx': b['bubble_idx'],
            'bbox': b.get('bbox'),
            'box_rect': b.get('box_rect'),
            'poly_pts': b.get('poly_pts'),
            'is_inverted': b.get('is_inverted', False),
            'needs_bleach': b.get('needs_bleach', True),
            'bubble_shape': b.get('bubble_shape', 'oval'),
            'manga_jp': b_jp,
            'anime_jp': jp_raw_combined,
            'anime_ar': inject_manga_expressions(ar_combined, b_jp),
            'score': sc_pct,
            'status': 'MERGED' if bL > 1 else 'MATCHED',
            'ar_nums': [a['num'] for a in ar_matched],
            'jp_nums': [s['idx'] for s in span_subs]
        })
        used_jp_indices.update(range(bk, bk + bL))
        cur_jp_idx = max(cur_jp_idx, bk + bL)
        i += 1

    # 3. مرحلة ما بعد المعالجة: منع تكرار نفس السطر العربي وتقسيمه تناسبيًا على الفقاعات المتتالية المشتركة فيه
    ar_by_num = {a['num']: a['text'] for a in ar_subs}
    matched_indices = [idx for idx, r in enumerate(results) if r['ar_nums']]
    g_start = 0
    while g_start < len(matched_indices):
        group = [matched_indices[g_start]]
        union_ar = list(results[matched_indices[g_start]]['ar_nums'])
        union_jp = list(results[matched_indices[g_start]]['jp_nums'])
        g_end = g_start + 1
        while g_end < len(matched_indices):
            nxt_idx = matched_indices[g_end]
            if nxt_idx - group[-1] <= 2 and set(results[nxt_idx]['ar_nums']) & set(union_ar):
                group.append(nxt_idx)
                for anum in results[nxt_idx]['ar_nums']:
                    if anum not in union_ar:
                        union_ar.append(anum)
                for jnum in results[nxt_idx]['jp_nums']:
                    if jnum not in union_jp:
                        union_jp.append(jnum)
                g_end += 1
            else:
                break
        if len(group) >= 3 or (len(group) == 2 and results[group[0]]['anime_ar'] == results[group[1]]['anime_ar']):
            full_ar = '\n'.join(ar_by_num[anum] for anum in union_ar if anum in ar_by_num)
            weights = [max(1, len(normalize_jp_for_match(results[idx]['manga_jp']))) for idx in group]
            ar_parts = split_arabic_proportionally(full_ar, weights)
            full_jp = ' '.join(strip_cc_annotations(jp_subs[j]['text']).replace('\n', ' ').strip() for j in sorted(union_jp))
            jp_parts = split_jp_by_bubbles(full_jp, [results[idx]['manga_jp'] for idx in group])
            for k_idx, r_idx in enumerate(group):
                results[r_idx]['anime_ar'] = inject_manga_expressions(ar_parts[k_idx] if k_idx < len(ar_parts) else '', results[r_idx]['manga_jp'])
                if k_idx < len(jp_parts) and jp_parts[k_idx]:
                    results[r_idx]['anime_jp'] = jp_parts[k_idx]
        g_start = g_end

    # 3.5. تصحيح الكلمات المشتركة على حدود الفقاعات المتتالية (مثل انتقال "うん" بين سطرين متجاورين في CC الأنمي)
    for idx in range(len(results) - 1):
        r_cur = results[idx]
        r_nxt = results[idx + 1]
        if r_cur.get('status') == 'MANGA_ONLY' or r_nxt.get('status') == 'MANGA_ONLY':
            continue
        j1 = r_cur.get('jp_nums') or []
        j2 = r_nxt.get('jp_nums') or []
        if not j1 or not j2:
            continue
        # لا تعد توزيع النص الياباني إلا إذا كان السطران متلاصقَين زمنيًّا أو مشتركَين في نفس السطر
        if not (max(j1) == min(j2) or max(j1) + 1 == min(j2)):
            continue
        combined_ajp = (r_cur.get('anime_jp', '') + ' ' + r_nxt.get('anime_jp', '')).strip()
        cur_sim = jp_similarity(r_cur['manga_jp'], r_cur['anime_jp']) + jp_similarity(r_nxt['manga_jp'], r_nxt['anime_jp'])
        re_split = split_jp_by_bubbles(combined_ajp, [r_cur['manga_jp'], r_nxt['manga_jp']])
        if len(re_split) == 2 and re_split[0] and re_split[1]:
            same_ar = bool(r_cur.get('ar_nums')) and (r_cur.get('ar_nums') == r_nxt.get('ar_nums'))
            moved_kana = abs(len(normalize_jp_kana(re_split[0])) - len(normalize_jp_kana(r_cur.get('anime_jp', ''))))
            if not same_ar and moved_kana > 5:
                continue
            new_sim = jp_similarity(r_cur['manga_jp'], re_split[0]) + jp_similarity(r_nxt['manga_jp'], re_split[1])
            if new_sim > cur_sim + 0.04:
                r_cur['anime_jp'] = re_split[0]
                r_nxt['anime_jp'] = re_split[1]
                r_cur['score'] = round(min(100.0, jp_similarity(r_cur['manga_jp'], re_split[0]) * 100.0), 1)
                r_nxt['score'] = round(min(100.0, jp_similarity(r_nxt['manga_jp'], re_split[1]) * 100.0), 1)

    # 3.6. إنقاذ الفقاعات MANGA_ONLY (فقاعة أو عدة فقاعات متتالية) المجاورة لفقاعة ابتلعت سطرًا مركبًا في الأنمي
    def _try_rescue_group(anchor_idx, group_indices):
        r_anchor = results[anchor_idx]
        anchor_ajp = r_anchor.get('anime_jp', '')
        if not anchor_ajp or anchor_ajp == '—':
            return False
        m_jps = [results[g]['manga_jp'] for g in group_indices]
        re_split = split_jp_by_bubbles(anchor_ajp, m_jps)
        if len(re_split) != len(group_indices) or not all(p and p.strip() for p in re_split):
            return False
        sims = [jp_similarity(m_jps[k], re_split[k]) for k in range(len(group_indices))]
        if not all(sv >= 0.50 for sv in sims):
            return False
        old_full = full_span_similarity(r_anchor['manga_jp'], anchor_ajp)
        new_full = full_span_similarity(''.join(m_jps), anchor_ajp)
        anchor_pos = group_indices.index(anchor_idx)
        old_anchor_sim = jp_similarity(r_anchor['manga_jp'], anchor_ajp)
        if new_full <= old_full + 0.02 and sims[anchor_pos] <= old_anchor_sim + 0.01:
            return False

        anchor_ar_nums = list(r_anchor.get('ar_nums') or [])
        anchor_jp_nums = list(r_anchor.get('jp_nums') or [])
        group_set = set(group_indices)
        shared_outside = bool(anchor_ar_nums) and any(
            bool(set(results[o_idx].get('ar_nums') or []) & set(anchor_ar_nums))
            for o_idx in range(len(results)) if o_idx not in group_set
        )
        if anchor_ar_nums and not shared_outside and all(an in ar_by_num for an in anchor_ar_nums):
            full_ar = '\n'.join(ar_by_num[an] for an in anchor_ar_nums)
        else:
            full_ar = r_anchor.get('anime_ar', '')
        weights = [max(1, len(normalize_jp_for_match(results[g]['manga_jp']))) for g in group_indices]
        ar_parts = split_arabic_proportionally(full_ar, weights)
        for k_idx, g_idx in enumerate(group_indices):
            results[g_idx]['anime_jp'] = re_split[k_idx]
            results[g_idx]['anime_ar'] = inject_manga_expressions(
                ar_parts[k_idx] if k_idx < len(ar_parts) else '',
                results[g_idx]['manga_jp']
            )
            results[g_idx]['score'] = round(min(100.0, sims[k_idx] * 100.0), 1)
            results[g_idx]['status'] = 'SPLIT_1' if k_idx == 0 else 'SPLIT_2'
            results[g_idx]['ar_nums'] = list(anchor_ar_nums)
            results[g_idx]['jp_nums'] = list(anchor_jp_nums)
        return True

    for idx in range(len(results)):
        r_anchor = results[idx]
        if r_anchor.get('status') not in ('MATCHED', 'MERGED', 'SPLIT_1', 'SPLIT_2'):
            continue
        if not (r_anchor.get('anime_jp') and r_anchor.get('anime_jp') != '—'):
            continue

        # 3.6.a: إنقاذ 1..3 فقاعات MANGA_ONLY متتالية قبل الفقاعة التي ابتلعت النص
        max_pre = 0
        while max_pre < 3 and (idx - max_pre - 1) >= 0 and results[idx - max_pre - 1].get('status') == 'MANGA_ONLY':
            max_pre += 1
        for run_len in range(max_pre, 0, -1):
            if _try_rescue_group(idx, list(range(idx - run_len, idx + 1))):
                break

        # 3.6.b: إنقاذ 1..2 فقاعات MANGA_ONLY متتالية بعد الفقاعة التي ابتلعت النص
        max_post = 0
        while max_post < 2 and (idx + max_post + 1) < len(results) and results[idx + max_post + 1].get('status') == 'MANGA_ONLY':
            max_post += 1
        for run_len in range(max_post, 0, -1):
            if _try_rescue_group(idx, list(range(idx, idx + run_len + 1))):
                break

    # 3.8. إدراج سطور الحلقة الواقعة في الفجوات بين فقاعتين متطابقتين (مثل نصوص السكرينتون دون حدود فقاعة)
    used_jp_nums = set()
    used_ar_nums = set()
    for r in results:
        for j in (r.get('jp_nums') or []):
            used_jp_nums.add(j)
        for a_n in (r.get('ar_nums') or []):
            used_ar_nums.add(a_n)

    def _build_anime_only_recs(gap_js, target_page, target_fp):
        pending_groups = []
        gap_ar_nums = set()
        for j in gap_js:
            s = jp_subs[j]
            jp_clean = strip_cc_annotations(s['text']).replace('\n', ' ').strip()
            jp_norm = normalize_jp_for_match(jp_clean)
            if not jp_clean or not jp_norm:
                continue
            ar_matched = find_overlapping_ar_subs(ar_subs, s['start'], s['end'])
            fresh_ar = [a for a in ar_matched if a['num'] not in used_ar_nums]
            ar_key = tuple(a['num'] for a in fresh_ar)

            if pending_groups and ar_key and pending_groups[-1]['ar_key'] == ar_key:
                pending_groups[-1]['jp'].append(s)
            else:
                unseen_ar = [a for a in fresh_ar if a['num'] not in gap_ar_nums]
                pending_groups.append({'jp': [s], 'ar': unseen_ar, 'ar_key': ar_key if unseen_ar else ()})
                for a in unseen_ar:
                    gap_ar_nums.add(a['num'])
        used_ar_nums.update(gap_ar_nums)

        gap_recs = []
        for grp in pending_groups:
            grp_jp = grp['jp']
            grp_ar = grp['ar']
            jp_combined = ' '.join(
                strip_cc_annotations(s['text']).replace('\n', ' ').strip() for s in grp_jp
            ).strip()
            ar_combined = ' '.join(a['text'].replace('\n', ' ').strip() for a in grp_ar).strip()
            if not ar_combined and len(normalize_jp_for_match(jp_combined)) < 2:
                continue
            gap_recs.append({
                'page': target_page,
                'file_path': target_fp,
                'bubble_idx': 'حلقة',
                'bbox': None,
                'box_rect': None,
                'poly_pts': None,
                'is_inverted': False,
                'needs_bleach': False,
                'bubble_shape': 'anime_only',
                'manga_jp': '',
                'anime_jp': jp_combined,
                'anime_ar': ar_combined,
                'score': 0.0,
                'status': 'ANIME_ONLY',
                'ar_nums': [a['num'] for a in grp_ar],
                'jp_nums': [s['idx'] for s in grp_jp],
            })
        return gap_recs

    all_pages = []
    if isinstance(page_meta, dict):
        for fp_m, meta in page_meta.items():
            if isinstance(meta, dict) and meta.get('p_num') not in (None, ''):
                try:
                    all_pages.append((int(meta['p_num']), fp_m))
                except (ValueError, TypeError):
                    pass
        all_pages.sort(key=lambda x: x[0])

    anchor_positions = [idx for idx, r in enumerate(results) if r.get('jp_nums')]
    leading_recs = []
    trailing_recs = []
    if anchor_positions:
        first_anchor = results[anchor_positions[0]]
        first_min_j = min(first_anchor['jp_nums'])
        lead_js = [
            j for j in range(0, first_min_j)
            if 0 <= j < len(jp_subs) and j not in used_jp_nums
        ]
        if 1 <= len(lead_js) <= 10:
            lead_page = first_anchor['page']
            lead_fp = first_anchor.get('file_path', '')
            try:
                first_p_int = int(first_anchor['page'])
                prev_pages = [(pn, pfp) for pn, pfp in all_pages if pn < first_p_int]
                if prev_pages:
                    lead_page, lead_fp = prev_pages[-1]
            except (ValueError, TypeError):
                pass
            leading_recs = _build_anime_only_recs(lead_js, lead_page, lead_fp)

    insertions_after = {}
    for pos_a, pos_b in zip(anchor_positions, anchor_positions[1:]):
        prev_max_j = max(results[pos_a]['jp_nums'])
        next_min_j = min(results[pos_b]['jp_nums'])
        if next_min_j <= prev_max_j + 1:
            continue
        gap_js = [
            j for j in range(prev_max_j + 1, next_min_j)
            if 0 <= j < len(jp_subs) and j not in used_jp_nums
        ]
        if not gap_js or len(gap_js) > 15:
            continue
        anchor_a = results[pos_a]
        gap_recs = _build_anime_only_recs(gap_js, anchor_a['page'], anchor_a.get('file_path', ''))
        if gap_recs:
            insertions_after[pos_a] = gap_recs

    if anchor_positions:
        last_anchor = results[anchor_positions[-1]]
        last_max_j = max(last_anchor['jp_nums'])
        trail_js = [
            j for j in range(last_max_j + 1, len(jp_subs))
            if 0 <= j < len(jp_subs) and j not in used_jp_nums
        ]
        if 1 <= len(trail_js) <= 10:
            trailing_recs = _build_anime_only_recs(trail_js, last_anchor['page'], last_anchor.get('file_path', ''))

    if leading_recs or insertions_after or trailing_recs:
        merged_results = list(leading_recs)
        for idx, r in enumerate(results):
            merged_results.append(r)
            if idx in insertions_after:
                merged_results.extend(insertions_after[idx])
        merged_results.extend(trailing_recs)
        results = merged_results

    # 4. توليد HTML الفوارق الحمراء لكل صف
    for r in results:
        m_jp_raw = (r.get('manga_jp') or '').replace('\n', ' ').strip()
        if r.get('status') == 'MANGA_ONLY':
            m_mask = [True] * len(m_jp_raw)
            r['manga_jp_html'] = format_diff_rich_html(m_jp_raw, m_mask)
            r['anime_jp_html'] = '<span style="color:#78909c;">—</span>'
            r['has_diff'] = True
        elif r.get('status') == 'ANIME_ONLY':
            a_jp_raw = strip_cc_annotations(r.get('anime_jp') or '').replace('\n', ' ').strip()
            r['anime_jp'] = a_jp_raw or '—'
            r['manga_jp'] = ''
            r['manga_jp_html'] = '<span style="color:#78909c;">—</span>'
            r['anime_jp_html'] = format_diff_rich_html(a_jp_raw, [False] * len(a_jp_raw)) if a_jp_raw else '<span style="color:#78909c;">—</span>'
            r['has_diff'] = False
        else:
            a_jp_raw = strip_cc_annotations(r.get('anime_jp') or '').replace('\n', ' ').strip()
            r['anime_jp'] = a_jp_raw or '—'
            m_mask, a_mask = get_diff_masks(m_jp_raw, a_jp_raw)
            r['manga_jp_html'] = format_diff_rich_html(m_jp_raw, m_mask)
            r['anime_jp_html'] = format_diff_rich_html(a_jp_raw, a_mask) if a_jp_raw else '<span style="color:#78909c;">—</span>'
            r['has_diff'] = any(m_mask) or any(a_mask)

    return results


def _clip_poly_pts_to_bbox(poly_pts, bbox, pad_left=0, pad_right=0):
    """قص مضلع الفقاعة داخل حدود مربع فص محدد لإنتاج مضلع مغلق مستقل لكل فص بعد التقسيم."""
    import math
    if not poly_pts or len(poly_pts) < 3 or not bbox or len(bbox) != 4:
        return None, None
    bx, by, bw, bh = [float(v) for v in bbox]
    if bw < 4.0 or bh < 4.0:
        return None, None
    try:
        x1 = int(math.floor(bx)) - int(pad_left)
        y1 = int(math.floor(by))
        x2 = int(math.ceil(bx + bw)) + int(pad_right)
        y2 = int(math.ceil(by + bh))
        w_clip = max(1, x2 - x1)
        h_clip = max(1, y2 - y1)
        ox = x1 - 2
        oy = y1 - 2
        mask = np.zeros((h_clip + 4, w_clip + 4), dtype=np.uint8)
        pts_local = np.round(
            np.asarray(poly_pts, dtype=np.float32).reshape(-1, 2) - np.array([[ox, oy]], dtype=np.float32)
        ).astype(np.int32)
        if len(pts_local) < 3:
            return None, None
        cv2.fillPoly(mask, [pts_local], 255)
        clipped = np.zeros_like(mask)
        clipped[2:2 + h_clip, 2:2 + w_clip] = mask[2:2 + h_clip, 2:2 + w_clip]
        cnts, _ = cv2.findContours(clipped, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not cnts:
            return None, None
        best_cnt = max(cnts, key=cv2.contourArea)
        if cv2.contourArea(best_cnt) < 80 or len(best_cnt) < 4:
            return None, None
        rx, ry, rw, rh = cv2.boundingRect(best_cnt)
        clipped_poly = [[float(p[0][0] + ox), float(p[0][1] + oy)] for p in best_cnt]
        tight_bbox = [int(rx + ox), int(ry + oy), int(rw), int(rh)]
        return clipped_poly, tight_bbox
    except Exception:
        return None, None


def detect_compound_bubble_split(img, bx, by, bw, bh, bubble_shape='oval'):
    """
    كشف وتحديد نقطة فصل الفقاعة المركبة العريضة (فص أيمن + فص أيسر)
    بناءً على الثلمة الذيلية الصاعدة من الحافة السفلية.
    الشروط الصارمة لمنع التقسيم الخاطئ:
    1. ليست صندوقًا مستطيلًا أو مربعًا للراوي (bubble_shape != 'box')
    2. عريضة بشكل ملحوظ مقارنة بارتفاعها (bw >= 1.20 * bh)
    3. ذات حجم كبير كافٍ (bw >= 140 و bh >= 80)
    4. ثلمة ذيلية صاعدة من الأسفل بعمق لا يقل عن 20% من الارتفاع
    5. موقع الثلمة في النطاق الأوسط (30% إلى 70% من العرض)
    6. كفاية الفصين بعد الفصل (عرض كل منهما >= 60px)
    """
    if bubble_shape == 'box':
        return None
    bx_i, by_i, bw_i, bh_i = int(bx), int(by), int(bw), int(bh)
    if bw_i < 1.20 * bh_i or bw_i < 140 or bh_i < 80:
        return None

    h_img, w_img = img.shape[:2]
    y1, y2 = max(0, by_i), min(h_img, by_i + bh_i)
    x1, x2 = max(0, bx_i), min(w_img, bx_i + bw_i)
    roi = img[y1:y2, x1:x2]
    if roi.size == 0:
        return None

    gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY) if len(roi.shape) == 3 else roi
    _, thresh = cv2.threshold(gray, 220, 255, cv2.THRESH_BINARY)
    min_x_range = int(bw_i * 0.30)
    max_x_range = int(bw_i * 0.70)
    bottom_notches = []
    for x in range(min_x_range, max_x_range):
        ys = np.where(thresh[:, x] == 255)[0]
        if len(ys) > 0:
            bot_y = ys[-1]
            notch_depth = bh_i - bot_y
            bottom_notches.append((notch_depth, x))

    if not bottom_notches:
        return None

    bottom_notches.sort(reverse=True)
    best_depth, best_x = bottom_notches[0]
    if best_depth < 0.20 * bh_i:
        return None

    left_w = best_x
    right_w = bw_i - best_x
    if left_w < 60 or right_w < 60:
        return None

    return int(best_x)


def extract_chapter_bubbles_with_cache(
    images_list,
    detect_bubbles_fn,
    analyze_interior_fn,
    classify_shape_fn,
    progress_cb=None,
    is_cancelled_fn=None,
    force_reocr=False
):
    """
    استخراج فقاعات الفصل وترتيبها وفق الإطارات وقراءة النص الياباني (MangaOCR) مع حفظ واسترجاع الكاش تلقائيًا.
    يعيد: (chapter_data, page_meta)
    """
    if not images_list:
        return {}, {}

    first_dir = os.path.dirname(os.path.abspath(images_list[0]))
    cache_path = os.path.join(first_dir, ".cleanmanga_ocr_cache.json")
    raw_cache = {}
    if os.path.exists(cache_path):
        try:
            with open(cache_path, "r", encoding="utf-8") as f:
                raw_cache = json.load(f) or {}
        except Exception:
            raw_cache = {}

    legacy_cache = {}
    chapter_data = {}
    page_meta = {}
    ocr_engine = None
    cache_dirty = False
    total = len(images_list)

    for idx, file_path in enumerate(images_list):
        if is_cancelled_fn and is_cancelled_fn():
            break

        fname = os.path.basename(file_path)
        stem_nums = re.findall(r'\d+', os.path.splitext(fname)[0])
        p_num = int(stem_nums[-1]) if stem_nums else (idx + 1)
        p_key = str(p_num)

        cached_page = raw_cache.get(fname) or raw_cache.get(p_key)
        if (
            not force_reocr
            and isinstance(cached_page, dict)
            and "bubbles" in cached_page
            and "punct_records" in cached_page
            and all("box_rect" in b and "jp_text" in b for b in cached_page["bubbles"])
        ):
            bubbles_list = []
            for b in cached_page["bubbles"]:
                b_copy = dict(b)
                b_copy["file_path"] = file_path
                b_copy["page"] = p_num
                bubbles_list.append(b_copy)
            chapter_data[p_key] = bubbles_list
            page_meta[file_path] = {
                "p_num": p_num,
                "punct_records": cached_page.get("punct_records", []),
            }
            continue

        if progress_cb:
            progress_cb(idx + 1, total, f"جاري قراءة فقاعات الصفحة {fname} بالذكاء الاصطناعي ({idx + 1}/{total})...")

        try:
            with open(file_path, "rb") as f:
                bytes_data = bytearray(f.read())
            img = cv2.imdecode(np.asarray(bytes_data, dtype=np.uint8), cv2.IMREAD_COLOR)
        except Exception:
            img = None

        if img is None:
            chapter_data[p_key] = []
            page_meta[file_path] = {"p_num": p_num, "punct_records": []}
            continue

        h_img, w_img = img.shape[:2]
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

        bubbles_from_mask, needs_bleach = detect_bubbles_fn(img, file_path)
        bubble_records = []
        punct_records = []

        for b in (bubbles_from_mask or []):
            approx, solid, (bx, by, bw, bh) = b
            bx_i, by_i = max(0, int(bx)), max(0, int(by))
            bw_i, bh_i = min(w_img - bx_i, int(bw)), min(h_img - by_i, int(bh))
            if bw_i <= 10 or bh_i <= 10:
                continue

            roi = gray[by_i:by_i+bh_i, bx_i:bx_i+bw_i]
            mask_roi = solid[by_i:by_i+bh_i, bx_i:bx_i+bw_i] if solid is not None else None
            pts = roi[mask_roi > 0] if (mask_roi is not None and mask_roi.shape[:2] == roi.shape[:2]) else roi.reshape(-1)
            is_inverted = bool(len(pts) > 0 and np.mean(pts) < 90)

            poly_pts = [[float(pt[0][0]), float(pt[0][1])] for pt in approx] if approx is not None else []
            bubble_shape = classify_shape_fn(approx=approx, solid=solid, bw=bw_i, bh=bh_i)

            ctype, _, _ = analyze_interior_fn(img, solid, bx_i, by_i, bw_i, bh_i)
            if ctype == 'dots_only':
                continue
            if ctype == 'punctuation_only':
                if needs_bleach and poly_pts:
                    punct_records.append({
                        'poly_pts': poly_pts,
                        'bbox': [bx_i, by_i, bw_i, bh_i],
                        'is_inverted': is_inverted
                    })
                continue

            split_x = detect_compound_bubble_split(img, bx_i, by_i, bw_i, bh_i, bubble_shape=bubble_shape)
            if split_x is not None:
                # تقسيم الفقاعة المركبة إلى فصين مستقلين (أيمن وأيسر) مع قص المضلع لكل فص
                w_r = max(24, bw_i - split_x)
                bx_r = bx_i + split_x
                raw_bbox_r = [bx_r, by_i, w_r, bh_i]
                poly_r, tight_r = _clip_poly_pts_to_bbox(poly_pts, raw_bbox_r, pad_left=1, pad_right=0)
                if tight_r and tight_r[2] >= 20 and tight_r[3] >= 20:
                    bbox_r = [bx_r, int(tight_r[1]), w_r, int(tight_r[3])]
                else:
                    bbox_r = raw_bbox_r
                pad_rw = max(4.0, bbox_r[2] * 0.08)
                pad_rh = max(4.0, bbox_r[3] * 0.08)
                box_rect_r = [
                    float(bbox_r[0] + pad_rw), float(bbox_r[1] + pad_rh),
                    max(24.0, float(bbox_r[2] - 2.0 * pad_rw)), max(24.0, float(bbox_r[3] - 2.0 * pad_rh))
                ]
                bubble_records.append({
                    'bx': bbox_r[0], 'by': bbox_r[1], 'bw': bbox_r[2], 'bh': bbox_r[3],
                    'bbox': bbox_r,
                    'cx': bbox_r[0] + bbox_r[2] / 2.0, 'cy': bbox_r[1] + bbox_r[3] / 2.0,
                    'box_rect': box_rect_r,
                    'is_inverted': is_inverted,
                    'needs_bleach': bool(needs_bleach),
                    'poly_pts': poly_r,
                    'bubble_shape': bubble_shape,
                    '_solid': solid,
                    'is_compound_lobe': True,
                    'lobe_side': 'right'
                })

                w_l = max(24, split_x)
                bx_l = bx_i
                raw_bbox_l = [bx_l, by_i, w_l, bh_i]
                poly_l, tight_l = _clip_poly_pts_to_bbox(poly_pts, raw_bbox_l, pad_left=0, pad_right=1)
                if tight_l and tight_l[2] >= 20 and tight_l[3] >= 20:
                    bbox_l = [bx_l, int(tight_l[1]), w_l, int(tight_l[3])]
                else:
                    bbox_l = raw_bbox_l
                pad_lw = max(4.0, bbox_l[2] * 0.08)
                pad_lh = max(4.0, bbox_l[3] * 0.08)
                box_rect_l = [
                    float(bbox_l[0] + pad_lw), float(bbox_l[1] + pad_lh),
                    max(24.0, float(bbox_l[2] - 2.0 * pad_lw)), max(24.0, float(bbox_l[3] - 2.0 * pad_lh))
                ]
                bubble_records.append({
                    'bx': bbox_l[0], 'by': bbox_l[1], 'bw': bbox_l[2], 'bh': bbox_l[3],
                    'bbox': bbox_l,
                    'cx': bbox_l[0] + bbox_l[2] / 2.0, 'cy': bbox_l[1] + bbox_l[3] / 2.0,
                    'box_rect': box_rect_l,
                    'is_inverted': is_inverted,
                    'needs_bleach': bool(needs_bleach),
                    'poly_pts': poly_l,
                    'bubble_shape': bubble_shape,
                    '_solid': solid,
                    'is_compound_lobe': True,
                    'lobe_side': 'left'
                })
            else:
                cx = bx_i + bw_i / 2.0
                cy = by_i + bh_i / 2.0
                pad_w = max(4.0, bw_i * 0.08)
                pad_h = max(4.0, bh_i * 0.08)
                box_rect = [
                    float(bx_i + pad_w),
                    float(by_i + pad_h),
                    max(24.0, float(bw_i - 2.0 * pad_w)),
                    max(24.0, float(bh_i - 2.0 * pad_h))
                ]

                bubble_records.append({
                    'bx': bx_i, 'by': by_i, 'bw': bw_i, 'bh': bh_i,
                    'bbox': [bx_i, by_i, bw_i, bh_i],
                    'cx': cx, 'cy': cy,
                    'box_rect': box_rect,
                    'is_inverted': is_inverted,
                    'needs_bleach': bool(needs_bleach),
                    'poly_pts': poly_pts,
                    'bubble_shape': bubble_shape,
                    '_solid': solid
                })

        sorted_records = sort_page_bubbles_panel_aware(img, bubble_records)
        legacy_list = legacy_cache.get(p_key, []) if isinstance(legacy_cache, dict) else []

        final_page_bubbles = []
        for b_idx, b_rec in enumerate(sorted_records):
            if is_cancelled_fn and is_cancelled_fn():
                break
            solid_mask = b_rec.pop('_solid', None)
            b_rec['bubble_idx'] = b_idx + 1
            b_rec['file_path'] = file_path
            b_rec['page'] = p_num

            # محاولة استرجاع النص الياباني من الكاش الأولي إن تطابقت الإحداثيات
            matched_jp = None
            bx_i, by_i, bw_i, bh_i = b_rec['bbox']
            for leg in legacy_list:
                lb = leg.get('bbox')
                if lb and len(lb) == 4:
                    if abs(lb[0] - bx_i) <= 8 and abs(lb[1] - by_i) <= 8 and abs(lb[2] - bw_i) <= 8 and abs(lb[3] - bh_i) <= 8:
                        matched_jp = leg.get('jp_text', '')
                        break

            if matched_jp is None:
                if ocr_engine is None:
                    if progress_cb:
                        progress_cb(idx + 1, total, "جارٍ تحميل نموذج قراءة المانغا اليابانية...")
                    ocr_engine = MangaOCROnnx.get_instance()
                if progress_cb:
                    progress_cb(idx + 1, total, f"قراءة فقاعة {b_idx + 1}/{len(sorted_records)} في صفحة {fname}...")
                crop = crop_bubble_interior(img, solid_mask, bx_i, by_i, bw_i, bh_i)
                matched_jp = ocr_engine(crop) if crop is not None else ""

            b_rec['jp_text'] = matched_jp or ""
            final_page_bubbles.append(b_rec)

        chapter_data[p_key] = final_page_bubbles
        page_meta[file_path] = {
            "p_num": p_num,
            "punct_records": punct_records,
        }
        raw_cache[fname] = {
            "p_num": p_num,
            "bubbles": [{k: v for k, v in b.items() if k != "file_path"} for b in final_page_bubbles],
            "punct_records": punct_records,
        }
        cache_dirty = True

    if cache_dirty and not (is_cancelled_fn and is_cancelled_fn()):
        try:
            tmp_cache = cache_path + ".tmp"
            with open(tmp_cache, "w", encoding="utf-8") as f:
                json.dump(raw_cache, f, ensure_ascii=False, indent=2)
            os.replace(tmp_cache, cache_path)
        except Exception as e:
            print(f"Warning: could not write OCR cache {cache_path}: {e}")

    return chapter_data, page_meta

