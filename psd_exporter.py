# -*- coding: utf-8 -*-
"""
المُطَرِّس بلس — مصدّر ملفات فوتوشوب (PSD)
تصدير صفحات المانغا إلى ملفات فوتوشوب (PSD) احترافية بطبقات متعددة:
- طبقة الخلفية الأصلية (Manga Original Background).
- طبقة التبييض والترميم الذكي المستقلة (Bleach & Inpaint Layer).
- طبقات نصوص حية ومستقلة لكل فقاعة (Text Bubble Layers) بإحداثياتها الدقيقة وأسمائها العربية.
- ضغط RLE فائق السرعة وخفة في حجم الملفات دون أي فقدان للجودة.
"""

import os
import sys
import numpy as np
from PIL import Image

import packbits
import pytoshop
import pytoshop.codecs
pytoshop.codecs.packbits = packbits
from pytoshop import layers, tagged_block, enums, core, image_data, util as _psd_util

from qt_runtime import USE_QT6

if USE_QT6:
    from PySide6.QtGui import (
        QImage, QPixmap, QPainter, QTextDocument, QTextCursor, QFont,
        QColor, QPen, QBrush, QTextBlockFormat, QTextCharFormat, QTextOption
    )
else:
    from PyQt5.QtGui import (
        QImage, QPixmap, QPainter, QTextDocument, QTextCursor, QFont,
        QColor, QPen, QBrush, QTextBlockFormat, QTextCharFormat, QTextOption
    )
if USE_QT6:
    from PySide6.QtCore import Qt, QRectF
else:
    from PyQt5.QtCore import Qt, QRectF


def _get_cleaner_module():
    """الحصول على وحدة cleaner المحمّلة مسبقًا دون إعادة استيراد 26 ألف سطر."""
    mod = sys.modules.get("cleaner")
    if mod is not None and hasattr(mod, "_apply_text_dict_to_document"):
        return mod
    main_mod = sys.modules.get("__main__")
    if main_mod is not None and hasattr(main_mod, "_apply_text_dict_to_document"):
        return main_mod
    try:
        import cleaner as _cl
        return _cl
    except Exception:
        return None


def _sanitize_psd_layer_name(name):
    """إزالة المحارف خارج نطاق BMP (مثل الإيموجي) لمنع تلف كتلة UTF-16BE داخل pytoshop."""
    s = "".join(ch for ch in str(name or "Layer") if ord(ch) <= 0xFFFF).strip()
    return s or "Layer"


def _ascii_fallback_layer_name(name):
    ascii_only = "".join(ch if (32 <= ord(ch) < 127) else "_" for ch in str(name or "Layer"))
    ascii_only = ascii_only.strip() or "Layer"
    return ascii_only[:31]


def _qimage_to_straight_rgba_np(qimg):
    """تحويل QImage إلى مصفوفة NumPy RGBA غير مضروبة مسبقًا (Straight Alpha) مع احترام bytesPerLine."""
    h = qimg.height()
    w = qimg.width()
    straight = qimg if qimg.format() == QImage.Format_ARGB32 else qimg.convertToFormat(QImage.Format_ARGB32)
    bpl = straight.bytesPerLine()
    ptr = straight.constBits()
    if not USE_QT6:
        ptr.setsize(h * bpl)
    raw = np.frombuffer(ptr, dtype=np.uint8).reshape((h, bpl))
    bgra = raw[:, :w * 4].reshape((h, w, 4))
    rgba = np.empty((h, w, 4), dtype=np.uint8)
    rgba[:, :, 0] = bgra[:, :, 2]  # R
    rgba[:, :, 1] = bgra[:, :, 1]  # G
    rgba[:, :, 2] = bgra[:, :, 0]  # B
    rgba[:, :, 3] = bgra[:, :, 3]  # A
    return rgba


def _normalize_stroke_pos(pos):
    p = str(pos or "outside").strip().lower()
    if p in ("outside", "خارجي", "خارج", "out"):
        return "outside"
    if p in ("inside", "داخلي", "داخل", "in"):
        return "inside"
    return "center"


