# -*- coding: utf-8 -*-
"""
Universal Script Parser for CleanManga (مِداد)
محلل ومستورد شامل لنصوص ترجمة المانغا بجميع الصيغ:
1. الملفات النصية (.txt / .md): يدعم مختلف ترويسات الصفحات (صفحة 1، ص 1، Page 1، [1]، #1، إلخ) وأسماء المتحدثين وترقيم الفقاعات.
2. ملفات ترجمة إيجيساب (.ass): استخراج النصوص والأنماط (Styles) والخطوط وترويس التوقيت والتعليقات.
3. ملفات ترجمة ساب ريب (.srt): معالجة الكتل الزمنية وإزالة وسوم التنسيق.
4. مشاريع أدوبي إنديزاين (.idml): استخراج دقيق للصفحات والخطوط والأحجام والإحداثيات الهندسية.
5. النصوص المباشرة من الحافظة (Clipboard / Pasted Text).
"""

import os
import re


class UniversalScriptParser:
    """محلل نصوص الترجمة الشامل لكافة الصيغ"""

    PAGE_HEADER_PATTERNS = [
        # صفحة 1، صفحة: 1، الصفحة 1، ص 1، ص:1، صـ 1
        re.compile(r'^\s*(?:صفحة|الصفحة|صـ?)\s*[:#-]?\s*(\d+)', re.IGNORECASE),
        # Page 1, Page: 1, P1, p.1, P. 1
        re.compile(r'^\s*Page\s*[:#-]?\s*(\d+)', re.IGNORECASE),
        re.compile(r'^\s*P(?:age)?\.?\s*[:#-]?\s*(\d+)', re.IGNORECASE),
        # [Page 1], [1], (Page 1), (1)
        re.compile(r'^\s*\[\s*(?:Page|صفحة|ص)?\s*(\d+)\s*\]', re.IGNORECASE),
        re.compile(r'^\s*\(\s*(?:Page|صفحة|ص)\s*(\d+)\s*\)', re.IGNORECASE),
        # --- Page 1 ---, === 1 ===, # 1, ## صفحة 1
        re.compile(r'^\s*[-=_]{2,}\s*(?:Page|صفحة|ص)?\s*(\d+)\s*[-=_]{2,}', re.IGNORECASE),
        re.compile(r'^\s*#+\s*(?:صفحة|Page|ص)?\s*(\d+)', re.IGNORECASE),
    ]

    # أنماط ترقيم الفقاعات داخل الصفحة: 1- أو 1. أو 1: أو (1) أو فقاعة 1:
    BUBBLE_PREFIX = re.compile(r'^\s*(?:فقاعة\s*|ف\s*)?(?:\(?(\d+)[\.\)\-:]\s*|\-\s*|\*\s*)(.*)$', re.IGNORECASE)
    SPEAKER_PATTERN = re.compile(r'^\s*([^\s:：]{2,20})\s*[:：]\s*(.*)$')

    def __init__(self, file_path_or_text=""):
        self.raw_source = file_path_or_text
        self.source_type = "empty"
        self.pages = {}  # {page_num: [dialogue_dicts]}
        self.styles = {}
        if file_path_or_text:
            if os.path.exists(file_path_or_text):
                self.load_file(file_path_or_text)
            else:
                self.load_text(file_path_or_text)

    def load_file(self, file_path):
        """تحميل الملف وتحديد نوعه تلقائيًا"""
        self.raw_source = file_path
        ext = os.path.splitext(file_path)[1].lower()

        if ext == '.idml':
            self.source_type = 'idml'
            self._parse_idml(file_path)
        elif ext == '.ass':
            self.source_type = 'ass'
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                self._parse_ass(f.read())
        elif ext == '.srt':
            self.source_type = 'srt'
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                self._parse_srt(f.read())
        else:
            self.source_type = 'txt'
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                self._parse_txt(f.read())

    def load_text(self, text):
        """تحميل نص خام من الحافظة أو نافذة التحرير"""
        self.raw_source = text
        if text.strip().startswith('[Script Info]') or '[Events]' in text:
            self.source_type = 'ass'
            self._parse_ass(text)
        elif re.search(r'\d+\s*\n\d{2}:\d{2}:\d{2},\d{3}\s*-->', text):
            self.source_type = 'srt'
            self._parse_srt(text)
        else:
            self.source_type = 'txt'
            self._parse_txt(text)

    def _match_page_header(self, line):
        """التحقق مما إذا كان السطر يمثل ترويسة صفحة واستخراج رقمها"""
        clean = line.strip()
        if not clean or len(clean) > 50:
            return None
        for pattern in self.PAGE_HEADER_PATTERNS:
            m = pattern.match(clean)
            if m:
                try:
                    return int(m.group(1))
                except ValueError:
                    pass
        return None

    def _classify_dialogue(self, text, speaker=""):
        """تصنيف مبدئي لنوع الحوار لتوجيه اختيار الخط والستايل"""
        clean_txt = text.strip()
        words = clean_txt.split()

        # كروت وبوكسات التعريف
        if any(w in clean_txt for w in ['عامًا', 'عاماً', 'عاما', 'سنة', 'صديقة', 'المفتش', 'التحري', 'طالب', 'المرحلة']) and len(words) <= 12:
            return "card"

        # صراخ وتعجب قوي
        if len(words) <= 3 and ('!' in clean_txt or '؟!' in clean_txt or clean_txt in ['أيش', 'ماذا', 'مستحيل', 'هي']):
            return "exclamation"

        if '!' in clean_txt or any(w in clean_txt for w in ['سأقتلك', 'إياك', 'تغويه', 'إبعادي', 'جذبه', 'فأنصتي', 'توقف']):
            return "shout"

        # حوار عادي
        return "dialogue"

    def _parse_txt(self, text):
        """تحليل ملف نصي بذكاء ودقة عالية يدعم كافة أساليب المترجمين"""
        raw_lines = text.splitlines()

        # تجميع الأسطر حسب الصفحات
        pages_raw = {}
        active_p = 1
        for line in raw_lines:
            p_num = self._match_page_header(line)
            if p_num is not None:
                active_p = p_num
                if active_p not in pages_raw:
                    pages_raw[active_p] = []
                continue
            pages_raw.setdefault(active_p, []).append(line)

        page_dialogues = {}
        for p_num, lines in pages_raw.items():
            dialogues_for_page = []

            # فحص إذا كان هناك ترقيم صريح (1- أو فقاعة 1:)
            has_explicit_numbers = any(self.BUBBLE_PREFIX.match(l.strip()) for l in lines if l.strip())
            
            # فحص وجود أسطر فارغة متكررة تفصل بين الفقاعات
            non_empty_runs = []
            cur_run = []
            for l in lines:
                s = l.strip()
                if s:
                    cur_run.append(s)
                else:
                    if cur_run:
                        non_empty_runs.append(cur_run)
                        cur_run = []
            if cur_run:
                non_empty_runs.append(cur_run)

            # إذا كانت هناك كتل متعددة مفصولة بأسطر فارغة (أكثر من 1 بلوك)
            if has_explicit_numbers:
                cur_text_lines = []
                cur_speaker = ""
                for l in lines:
                    s = l.strip()
                    if not s:
                        continue
                    m_num = self.BUBBLE_PREFIX.match(s)
                    if m_num:
                        if cur_text_lines:
                            txt = "\n".join(cur_text_lines).strip()
                            if txt:
                                dialogues_for_page.append((txt, cur_speaker))
                            cur_text_lines = []
                            cur_speaker = ""
                        body = m_num.group(2).strip()
                        sp_m = self.SPEAKER_PATTERN.match(body)
                        if sp_m:
                            cur_speaker = sp_m.group(1).strip()
                            body = sp_m.group(2).strip()
                        if body:
                            cur_text_lines.append(body)
                    else:
                        cur_text_lines.append(s)
                if cur_text_lines:
                    txt = "\n".join(cur_text_lines).strip()
                    if txt:
                        dialogues_for_page.append((txt, cur_speaker))

            elif len(non_empty_runs) >= 3 and any(len(r) > 1 for r in non_empty_runs):
                # أسلوب الكتل المفصولة بأسطر فارغة (Paragraph blocks)
                for r in non_empty_runs:
                    cur_speaker = ""
                    block_lines = []
                    for s in r:
                        sp_m = self.SPEAKER_PATTERN.match(s)
                        if sp_m and not block_lines:
                            cur_speaker = sp_m.group(1).strip()
                            s = sp_m.group(2).strip()
                        if s:
                            block_lines.append(s)
                    if block_lines:
                        txt = "\n".join(block_lines).strip()
                        if txt:
                            dialogues_for_page.append((txt, cur_speaker))

            else:
                # أسلوب السطر لكل فقاعة (Line-by-line / Speaker tags)
                for l in lines:
                    s = l.strip()
                    if not s:
                        continue
                    sp_m = self.SPEAKER_PATTERN.match(s)
                    sp = ""
                    if sp_m:
                        sp = sp_m.group(1).strip()
                        s = sp_m.group(2).strip()

                    # دمج أسطر بطاقات التعريف التكميلية (مثل "(17 عامًا)" أو "صديقة هيجي...")
                    is_continuation = (
                        dialogues_for_page and
                        ((s.startswith('(') or s.startswith('[')) and ('عام' in s or 'سنة' in s)) or
                        (not sp and dialogues_for_page and any(w in s for w in ['منذ الطفولة', 'المرحلة', 'عامًا']))
                    )

                    if is_continuation:
                        prev_txt, prev_sp = dialogues_for_page[-1]
                        dialogues_for_page[-1] = (prev_txt + "\n" + s, prev_sp)
                    elif s:
                        dialogues_for_page.append((s, sp))

            # تحويل الحوارات إلى كائنات منسقة
            page_items = []
            for txt, speaker in dialogues_for_page:
                style_hint = self._classify_dialogue(txt, speaker)
                page_items.append({
                    'text': txt,
                    'raw_text': txt,
                    'speaker': speaker,
                    'style_hint': style_hint,
                    'font': None,
                    'point_size': None,
                    'rel_center': None
                })
            if page_items:
                page_dialogues[p_num] = page_items

        self.pages = {p: items for p, items in page_dialogues.items() if items}

    def _parse_ass(self, text):
        """تحليل ملف ترجمة Aegisub بصيغة ASS"""
        lines = text.splitlines()
        in_events = False
        in_styles = False
        ass_styles = {}
        events_list = []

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

        for line in lines:
            clean = line.strip()
            if clean.startswith('['):
                in_events = (clean.lower() == '[events]')
                in_styles = (clean.lower() in ('[v4+ styles]', '[v4 styles]'))
                continue

            if in_styles and clean.startswith('Style:'):
                parts = [p.strip() for p in clean[6:].split(',')]
                if len(parts) >= 3:
                    s_name = parts[0]
                    s_font = parts[1]
                    try:
                        s_size = float(parts[2])
                    except ValueError:
                        s_size = 20.0
                    ass_styles[s_name] = {'font': s_font, 'size': s_size}

            elif in_events:
                if clean.startswith('Dialogue:'):
                    # Dialogue: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
                    parts = clean[9:].split(',', 9)
                    if len(parts) >= 10:
                        style_name = parts[3].strip()
                        style_lower = style_name.lower()
                        if any(sk in style_lower for sk in skip_styles) or skip_op_ed_re.search(style_lower):
                            continue
                        effect_val = parts[8].strip()
                        if effect_val and skip_effect_re.search(effect_val):
                            continue
                        speaker = parts[4].strip()
                        raw_dia = parts[9]
                        if vector_tag_re.search(raw_dia) or karaoke_tag_re.search(raw_dia):
                            continue

                        # إزالة وسوم ASS مثل {\an8} و {\b1}
                        clean_dia = re.sub(r'\{[^}]*\}', '', raw_dia)
                        clean_dia = clean_dia.replace(r'\N', '\n').replace(r'\n', '\n').replace(r'\h', ' ').strip()
                        if not clean_dia:
                            continue

                        events_list.append({
                            'text': clean_dia,
                            'speaker': speaker,
                            'style_name': style_name,
                            'style_info': ass_styles.get(style_name, {})
                        })
                elif clean.startswith('Comment:'):
                    # في ASS الكومنت يحتوي على نفس أعمدة الـ Dialogue
                    parts = clean[8:].split(',', 9)
                    comment_text = parts[9].strip() if len(parts) >= 10 else parts[-1].strip()
                    p_num = self._match_page_header(comment_text)
                    if p_num is not None:
                        events_list.append({'page_break': p_num})

        self.styles = ass_styles

        # إصلاح علامات الترقيم البصرية المعكوسة تلقائيًّا في ملفات ASS العربية
        try:
            from subtitle_aligner import _detect_ass_visual_rtl_mode, fix_ass_visual_rtl_arabic_text
            all_txts = [ev['text'] for ev in events_list if 'text' in ev]
            if _detect_ass_visual_rtl_mode(all_txts):
                for ev in events_list:
                    if 'text' in ev:
                        ev['text'] = fix_ass_visual_rtl_arabic_text(ev['text'])
        except Exception:
            pass

        # تجميع الحوارات حسب الصفحات مع إزالة التكرار المتلاصق (مثل \clip)
        current_page = 1
        page_dialogues = {current_page: []}
        for ev in events_list:
            if 'page_break' in ev:
                current_page = ev['page_break']
                if current_page not in page_dialogues:
                    page_dialogues[current_page] = []
                continue

            cur_list = page_dialogues.setdefault(current_page, [])
            if cur_list and cur_list[-1].get('text') == ev['text']:
                continue

            style_info = ev.get('style_info', {})
            font_candidate = style_info.get('font', None)
            pt_size = style_info.get('size', None)
            style_name = ev.get('style_name', '').lower()

            # تحديد نوع الأسلوب
            if any(k in style_name for k in ['shout', 'scream', 'angry', 'action']):
                style_hint = 'shout'
            elif any(k in style_name for k in ['box', 'card', 'name', 'sign']):
                style_hint = 'card'
            elif any(k in style_name for k in ['dark', 'invert', 'narrat', 'title']):
                style_hint = 'inverted'
            else:
                style_hint = self._classify_dialogue(ev['text'], ev['speaker'])

            item = {
                'text': ev['text'],
                'raw_text': ev['text'],
                'speaker': ev['speaker'],
                'style_hint': style_hint,
                'font': font_candidate,
                'point_size': pt_size,
                'rel_center': None
            }
            cur_list.append(item)

        self.pages = {p: items for p, items in page_dialogues.items() if items}

    def _parse_srt(self, text):
        """تحليل ملف ترجمة SubRip بصيغة SRT"""
        blocks = re.split(r'\n\s*\n', text.strip())
        current_page = 1
        page_dialogues = {current_page: []}

        for block in blocks:
            b_lines = [l.strip() for l in block.splitlines() if l.strip()]
            if not b_lines:
                continue

            content_lines = []
            for l in b_lines:
                if re.match(r'^\d+$', l):
                    continue
                if '-->' in l:
                    continue
                content_lines.append(l)

            if not content_lines:
                continue

            p_num = self._match_page_header(content_lines[0])
            if p_num is not None:
                current_page = p_num
                if current_page not in page_dialogues:
                    page_dialogues[current_page] = []
                content_lines = content_lines[1:]

            if not content_lines:
                continue

            raw_txt = "\n".join(content_lines)
            clean_txt = re.sub(r'<[^>]*>', '', raw_txt).strip()
            if not clean_txt:
                continue

            style_hint = self._classify_dialogue(clean_txt)
            item = {
                'text': clean_txt,
                'raw_text': clean_txt,
                'speaker': "",
                'style_hint': style_hint,
                'font': None,
                'point_size': None,
                'rel_center': None
            }
            page_dialogues.setdefault(current_page, []).append(item)

        self.pages = {p: items for p, items in page_dialogues.items() if items}

    def _parse_idml(self, file_path):
        """تحليل مشروع Adobe InDesign IDML بالاعتماد على IDMLDocument"""
        try:
            from idml_importer import IDMLDocument
            doc = IDMLDocument(file_path)
            self.pages = {}
            for page_key, items in doc.pages.items():
                try:
                    p_num = int(page_key)
                except ValueError:
                    p_num = page_key

                page_list = []
                for rec in items:
                    page_list.append({
                        'text': rec.get('text', ''),
                        'raw_text': rec.get('text', ''),
                        'speaker': "",
                        'style_hint': 'idml',
                        'font': rec.get('font', None),
                        'point_size': rec.get('font_size', rec.get('size', None)),
                        'leading': rec.get('leading', rec.get('lead', None)),
                        'hscale': rec.get('hscale', 100.0),
                        'rel_center': rec.get('rel_center', None),
                        'rel_size': rec.get('rel_size', None)
                    })
                if page_list:
                    self.pages[p_num] = page_list
        except Exception as e:
            print("Error parsing IDML in UniversalScriptParser:", e)

    def get_page_dialogues(self, page_num):
        """إرجاع قائمة الحوارات لصفحة معينة مع دعم المفاتيح العددية والنصية"""
        if page_num in self.pages:
            return self.pages[page_num]
        str_p = str(page_num)
        if str_p in self.pages:
            return self.pages[str_p]
        return []

    def get_total_pages(self):
        """إرجاع عدد الصفحات المستوردة"""
        return len(self.pages)

    def get_total_dialogues(self):
        """إرجاع إجمالي عدد الحوارات في كافة الصفحات"""
        return sum(len(items) for items in self.pages.values())
