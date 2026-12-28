# -*- coding: utf-8 -*-
"""
IDML Importer for CleanManga (مِداد)
يقوم بقراءة وتحليل ملفات Adobe InDesign (IDML) واستخراج النصوص، الخطوط، أحجام البونت،
تباعد الأسطر (Leading)، التمدد، والتنسيقات الطباعية بدقة 100% لكل صفحة وفقاعة،
مع استخراج إحداثيات ومراكز الفقاعات الهندسية الحقيقية (Geometric Centers & Bounds)
لمطابقة كل فقاعة في صفحة المانغا بنصها وخطها الأصلي بدقة متناهية.
"""

import os
import zipfile
import xml.etree.ElementTree as ET
import math


class IDMLDocument:
    """محلل ومستخرج بيانات مشروع InDesign بصيغة IDML"""

    def __init__(self, idml_path):
        self.idml_path = idml_path
        self.pages = {}  # {page_name: [bubble_records...]}
        self.ordered_page_names = []
        self.styles = {}
        self.load()

    def load(self):
        if not os.path.exists(self.idml_path) or not zipfile.is_zipfile(self.idml_path):
            return

        import json
        import hashlib
        try:
            stat = os.stat(self.idml_path)
            cache_key = f"v3_{self.idml_path}_{stat.st_size}_{stat.st_mtime}"
            cache_hash = hashlib.md5(cache_key.encode('utf-8')).hexdigest()
            cache_dir = os.path.expanduser("~/.config/CleanManga/idml_cache")
            os.makedirs(cache_dir, exist_ok=True)
            cache_file = os.path.join(cache_dir, f"{cache_hash}.json")
            if os.path.exists(cache_file):
                with open(cache_file, 'r', encoding='utf-8') as f:
                    cached = json.load(f)
                    self.pages = cached.get('pages', {})
                    self.ordered_page_names = cached.get('ordered_page_names', [])
                    self.styles = cached.get('styles', {})
                    return
        except Exception:
            cache_file = None

        with zipfile.ZipFile(self.idml_path, 'r') as z:
            names = z.namelist()

            # 1. استخراج الأنماط والخطوط الافتراضية من Resources/Styles.xml
            if 'Resources/Styles.xml' in names:
                try:
                    s_root = ET.fromstring(z.read('Resources/Styles.xml'))
                    for p in s_root.iter():
                        tag = p.tag.split('}')[-1]
                        if tag in ('ParagraphStyle', 'CharacterStyle'):
                            name = p.attrib.get('Name', '')
                            font = ''
                            for prop in p.iter():
                                if prop.tag.endswith('AppliedFont') and prop.text:
                                    font = prop.text
                            fs = p.attrib.get('FontStyle', '')
                            is_bold = any(b in fs.lower() for b in ('bold', 'black', 'semibold', 'heavy', 'demi')) if fs else False
                            self.styles[f'{tag}/{name}'] = {
                                'font': font,
                                'font_style': fs,
                                'bold': is_bold,
                                'size': p.attrib.get('PointSize', '20'),
                                'lead': p.attrib.get('Leading', ''),
                                'just': p.attrib.get('Justification', 'CenterAlign')
                            }
                except Exception as e:
                    print("Error parsing Styles.xml:", e)

            # 2. قراءة ترتيب الصفحات من designmap.xml
            if 'designmap.xml' in names:
                try:
                    d_root = ET.fromstring(z.read('designmap.xml'))
                    spread_srcs = [elem.attrib.get('src', '') for elem in d_root.iter() if elem.tag.endswith('Spread')]
                except Exception as e:
                    print("Error parsing designmap.xml:", e)
                    spread_srcs = [n for n in names if n.startswith('Spreads/Spread_')]
            else:
                spread_srcs = [n for n in names if n.startswith('Spreads/Spread_')]

            # 3. قراءة كل صفحة ومربعات النصوص التابعة لها مع إحداثياتها الهندسية
            for src in spread_srcs:
                if src not in names or 'MasterSpread' in src:
                    continue
                try:
                    sp_root = ET.fromstring(z.read(src))
                    page_elems = [p for p in sp_root.iter() if p.tag.endswith('Page')]
                    if not page_elems:
                        continue

                    # استخراج إحداثيات وأبعاد الصفحة على لوحة الـ Spread
                    page_elem = page_elems[0]
                    page_name = page_elem.attrib.get('Name', '')
                    if not page_name:
                        continue

                    p_gb = [float(x) for x in page_elem.attrib.get('GeometricBounds', '0 0 1200 764').split()]
                    p_trans = [float(x) for x in page_elem.attrib.get('ItemTransform', '1 0 0 1 0 0').split()]
                    # page top, left, bottom, right
                    page_w = abs(p_gb[3] - p_gb[1]) if len(p_gb) >= 4 else 764.0
                    page_h = abs(p_gb[2] - p_gb[0]) if len(p_gb) >= 4 else 1200.0
                    page_tx = p_trans[4] if len(p_trans) >= 6 else -page_w / 2.0
                    page_ty = p_trans[5] if len(p_trans) >= 6 else -page_h / 2.0

                    linked_img = None
                    for lnk in sp_root.iter():
                        if lnk.tag.endswith('Link'):
                            uri = lnk.attrib.get('LinkResourceURI', '')
                            if uri:
                                linked_img = os.path.basename(uri.replace('%20', ' '))
                                break

                    tfs = [t for t in sp_root.iter() if t.tag.endswith('TextFrame')]
                    page_items = []
                    for tf in tfs:
                        s_id = tf.attrib.get('ParentStory', '')
                        story_file = f'Stories/Story_{s_id}.xml'
                        if story_file not in names:
                            continue

                        st_data = z.read(story_file)
                        st_root = ET.fromstring(st_data)
                        record = self._parse_story(st_root)
                        if record and record['text']:
                            # استخراج إحداثيات إطار النص وزاوية الدوران
                            trans = [float(x) for x in tf.attrib.get('ItemTransform', '1 0 0 1 0 0').split()]
                            rot_deg = 0.0
                            if len(trans) >= 4:
                                rot_deg = round(math.degrees(math.atan2(trans[1], trans[0])), 1)
                            pts = []
                            for p in tf.iter():
                                if p.tag.endswith('PathPointType'):
                                    anch = [float(x) for x in p.attrib.get('Anchor', '0 0').split()]
                                    if len(anch) >= 2 and len(trans) >= 6:
                                        # تحويل إحداثيات نقطة المسار عبر مصفوفة التحويل الأفيني
                                        x_p = trans[0] * anch[0] + trans[2] * anch[1] + trans[4]
                                        y_p = trans[1] * anch[0] + trans[3] * anch[1] + trans[5]
                                        pts.append((x_p, y_p))

                            if pts and page_w > 0 and page_h > 0:
                                min_x = min(pt[0] for pt in pts)
                                max_x = max(pt[0] for pt in pts)
                                min_y = min(pt[1] for pt in pts)
                                max_y = max(pt[1] for pt in pts)
                                cx = (min_x + max_x) / 2.0
                                cy = (min_y + max_y) / 2.0
                                w_box = max_x - min_x
                                h_box = max_y - min_y

                                rel_cx = (cx - page_tx) / page_w
                                rel_cy = (cy - page_ty) / page_h
                                rel_w = w_box / page_w
                                rel_h = h_box / page_h

                                record['rel_center'] = (rel_cx, rel_cy)
                                record['rel_size'] = (rel_w, rel_h)
                            else:
                                record['rel_center'] = (0.5, 0.5)
                                record['rel_size'] = (0.2, 0.1)

                            record['page_size'] = (page_w, page_h)
                            record['linked_image'] = linked_img
                            record['rotation'] = rot_deg
                            page_items.append(record)

                    if page_items:
                        self.pages[page_name] = page_items
                        if page_name not in self.ordered_page_names:
                            self.ordered_page_names.append(page_name)

                except Exception as e:
                    print(f"Error parsing spread {src}:", e)

        if cache_file and self.pages:
            try:
                tmp_cache = cache_file + ".tmp"
                with open(tmp_cache, 'w', encoding='utf-8') as f:
                    json.dump({
                        'pages': self.pages,
                        'ordered_page_names': self.ordered_page_names,
                        'styles': self.styles
                    }, f, ensure_ascii=False)
                os.replace(tmp_cache, cache_file)
            except Exception:
                pass

    def _parse_story(self, st_root):
        full_text_parts = []
        primary_font = None
        sizes = []
        leads = []
        hscales = []
        vscales = []
        tracks = []
        bolds = []
        fill_colors = []
        stroke_weights = []
        alignment = 'CenterAlign'

        for prange in st_root.iter():
            if prange.tag.endswith('ParagraphStyleRange'):
                p_style_name = prange.attrib.get('AppliedParagraphStyle', '')
                p_info = self.styles.get(p_style_name, {})
                p_font = p_info.get('font', 'Bahij Nassim')
                p_size = p_info.get('size', '20')
                p_bold = p_info.get('bold', False)
                p_fs = prange.attrib.get('FontStyle')
                if p_fs:
                    p_bold = any(b in p_fs.lower() for b in ('bold', 'black', 'semibold', 'heavy', 'demi'))
                p_just = prange.attrib.get('Justification', p_info.get('just', 'CenterAlign'))
                alignment = p_just

                for crange in prange.iter():
                    if crange.tag.endswith('CharacterStyleRange'):
                        font = None
                        lead = None
                        for prop in crange.iter():
                            if prop.tag.endswith('AppliedFont') and prop.text:
                                font = prop.text
                            elif prop.tag.endswith('Leading') and prop.text:
                                lead = prop.text

                        if not font:
                            font = p_font
                        if not primary_font and font:
                            primary_font = font

                        c_fs = crange.attrib.get('FontStyle')
                        if c_fs:
                            is_b = any(b in c_fs.lower() for b in ('bold', 'black', 'semibold', 'heavy', 'demi'))
                        else:
                            is_b = p_bold
                        bolds.append(is_b)

                        sz = crange.attrib.get('PointSize', p_size)
                        if sz:
                            try:
                                sizes.append(float(sz))
                            except ValueError:
                                pass

                        if lead:
                            try:
                                leads.append(float(lead))
                            except ValueError:
                                pass

                        hs = crange.attrib.get('HorizontalScale', '100')
                        if hs:
                            try:
                                hscales.append(float(hs))
                            except ValueError:
                                pass

                        vs = crange.attrib.get('VerticalScale', '100')
                        if vs:
                            try:
                                vscales.append(float(vs))
                            except ValueError:
                                pass

                        fc = crange.attrib.get('FillColor', '')
                        if fc:
                            fill_colors.append(fc)

                        sw = crange.attrib.get('StrokeWeight', '')
                        if sw:
                            try:
                                stroke_weights.append(float(sw))
                            except ValueError:
                                pass

                        tr = crange.attrib.get('Tracking', '0')
                        if tr:
                            tracks.append(tr)

                        for child in crange:
                            ctag = child.tag.split('}')[-1]
                            if ctag == 'Content' and child.text:
                                full_text_parts.append(child.text)
                            elif ctag == 'Br':
                                full_text_parts.append('\n')

        text = ''.join(full_text_parts).strip()
        if not text:
            return None

        avg_size = round(sum(sizes) / len(sizes), 1) if sizes else 20.0
        avg_lead = round(sum(leads) / len(leads), 1) if leads else None
        avg_hscale = round(sum(hscales) / len(hscales), 1) if hscales else 100.0
        avg_vscale = round(sum(vscales) / len(vscales), 1) if vscales else 100.0
        avg_stroke = round(sum(stroke_weights) / len(stroke_weights), 1) if stroke_weights else 0.0
        primary_bold = any(bolds) if bolds else True

        return {
            'text': text,
            'font': primary_font or 'Bahij Nassim',
            'font_size': avg_size,
            'bold': primary_bold,
            'leading': avg_lead,
            'hscale': avg_hscale,
            'vscale': avg_vscale,
            'fill_color': fill_colors[0] if fill_colors else 'Color/Black',
            'stroke_weight': avg_stroke,
            'tracking': tracks[0] if tracks else '0',
            'alignment': alignment
        }

    def get_page(self, page_identifier):
        """إرجاع عناصر الصفحة بحسب اسمها أو رقمها أو اسم ملف الصورة"""
        key = str(page_identifier).strip()
        if key in self.pages:
            return self.pages[key]

        # استخراج الأرقام من اسم الملف مثل "13.png" أو "page13"
        import re
        m = re.findall(r'\d+', key)
        if m:
            # تجربة آخر رقم أو أول رقم (مثلًا "185/13.png" يعطي 185 ثم 13)
            for num_candidate in reversed(m):
                num_str = str(int(num_candidate))
                if num_str in self.pages:
                    return self.pages[num_str]

        # محاولة بالترتيب الفهرسي
        try:
            idx = int(key)
            if 0 <= idx < len(self.ordered_page_names):
                p_name = self.ordered_page_names[idx]
                return self.pages.get(p_name, [])
        except ValueError:
            pass

        return []

    def get_page_texts(self, page_identifier):
        """إرجاع قائمة النصوص فقط جاهزة لحافظة التنسيق (script_queue)"""
        items = self.get_page(page_identifier)
        return [it['text'] for it in items]

    def find_closest_item(self, page_identifier, px, py, img_w, img_h, max_dist=180.0):
        """
        البحث عن عنصر الـ IDML الأقرب لنقطة النقر (px, py) في الصورة.
        يعيد (السجل، المؤشر، المسافة بالبكسل).
        """
        items = self.get_page(page_identifier)
        if not items or img_w <= 0 or img_h <= 0:
            return None, -1, float('inf')

        best_item = None
        best_idx = -1
        best_dist = float('inf')

        for idx, it in enumerate(items):
            rel_cx, rel_cy = it.get('rel_center', (0.5, 0.5))
            cx = rel_cx * img_w
            cy = rel_cy * img_h
            d = math.hypot(px - cx, py - cy)
            if d < best_dist:
                best_dist = d
                best_item = it
                best_idx = idx

        if best_dist <= max_dist:
            return best_item, best_idx, best_dist
        return None, -1, best_dist