def _draw_text_doc(painter, doc, stroke_w, stroke_col, stroke_pos):
    """رسم مستند النص مع التحديد (Stroke) بدقة تامة"""
    if stroke_w > 0 and stroke_pos != "center":
        old_pen = painter.pen()
        painter.setPen(QPen(stroke_col, stroke_w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        b = doc.firstBlock()
        while b.isValid():
            bl = b.layout()
            if bl:
                b_pos = bl.position()
                for i in range(bl.lineCount()):
                    line = bl.lineAt(i)
                    line_txt = b.text()[line.textStart():line.textStart() + line.textLength()]
                    if line_txt:
                        lp = b_pos + line.position()
                        f = b.charFormat().font()
                        painter.setFont(f)
                        painter.drawText(lp.x(), lp.y() + line.ascent(), line_txt)
            b = b.next()
        painter.setPen(old_pen)

    doc.drawContents(painter)


def render_single_text_to_rgba(t, w_canvas, h_canvas):
    """
    رسم فقاعة نصية واحدة على سطح شفاف بحجم الصفحة الكامل،
    واستخراج البكسلات والمربع المحيط بدقة.
    يعيد: (cropped_rgba_array, top, bottom, left, right) أو None إذا كان فارغًا.
    """
    raw_txt = str(t.get("text", "")).strip()
    if not raw_txt:
        return None

    qimg = QImage(w_canvas, h_canvas, QImage.Format_ARGB32_Premultiplied)
    qimg.fill(Qt.transparent)

    painter = QPainter(qimg)
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setRenderHint(QPainter.TextAntialiasing, True)

    font_fam = t.get("font_family", "Bahij Nassim")
    font_px = max(6, int(t.get("font_pixel_size", 16)))
    font = QFont(font_fam)
    font.setPixelSize(font_px)
    font.setBold(bool(t.get("bold", True)))
    font.setItalic(bool(t.get("italic", False)))
    font.setLetterSpacing(QFont.AbsoluteSpacing, float(t.get("letter_spacing", 0)))
    font.setStretch(int(t.get("stretch", 100)))

    doc = QTextDocument()
    doc.setDocumentMargin(2)
    t_w = max(20.0, float(t.get("width", 150.0)))
    doc.setTextWidth(t_w)

    stroke_w = float(t.get("stroke_width", 0) or 0)
    stroke_col = t.get("stroke_color", QColor(255, 255, 255))
    if not isinstance(stroke_col, QColor) or not stroke_col.isValid():
        stroke_col = QColor(str(stroke_col)) if stroke_col else QColor(255, 255, 255)
        if not stroke_col.isValid():
            stroke_col = QColor(255, 255, 255)
    stroke_pos = _normalize_stroke_pos(t.get("stroke_position", "outside"))

    stroke_doc = None
    stroke2_doc = None
    stroke2_w = float(t.get("stroke2_width", 0) or 0)
    stroke2_col = t.get("stroke2_color", QColor(0, 0, 0))
    if not isinstance(stroke2_col, QColor) or not stroke2_col.isValid():
        stroke2_col = QColor(str(stroke2_col)) if stroke2_col else QColor(0, 0, 0)
        if not stroke2_col.isValid():
            stroke2_col = QColor(0, 0, 0)
    fill_grad = t.get("fill_gradient")
    draw_fn = None
    cleaner_mod = _get_cleaner_module()
    if cleaner_mod is not None:
        try:
            clean_txt = cleaner_mod._strip_invisible_dir_marks(cleaner_mod.clean_manga_arabic_text(raw_txt))
            resolved_spans = cleaner_mod._apply_text_dict_to_document(doc, t, clean_txt)
            align_norm = cleaner_mod._normalize_rtl_alignment(t.get("alignment", Qt.AlignCenter))
            if align_norm == Qt.AlignJustify and hasattr(cleaner_mod, "_apply_arabic_justify_layout"):
                cleaner_mod._apply_arabic_justify_layout(doc, float(t.get("width", t_w)))
            stroke_doc = cleaner_mod._prepare_stroke_outline_doc(
                doc, stroke_w, stroke_col, stroke_pos, resolved_spans=resolved_spans
            )
            if hasattr(cleaner_mod, "_prepare_secondary_stroke_doc"):
                stroke2_doc = cleaner_mod._prepare_secondary_stroke_doc(
                    doc, stroke_w if stroke_pos != "inside" else 0.0, stroke2_w, stroke2_col
                )
            draw_fn = cleaner_mod._draw_text_document_with_stroke
        except Exception:
            draw_fn = None
    if draw_fn is None:
        doc.setDefaultFont(font)
        align_val = Qt.Alignment(int(t.get("alignment", Qt.AlignCenter)))
        if (align_val & Qt.AlignRight) or (align_val & Qt.AlignLeft):
            align_val = align_val | Qt.AlignAbsolute
        opt = QTextOption()
        opt.setAlignment(align_val)
        opt.setWrapMode(QTextOption.WordWrap)
        if cleaner_mod is not None and hasattr(cleaner_mod, "_detect_text_direction"):
            fb_dir = cleaner_mod._detect_text_direction(raw_txt)
        else:
            import re as _re
            _has_ar = bool(_re.search(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]", raw_txt))
            _has_for = bool(_re.search(r"[A-Za-z\u00C0-\u024F\u0370-\u052F\u3040-\u30FF\u31F0-\u31FF\u3400-\u4DBF\u4E00-\u9FFF\uAC00-\uD7AF\uFF66-\uFF9F]", raw_txt))
            fb_dir = Qt.LeftToRight if (_has_for and not _has_ar) else Qt.RightToLeft
        opt.setTextDirection(fb_dir)
        doc.setDefaultTextOption(opt)

        doc.setPlainText(raw_txt)
        cursor = QTextCursor(doc)
        cursor.select(QTextCursor.Document)

        bfmt = QTextBlockFormat()
        bfmt.setAlignment(align_val)
        bfmt.setLayoutDirection(fb_dir)
        bfmt.setLineHeight(t.get("line_spacing", 75), QTextBlockFormat.LineHeightTypes.ProportionalHeight.value if USE_QT6 else QTextBlockFormat.ProportionalHeight)
        cursor.setBlockFormat(bfmt)

        text_col = t.get("color", QColor(0, 0, 0))
        if not isinstance(text_col, QColor) or not text_col.isValid():
            text_col = QColor(0, 0, 0)
        cfmt = QTextCharFormat()
        cfmt.setFont(font)
        cfmt.setForeground(text_col)
        if stroke_w > 0 and stroke_pos == "center":
            cfmt.setTextOutline(QPen(stroke_col, stroke_w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        else:
            cfmt.setTextOutline(QPen(Qt.NoPen))
        cursor.setCharFormat(cfmt)

    # حساب مركز النص مع مراعاة التمدد الرأسي والدوران ومطابقة MangaTextItem.apply_formatting()
    painter.save()
    _ = doc.size()
    t_w = float(t.get("width", t_w))
    b = doc.firstBlock()
    min_top, max_bottom = 99999.0, 0.0
    has_lines = False
    while b.isValid():
        bl = b.layout()
        if bl is not None:
            b_pos = bl.position()
            for i in range(bl.lineCount()):
                line = bl.lineAt(i)
                min_top = min(min_top, b_pos.y() + line.y())
                max_bottom = max(max_bottom, b_pos.y() + line.rect().bottom())
                has_lines = True
        b = b.next()
    if not has_lines:
        min_top, max_bottom = 0.0, doc.size().height()
    y_center = (min_top + max_bottom) / 2.0
    cx = t_w / 2.0
    cy = y_center

    tx = (float(t["center_x"]) - t_w / 2.0) if ("center_x" in t and "width" in t) else float(t.get("x", 0.0))
    ty = (float(t["center_y"]) - y_center) if ("center_y" in t) else float(t.get("y", 0.0))

    if cleaner_mod is not None and hasattr(cleaner_mod, "_build_text_clip_path"):
        clip_path = cleaner_mod._build_text_clip_path(t, QRectF(0.0, 0.0, float(w_canvas), float(h_canvas)))
        if clip_path is not None:
            painter.setClipPath(clip_path, Qt.IntersectClip)

    if cleaner_mod is not None and hasattr(cleaner_mod, "_build_text_item_transform"):
        t_mat = cleaner_mod._build_text_item_transform(t, t_w, min_top, max_bottom)
        painter.translate(tx, ty)
        painter.setTransform(t_mat, True)
    else:
        painter.translate(tx + cx, ty + cy)
        rot = float(t.get("rotation", 0))
        if rot != 0:
            painter.rotate(rot)
        v_stretch = max(50, min(250, int(t.get("v_stretch", 100)))) / 100.0
        if v_stretch != 1.0:
            painter.scale(1.0, v_stretch)
        painter.translate(-cx, -cy)

    if draw_fn is not None:
        draw_fn(
            painter, doc, stroke_w, stroke_col, stroke_pos,
            vvb=(min_top, max_bottom), stroke_doc=stroke_doc, warp=t.get("warp"),
            stroke2_w=stroke2_w, stroke2_col=stroke2_col, stroke2_doc=stroke2_doc,
            fill_gradient=fill_grad,
        )
    else:
        _draw_text_doc(painter, doc, stroke_w, stroke_col, stroke_pos)
    painter.restore()
    painter.end()

    # استخراج مصفوفة NumPy RGBA غير مضروبة مسبقًا (Straight Alpha) لمنع الهالات الداكنة في فوتوشوب
    rgba = _qimage_to_straight_rgba_np(qimg)

    # حساب المربع المحيط للبيكسلات المرئية
    alpha = rgba[:, :, 3]
    y_idxs, x_idxs = np.where(alpha > 0)
    if len(y_idxs) == 0:
        return None

    top = max(0, int(y_idxs.min()) - 1)
    bottom = min(h_canvas, int(y_idxs.max()) + 2)
    left = max(0, int(x_idxs.min()) - 1)
    right = min(w_canvas, int(x_idxs.max()) + 2)

    cropped = np.ascontiguousarray(rgba[top:bottom, left:right])
    return cropped, top, bottom, left, right


class _NoLayerMask(layers.LayerMask):
    """كتلة قناع فارغة (طول 0 بايت) لمنع pytoshop من كتابة قناع أسود يخفي الطبقة في فوتوشوب."""

    def length(self, header):
        return 0

    def total_length(self, header):
        return 4

    def write(self, fd, header):
        _psd_util.write_value(fd, 'I', 0)


def _create_psd_layer_from_rgba(cropped_rgba, top, bottom, left, right, layer_name):
    """إنشاء LayerRecord متوافق 100% مع فوتوشوب مع دعم كامل للاسم العربي وتطهير المحارف خارج BMP"""
    clean_name = _sanitize_psd_layer_name(layer_name)
    fallback_name = _ascii_fallback_layer_name(clean_name)
    rec = layers.LayerRecord(
        top=top, bottom=bottom, left=left, right=right,
        name=fallback_name,
        channels={
            -1: layers.ChannelImageData(np.ascontiguousarray(cropped_rgba[:, :, 3]), compression=enums.Compression.rle),
            0: layers.ChannelImageData(np.ascontiguousarray(cropped_rgba[:, :, 0]), compression=enums.Compression.rle),
            1: layers.ChannelImageData(np.ascontiguousarray(cropped_rgba[:, :, 1]), compression=enums.Compression.rle),
            2: layers.ChannelImageData(np.ascontiguousarray(cropped_rgba[:, :, 2]), compression=enums.Compression.rle),
        },
        blocks=[tagged_block.UnicodeLayerName(name=clean_name)]
    )
    rec._mask = _NoLayerMask()
    return rec


def _render_watermark_layer_rgba(wm, w_canvas, h_canvas):
    wm_path = wm.get("path") if isinstance(wm, dict) else None
    if not wm_path or not os.path.exists(wm_path):
        return None
    wm_pix = QPixmap(wm_path)
    if wm_pix.isNull():
        return None
    qimg = QImage(w_canvas, h_canvas, QImage.Format_ARGB32_Premultiplied)
    qimg.fill(Qt.transparent)
    p = QPainter(qimg)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setRenderHint(QPainter.SmoothPixmapTransform, True)
    try:
        from cleaner import draw_transformed_watermark_on_painter
        draw_transformed_watermark_on_painter(p, wm, wm_pix, canvas_rect=QRectF(0.0, 0.0, float(w_canvas), float(h_canvas)))
    except Exception:
        p.setOpacity(float(wm.get("opacity", 1.0)))
        target_rect = QRectF(float(wm.get("x", 0.0)), float(wm.get("y", 0.0)), float(wm.get("w", wm_pix.width())), float(wm.get("h", wm_pix.height())))
        p.drawPixmap(target_rect, wm_pix, QRectF(wm_pix.rect()))
    p.end()

    rgba = _qimage_to_straight_rgba_np(qimg)
    y_idxs, x_idxs = np.where(rgba[:, :, 3] > 0)
    if len(y_idxs) == 0:
        return None
    top = max(0, int(y_idxs.min()) - 1)
    bottom = min(h_canvas, int(y_idxs.max()) + 2)
    left = max(0, int(x_idxs.min()) - 1)
    right = min(w_canvas, int(x_idxs.max()) + 2)
    return np.ascontiguousarray(rgba[top:bottom, left:right]), top, bottom, left, right


def export_page_to_psd(image_path, texts_list=None, bleach_qimg=None, inpaint_qimg=None,
                       shapes_list=None, watermarks_list=None, output_psd_path=None,
                       modesty_qimg=None, page_levels=None):
    """
    تصدير صفحة مانغا فردية كملف فوتوشوب PSD متعدد الطبقات:
    1. Background (الصورة الأصلية)
    2. Bleach & Inpaint (التبييض والترميم)
    3. كل فقاعة نصية في طبقة منفصلة باسمها ونصها العربي.
    4. طبقات الشعارات (إن وُجدت).
    5. صورة معاينة مدمجة مضغوطة بـ RLE لظهور المصغّرات في النظام وفوتوشوب.
    """
    if not os.path.exists(image_path):
        return False, f"ملف الصورة غير موجود: {image_path}"

    try:
        pil_img = Image.open(image_path).convert("RGBA")
    except Exception as e:
        return False, f"تعذر قراءة صورة الصفحة: {e}"

    w, h = pil_img.size
    bg_np = np.array(pil_img)
    if page_levels:
        try:
            import advanced_tools
            if advanced_tools.is_levels_active(page_levels):
                bgr_raw = bg_np[:, :, [2, 1, 0]].copy()
                bgr_clean = advanced_tools.apply_manga_levels_bgr(bgr_raw, page_levels)
                bg_np = bg_np.copy()
                bg_np[:, :, 0] = bgr_clean[:, :, 2]
                bg_np[:, :, 1] = bgr_clean[:, :, 1]
                bg_np[:, :, 2] = bgr_clean[:, :, 0]
        except Exception:
            pass

    # تجهيز صورة المعاينة المدمجة النهائية (Merged Composite Preview)
    merged_qimg = QImage(bg_np.data, w, h, w * 4, QImage.Format_RGBA8888).copy()
    p_merged = QPainter(merged_qimg)
    p_merged.setRenderHint(QPainter.Antialiasing, True)
    p_merged.setRenderHint(QPainter.SmoothPixmapTransform, True)

    layer_records = []

    # 1. طبقة الخلفية الأصلية
    bg_layer = layers.LayerRecord(
        top=0, bottom=h, left=0, right=w,
        name="Background",
        channels={
            -1: layers.ChannelImageData(np.ascontiguousarray(bg_np[:, :, 3]), compression=enums.Compression.rle),
            0: layers.ChannelImageData(np.ascontiguousarray(bg_np[:, :, 0]), compression=enums.Compression.rle),
            1: layers.ChannelImageData(np.ascontiguousarray(bg_np[:, :, 1]), compression=enums.Compression.rle),
            2: layers.ChannelImageData(np.ascontiguousarray(bg_np[:, :, 2]), compression=enums.Compression.rle),
        },
        blocks=[tagged_block.UnicodeLayerName(name="الخلفية الأصلية")]
    )
    bg_layer._mask = _NoLayerMask()
    layer_records.append(bg_layer)

    # 2. طبقة التبييض والترميم الذكي (إن وُجدت)
    bleach_full = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
    bleach_full.fill(Qt.transparent)
    p_bleach = QPainter(bleach_full)
    has_bleach = False

    if inpaint_qimg is not None and not inpaint_qimg.isNull():
        p_bleach.drawImage(0, 0, inpaint_qimg)
        has_bleach = True
    if bleach_qimg is not None and not bleach_qimg.isNull():
        p_bleach.drawImage(0, 0, bleach_qimg)
        has_bleach = True

    if shapes_list:
        for s in shapes_list:
            col = s.get("color", QColor(255, 255, 255))
            if not isinstance(col, QColor):
                col = QColor(str(col))
            p_bleach.setBrush(QBrush(col))
            p_bleach.setPen(QPen(col, 1))
            poly = s.get("polygon")
            if poly is not None:
                p_bleach.drawPolygon(poly)
                has_bleach = True
    p_bleach.end()

    if has_bleach:
        p_merged.drawImage(0, 0, bleach_full)
        rgba_b = _qimage_to_straight_rgba_np(bleach_full)
        alpha_b = rgba_b[:, :, 3]
        y_b, x_b = np.where(alpha_b > 0)
        if len(y_b) > 0:
            top_b, bot_b = max(0, int(y_b.min())), min(h, int(y_b.max()) + 1)
            lft_b, rgt_b = max(0, int(x_b.min())), min(w, int(x_b.max()) + 1)
            crop_b = np.ascontiguousarray(rgba_b[top_b:bot_b, lft_b:rgt_b])
            b_layer = _create_psd_layer_from_rgba(crop_b, top_b, bot_b, lft_b, rgt_b, "تبييض وترميم")
            layer_records.append(b_layer)

    # 2b. طبقة الستر وتعديل الرسم المستقلة فوق التبييض وتحت النصوص (إن وُجدت)
    if modesty_qimg is not None and not modesty_qimg.isNull():
        rgba_m = _qimage_to_straight_rgba_np(modesty_qimg)
        y_m, x_m = np.where(rgba_m[:, :, 3] > 0)
        if len(y_m) > 0:
            p_merged.drawImage(0, 0, modesty_qimg)
            top_m, bot_m = max(0, int(y_m.min())), min(h, int(y_m.max()) + 1)
            lft_m, rgt_m = max(0, int(x_m.min())), min(w, int(x_m.max()) + 1)
            crop_m = np.ascontiguousarray(rgba_m[top_m:bot_m, lft_m:rgt_m])
            layer_records.append(_create_psd_layer_from_rgba(crop_m, top_m, bot_m, lft_m, rgt_m, "ستر وتعديل الرسم"))

    # 3. طبقات النصوص المستقلة لكل فقاعة
    texts_list = texts_list or []
    for idx, t in enumerate(texts_list):
        res = render_single_text_to_rgba(t, w, h)
        if res is None:
            continue
        crop_txt, top_t, bot_t, lft_t, rgt_t = res
        txt_layer_q = QImage(crop_txt.data, rgt_t - lft_t, bot_t - top_t, (rgt_t - lft_t) * 4, QImage.Format_RGBA8888)
        p_merged.drawImage(lft_t, top_t, txt_layer_q)
        txt_snippet = str(t.get("text", "")).replace("\n", " ").strip()[:24]
        b_code = t.get("bubble_code") or f"B{idx + 1}"
        layer_title = f"{b_code}: {txt_snippet}"
        txt_layer = _create_psd_layer_from_rgba(crop_txt, top_t, bot_t, lft_t, rgt_t, layer_title)
        layer_records.append(txt_layer)

    # 4. طبقات الشعارات (إن وُجدت)
    for wm_idx, wm in enumerate(watermarks_list or []):
        wm_res = _render_watermark_layer_rgba(wm, w, h)
        if wm_res is None:
            continue
        crop_wm, top_w, bot_w, lft_w, rgt_w = wm_res
        wm_layer_q = QImage(crop_wm.data, rgt_w - lft_w, bot_w - top_w, (rgt_w - lft_w) * 4, QImage.Format_RGBA8888)
        p_merged.drawImage(lft_w, top_w, wm_layer_q)
        wm_title = f"شعار {wm_idx + 1}"
        layer_records.append(_create_psd_layer_from_rgba(crop_wm, top_w, bot_w, lft_w, rgt_w, wm_title))

    p_merged.end()

    # إنشاء وكتابة ملف الـ PSD مع صورة معاينة مدمجة مضغوطة بـ RLE
    psd = core.PsdFile(num_channels=3, height=h, width=w, depth=8, color_mode=enums.ColorMode.rgb)
    psd.layer_and_mask_info.layer_info.layer_records = layer_records
    merged_rgb_q = merged_qimg.convertToFormat(QImage.Format_RGB888)
    m_bpl = merged_rgb_q.bytesPerLine()
    m_ptr = merged_rgb_q.constBits()
    if not USE_QT6:
        m_ptr.setsize(h * m_bpl)
    m_raw = np.frombuffer(m_ptr, dtype=np.uint8).reshape((h, m_bpl))
    merged_rgb = m_raw[:, :w * 3].reshape((h, w, 3))
    psd.image_data = image_data.ImageData(
        channels=np.ascontiguousarray(np.transpose(merged_rgb, (2, 0, 1))),
        compression=enums.Compression.rle
    )

    if not output_psd_path:
        base_no_ext = os.path.splitext(image_path)[0]
        output_psd_path = f"{base_no_ext}.psd"

    os.makedirs(os.path.dirname(os.path.abspath(output_psd_path)), exist_ok=True)
    tmp_psd = output_psd_path + ".tmp"
    try:
        with open(tmp_psd, "wb") as f:
            psd.write(f)
        os.replace(tmp_psd, output_psd_path)
        return True, output_psd_path
    except Exception as e:
        if os.path.exists(tmp_psd):
            try:
                os.remove(tmp_psd)
            except OSError:
                pass
        return False, f"فشل تصدير ملف PSD: {e}"


def export_chapter_to_psd(images_list, texts_history=None, bleach_masks=None,
                          inpaint_layers=None, shapes_history=None, watermark_images_history=None,
                          output_dir=None, progress_cb=None, cancel_check=None,
                          modesty_layers=None, page_levels_map=None):
    """
    تصدير كامل صفحات الفصل إلى مجلد PSD منفصل:
    (PSD/01.psd, PSD/02.psd, ...)
    """
    if not images_list:
        return 0, []

    texts_history = texts_history or {}
    bleach_masks = bleach_masks or {}
    inpaint_layers = inpaint_layers or {}
    modesty_layers = modesty_layers or {}
    shapes_history = shapes_history or {}
    watermark_images_history = watermark_images_history or {}

    first_dir = os.path.dirname(os.path.abspath(images_list[0]))
    if not output_dir:
        output_dir = os.path.join(first_dir, "PSD")

    os.makedirs(output_dir, exist_ok=True)

    success_count = 0
    exported_files = []
    total = len(images_list)

    for idx, fpath in enumerate(images_list):
        if cancel_check and cancel_check():
            break
        fname = os.path.basename(fpath)
        stem = os.path.splitext(fname)[0]
        out_psd = os.path.join(output_dir, f"{stem}.psd")

        if progress_cb:
            progress_cb(idx + 1, total, f"تصدير صفحة {fname} إلى فوتوشوب ({idx + 1}/{total})...")

        t_list = texts_history.get(fpath, [])
        bq = bleach_masks.get(fpath)
        iq = inpaint_layers.get(fpath)
        sh = shapes_history.get(fpath, [])
        wms = watermark_images_history.get(fpath, [])

        ok, msg = export_page_to_psd(
            image_path=fpath,
            texts_list=t_list,
            bleach_qimg=bq,
            inpaint_qimg=iq,
            shapes_list=sh,
            watermarks_list=wms,
            output_psd_path=out_psd,
            modesty_qimg=modesty_layers.get(fpath),
            page_levels=(page_levels_map or {}).get(fpath),
        )
        if ok:
            success_count += 1
            exported_files.append(out_psd)
        else:
            print(f"Warning: failed exporting PSD for {fname}: {msg}")

    return success_count, exported_files


if USE_QT6:
    from PySide6.QtWidgets import (
        QDialog, QLayout, QVBoxLayout, QHBoxLayout, QRadioButton,
        QCheckBox, QPushButton, QLabel, QProgressBar, QFileDialog, QMessageBox,
        QLineEdit, QGroupBox
    )
else:
    from PyQt5.QtWidgets import (
        QDialog, QLayout, QVBoxLayout, QHBoxLayout, QRadioButton,
        QCheckBox, QPushButton, QLabel, QProgressBar, QFileDialog, QMessageBox,
        QLineEdit, QGroupBox
    )


class PSDExportDialog(QDialog):
    """نافذة تصدير صفحات المانغا إلى ملفات فوتوشوب PSD بطبقات حرة ومستقلة"""
    def __init__(self, main_window, parent=None):
        super().__init__(parent or main_window, Qt.Dialog | Qt.WindowCloseButtonHint)
        self.main_window = main_window
        self._exporting = False
        self._cancel_requested = False
        self.setLayoutDirection(Qt.RightToLeft)
        self.setWindowTitle("تصدير إلى فوتوشوب (PSD)")
        self.setMinimumWidth(540)
        self.setSizeGripEnabled(False)
        self._setup_ui()

    def _setup_ui(self):
        self.setStyleSheet("""
            QDialog {
                background-color: #161922;
                color: #eceff1;
                font-family: 'Bahij Nassim', 'Bahij TheSansArabic', sans-serif;
            }
            QGroupBox {
                border: 1px solid #37474f;
                border-radius: 8px;
                margin-top: 10px;
                padding-top: 14px;
                font-weight: bold;
                color: #80d8ff;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top left;
                left: 12px;
                padding: 0 8px;
            }
            QRadioButton, QCheckBox {
                color: #eceff1;
                font-size: 13px;
                spacing: 8px;
            }
            QRadioButton::indicator, QCheckBox::indicator {
                width: 18px;
                height: 18px;
            }
            QLineEdit {
                background-color: #202431;
                color: #ffffff;
                border: 1px solid #455a64;
                border-radius: 6px;
                padding: 6px 10px;
                font-size: 12px;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setSizeConstraint(QLayout.SetFixedSize)
        layout.setSpacing(12)
        layout.setContentsMargins(16, 16, 16, 16)

        # 1. نطاق التصدير
        scope_group = QGroupBox("نطاق التصدير:")
        scope_group.setMinimumWidth(500)
        scope_layout = QVBoxLayout(scope_group)
        scope_layout.setSpacing(8)

        cur_fname = ""
        if 0 <= self.main_window.current_index < len(self.main_window.images_list):
            cur_fname = os.path.basename(self.main_window.images_list[self.main_window.current_index])

        self.radio_current = QRadioButton(f"الصفحة المعروضة حاليًا فقط ({cur_fname or 'الصفحة الحالية'})")
        self.radio_current.setChecked(True)

        tot_pages = len(self.main_window.images_list)
        self.radio_all = QRadioButton(f"كامل صفحات الفصل ({tot_pages} صفحة إلى مجلد PSD/)")

        scope_layout.addWidget(self.radio_current)
        scope_layout.addWidget(self.radio_all)
        layout.addWidget(scope_group)

        # 2. مسار مجلد التصدير
        path_group = QGroupBox("مجلد الحفظ:")
        path_layout = QHBoxLayout(path_group)
        path_layout.setSpacing(8)

        first_dir = os.path.dirname(os.path.abspath(self.main_window.images_list[0])) if self.main_window.images_list else ""
        default_out = os.path.join(first_dir, "PSD") if first_dir else ""

        self.path_edit = QLineEdit(default_out)
        btn_browse = QPushButton("استعراض...")
        btn_browse.setFixedHeight(32)
        btn_browse.setStyleSheet("""
            QPushButton {
                background-color: #37474f;
                color: #ffffff;
                border-radius: 5px;
                padding: 0 14px;
                font-weight: bold;
            }
            QPushButton:hover { background-color: #455a64; }
        """)
        btn_browse.clicked.connect(self._browse_dir)

        path_layout.addWidget(self.path_edit, 1)
        path_layout.addWidget(btn_browse)
        layout.addWidget(path_group)

        # 3. خيارات إضافية
        self.chk_open_folder = QCheckBox("فتح مجلد الملفات بعد اكتمال التصدير")
        self.chk_open_folder.setChecked(True)
        layout.addWidget(self.chk_open_folder)

        # 4. شريط التقدم
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.progress_bar.setFixedHeight(22)
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                background-color: #1a1d27;
                border: 1px solid #37474f;
                border-radius: 6px;
                text-align: center;
                color: white;
                font-weight: bold;
            }
            QProgressBar::chunk {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #aa00ff, stop:1 #ea80fc);
                border-radius: 5px;
            }
        """)
        layout.addWidget(self.progress_bar)

        self.status_lbl = QLabel("")
        self.status_lbl.setStyleSheet("color: #b0bec5; font-size: 12px;")
        layout.addWidget(self.status_lbl)

        # 5. أزرار التحكم
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)

        self.btn_export = QPushButton("تصدير PSD")
        try:
            if USE_QT6:
                from PySide6.QtCore import QSize
            else:
                from PyQt5.QtCore import QSize
            from ui_theme import svg_icon
            self.btn_export.setIcon(svg_icon("layers", "#ffffff", 15))
            self.btn_export.setIconSize(QSize(15, 15))
        except Exception:
            pass
        self.btn_export.setFixedHeight(40)
        self.btn_export.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #6a1b9a, stop:1 #8e24aa);
                color: #ffffff;
                font-size: 14px;
                font-weight: bold;
                border-radius: 6px;
                border: 1px solid #ba68c8;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #7b1fa2, stop:1 #9c27b0);
            }
            QPushButton:disabled {
                background-color: #37474f;
                color: #78909c;
                border-color: #455a64;
            }
        """)
        self.btn_export.clicked.connect(self._run_export)

        btn_cancel = QPushButton("إلغاء")
        btn_cancel.setFixedHeight(40)
        btn_cancel.setFixedWidth(80)
        btn_cancel.setStyleSheet("""
            QPushButton {
                background-color: #263238;
                color: #b0bec5;
                font-size: 13px;
                border-radius: 6px;
            }
            QPushButton:hover { background-color: #37474f; color: white; }
        """)
        btn_cancel.clicked.connect(self._on_cancel)

        btn_row.addWidget(self.btn_export, 1)
        btn_row.addWidget(btn_cancel)
        layout.addLayout(btn_row)
        try:
            from ui_theme import install_rtl_button_icon_fix
            install_rtl_button_icon_fix(self)
        except Exception:
            pass

        if USE_QT6:
            from quick_forms import Form
            self.quick_form = Form(self, [
                ("الصفحات والطبقات", None), ("", "radio_current"), ("", "radio_all"),
                ("مجلد التصدير", None), ("المسار", "path_edit"), ("", btn_browse),
                ("", "chk_open_folder"), ("", "progress_bar"), ("", "status_lbl"),
            ], [("تصدير PSD", "layers", self.btn_export), ("إلغاء", "close", btn_cancel)], (570, 490))

    def _on_cancel(self):
        if self._exporting:
            self._cancel_requested = True
            self.status_lbl.setText("جارٍ إيقاف التصدير بعد الصفحة الحالية...")
        else:
            self.reject()

    def _sync_live_scene_items(self, fpath):
        """مزامنة مواضع ونصوص العناصر الحية في اللوحة قبل تصدير PSD."""
        scene = getattr(self.main_window, 'scene', None)
        if scene is None:
            return
        for s in self.main_window.shapes_history.get(fpath, []):
            s_item = s.get("item")
            if s_item is not None:
                try:
                    if s_item.scene() == scene:
                        s["polygon"] = s_item.mapToScene(s_item.polygon())
                except (RuntimeError, Exception):
                    s["item"] = None
        for t in self.main_window.texts_history.get(fpath, []):
            t_item = t.get("item")
            if t_item is not None:
                try:
                    if t_item.scene() == scene:
                        t["x"] = t_item.pos().x()
                        t["y"] = t_item.pos().y()
                        t["text"] = t_item.toPlainText()
                        if hasattr(t_item, 'data_dict'):
                            w_t = float(t_item.data_dict.get("width", t.get("width", 150.0)))
                            t["width"] = w_t
                            t["v_stretch"] = t_item.data_dict.get("v_stretch", 100)
                            if hasattr(t_item, 'visual_vertical_bounds'):
                                mt, mb = t_item.visual_vertical_bounds()
                                t["center_x"] = t["x"] + w_t / 2.0
                                t["center_y"] = t["y"] + (mt + mb) / 2.0
                except (RuntimeError, Exception):
                    t["item"] = None
        for wm in getattr(self.main_window, 'watermark_images_history', {}).get(fpath, []):
            wm_item = wm.get("item")
            if wm_item is not None:
                try:
                    if wm_item.scene() == scene:
                        wm["x"] = wm_item.pos().x()
                        wm["y"] = wm_item.pos().y()
                except (RuntimeError, Exception):
                    wm["item"] = None

    def _browse_dir(self):
        start_dir = self.path_edit.text().strip() or ""
        try:
            from ui_theme import get_last_dialog_dir, remember_dialog_dir, pick_directory
            start_dir = get_last_dialog_dir("export", start_dir)
            d = pick_directory(self, "اختر مجلد حفظ ملفات PSD", start_dir)
        except Exception:
            remember_dialog_dir = None
            d = QFileDialog.getExistingDirectory(self, "اختر مجلد حفظ ملفات PSD", start_dir)
        if d:
            if remember_dialog_dir is not None:
                remember_dialog_dir("export", d)
            self.path_edit.setText(d)

    def _run_export(self):
        out_dir = self.path_edit.text().strip()
        if not out_dir:
            QMessageBox.warning(self, "تنبيه", "يرجى تحديد مجلد الحفظ.")
            return

        os.makedirs(out_dir, exist_ok=True)
        self.btn_export.setEnabled(False)
        self._exporting = True
        self._cancel_requested = False

        if self.radio_current.isChecked():
            if not (0 <= self.main_window.current_index < len(self.main_window.images_list)):
                QMessageBox.warning(self, "تنبيه", "لا توجد صفحة معروضة حاليًا.")
                self.btn_export.setEnabled(True)
                self._exporting = False
                return

            fpath = self.main_window.images_list[self.main_window.current_index]
            self._sync_live_scene_items(fpath)
            fname = os.path.basename(fpath)
            stem = os.path.splitext(fname)[0]
            out_psd = os.path.join(out_dir, f"{stem}.psd")

            self.status_lbl.setText("جارٍ توليد طبقات الفوتوشوب...")
            if USE_QT6:
                from PySide6.QtWidgets import QApplication
            else:
                from PyQt5.QtWidgets import QApplication
            QApplication.processEvents()

            t_list = self.main_window.texts_history.get(fpath, [])
            bq = self.main_window.bleach_masks.get(fpath)
            iq = self.main_window.inpaint_layers.get(fpath)
            sh = self.main_window.shapes_history.get(fpath, [])
            wms = getattr(self.main_window, 'watermark_images_history', {}).get(fpath, [])

            ok, res = export_page_to_psd(
                image_path=fpath,
                texts_list=t_list,
                bleach_qimg=bq,
                inpaint_qimg=iq,
                shapes_list=sh,
                watermarks_list=wms,
                output_psd_path=out_psd,
                modesty_qimg=getattr(self.main_window, 'modesty_layers', {}).get(fpath),
                page_levels=getattr(self.main_window, 'page_levels_map', {}).get(fpath),
            )
            self._exporting = False

            if ok:
                self.status_lbl.setText(f"✓ صُدّر {stem}.psd بنجاح.")
                QMessageBox.information(self, "نجاح التصدير", f"صُدّر ملف الفوتوشوب بنجاح:\n{out_psd}")
                if self.chk_open_folder.isChecked():
                    if USE_QT6:
                        from PySide6.QtCore import QTimer
                    else:
                        from PyQt5.QtCore import QTimer
                    QTimer.singleShot(150, lambda d=out_dir: self._open_in_file_manager(d))
                self.accept()
            else:
                self.btn_export.setEnabled(True)
                self.status_lbl.setText("فشل التصدير.")
                QMessageBox.critical(self, "خطأ", res)

        else:
            total = len(self.main_window.images_list)
            self.progress_bar.setVisible(True)
            self.progress_bar.setRange(0, total)
            self.progress_bar.setValue(0)
            if 0 <= self.main_window.current_index < len(self.main_window.images_list):
                self._sync_live_scene_items(self.main_window.images_list[self.main_window.current_index])

            def update_prg(cur, tot, msg):
                self.progress_bar.setValue(cur)
                self.status_lbl.setText(msg)
                if USE_QT6:
                    from PySide6.QtWidgets import QApplication
                else:
                    from PyQt5.QtWidgets import QApplication
                QApplication.processEvents()

            succ, files = export_chapter_to_psd(
                images_list=self.main_window.images_list,
                texts_history=self.main_window.texts_history,
                bleach_masks=self.main_window.bleach_masks,
                inpaint_layers=self.main_window.inpaint_layers,
                shapes_history=self.main_window.shapes_history,
                watermark_images_history=getattr(self.main_window, 'watermark_images_history', {}),
                output_dir=out_dir,
                progress_cb=update_prg,
                cancel_check=lambda: self._cancel_requested,
                modesty_layers=getattr(self.main_window, 'modesty_layers', {}),
                page_levels_map=getattr(self.main_window, 'page_levels_map', {}),
            )
            self._exporting = False
            self.btn_export.setEnabled(True)

            if self._cancel_requested:
                self.status_lbl.setText(f"أُوقف التصدير عند {succ}/{total} صفحة PSD.")
                return

            self.status_lbl.setText(f"صُدّرت {succ}/{total} صفحة PSD بنجاح.")
            QMessageBox.information(
                self, "نجاح التصدير",
                f"صُدّر {succ} ملف فوتوشوب (PSD) بنجاح إلى:\n{out_dir}\n\nيمكنك الآن فتحها والتعديل المباشر على طبقاتها بالفوتوشوب."
            )
            if self.chk_open_folder.isChecked():
                if USE_QT6:
                    from PySide6.QtCore import QTimer
                else:
                    from PyQt5.QtCore import QTimer
                QTimer.singleShot(150, lambda d=out_dir: self._open_in_file_manager(d))
            self.accept()

    def _open_in_file_manager(self, folder_path):
        try:
            from ui_theme import open_folder_in_file_manager
            open_folder_in_file_manager(folder_path)
        except Exception:
            pass
