# -*- coding: utf-8 -*-
"""
أداة التنسيق الذكي لمنطقة في المُطَرِّس بلس.

تنسيق نصوص حيّة فقط — بلا توليد صور مدمجة، وبلا تبييض أو ترميم، وبلا إرسال قوائم خطوط:
- تحلّل مواضع النصوص وأحجامها الحقيقية لملء الصندوق بدقة (دون سقف الفقاعات الصغير).
- تحسب سُمك الحد الأبيض/المتباين تلقائيًّا بنسبة متوازنة مع حجم الخط.
- تعرض معاينة حيّة فورية للتنسيق فوق الصورة الأصلية مع زر تحسين دائري بالمقارنة مع الأصل.
"""

import math
import os
import sys

import cv2
import numpy as np
from qt_runtime import USE_QT6

if USE_QT6:
    from PySide6.QtCore import Qt, QSize, QThread, Signal as pyqtSignal
else:
    from PyQt5.QtCore import Qt, QSize, QThread, pyqtSignal
if USE_QT6:
    from PySide6.QtGui import (
        QColor,
        QFont,
        QFontMetricsF,
        QImage,
        QPainter,
        QPen,
        QPixmap,
        QTextBlockFormat,
        QTextCharFormat,
        QTextCursor,
        QTextDocument,
        QTextOption,
        QTransform,
    )
else:
    from PyQt5.QtGui import (
        QColor,
        QFont,
        QFontMetricsF,
        QImage,
        QPainter,
        QPen,
        QPixmap,
        QTextBlockFormat,
        QTextCharFormat,
        QTextCursor,
        QTextDocument,
        QTextOption,
        QTransform,
    )
if USE_QT6:
    from PySide6.QtWidgets import (
        QAbstractItemView,
        QApplication,
        QCheckBox,
        QColorDialog,
        QComboBox,
        QDialog,
        QFrame,
        QHBoxLayout,
        QHeaderView,
        QLabel,
        QLineEdit,
        QMessageBox,
        QPlainTextEdit,
        QPushButton,
        QSizePolicy,
        QSplitter,
        QTableWidget,
        QTableWidgetItem,
        QVBoxLayout,
        QWidget,
    )
else:
    from PyQt5.QtWidgets import (
        QAbstractItemView,
        QApplication,
        QCheckBox,
        QColorDialog,
        QComboBox,
        QDialog,
        QFrame,
        QHBoxLayout,
        QHeaderView,
        QLabel,
        QLineEdit,
        QMessageBox,
        QPlainTextEdit,
        QPushButton,
        QSizePolicy,
        QSplitter,
        QTableWidget,
        QTableWidgetItem,
        QVBoxLayout,
        QWidget,
    )

try:
    import api_translator
except Exception:
    api_translator = None

creator_bridge = None
if not getattr(sys, "frozen", False) and os.environ.get("MUTARRIS_ENABLE_CREATOR_BRIDGE") == "1":
    try:
        _priv_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_private_creator")
        if os.path.isfile(os.path.join(_priv_dir, "creator_bridge.py")):
            if _priv_dir not in sys.path:
                sys.path.insert(0, _priv_dir)
            import creator_bridge
    except Exception:
        creator_bridge = None

try:
    from ui_theme import (
        QuickColorPopup,
        configure_rtl_plain_text_edit,
        confirm_ai_first_use,
        install_rtl_button_icon_fix,
        set_widget_variant,
        svg_icon,
    )
except Exception:
    QuickColorPopup = None
    configure_rtl_plain_text_edit = None
    confirm_ai_first_use = None
    install_rtl_button_icon_fix = None
    set_widget_variant = None
    svg_icon = None


def _get_cleaner_module():
    mod = sys.modules.get("cleaner")
    if mod is not None and hasattr(mod, "_apply_text_dict_to_document"):
        return mod
    main_mod = sys.modules.get("__main__")
    if main_mod is not None and hasattr(main_mod, "_apply_text_dict_to_document"):
        return main_mod
    return None


def _bridge_available():
    return (
        creator_bridge is not None
        and hasattr(creator_bridge, "analyze_region_vision_via_bridge")
    )


def _bridge_refine_available():
    return (
        creator_bridge is not None
        and hasattr(creator_bridge, "refine_region_vision_via_bridge")
    )


def _bridge_clean_available():
    return (
        creator_bridge is not None
        and hasattr(creator_bridge, "redraw_region_graphic_via_bridge")
    )


def _bridge_grab_image_available():
    return (
        creator_bridge is not None
        and hasattr(creator_bridge, "grab_latest_image_from_bridge")
    )


_STYLE_FONT_CANDIDATES = {
    "logo_heavy": ["Cooper Arabic", "Hayah", "Adobe Arabic", "Bahij Nassim"],
    "handwritten": ["Adobe Arabic", "Hayah", "Bahij Nassim", "Cooper Arabic"],
    "title": ["Hayah", "Cooper Arabic", "Adobe Arabic", "Bahij Nassim"],
    "sfx": ["Cooper Arabic", "Hayah", "Adobe Arabic", "Bahij Nassim"],
    "card": ["Hayah", "Adobe Arabic", "Bahij Nassim"],
    "shout": ["Cooper Arabic", "Hayah", "Bahij Nassim"],
    "whisper": ["Adobe Arabic", "Bahij Nassim", "Hayah"],
    "dialogue": ["Bahij Nassim", "Adobe Arabic", "Hayah", "Cooper Arabic"],
}


def resolve_font_for_style(font_style, available_fonts, presets=None):
    """مطابقة نمط الكتابة البصري مع أنسب خط مثبّت محليًّا دون إرسال أي قائمة خطوط للنموذج."""
    fonts = list(available_fonts or [])
    if not fonts:
        return "Bahij Nassim"
    avail_map = {f.strip().lower(): f for f in fonts}
    style_key = str(font_style or "dialogue").strip().lower()
    if style_key not in _STYLE_FONT_CANDIDATES:
        style_key = "dialogue"

    if presets and style_key != "logo_heavy":
        for p in presets:
            if isinstance(p, dict) and str(p.get("id") or "").strip().lower() == style_key:
                pf = str(p.get("font_family") or "").strip()
                if pf and pf.lower() in avail_map:
                    return avail_map[pf.lower()]

    for cand in _STYLE_FONT_CANDIDATES.get(style_key, []):
        if cand.lower() in avail_map:
            return avail_map[cand.lower()]
    return fonts[0]


def compute_proportional_stroke_width(font_px, outline_weight="none", explicit_stroke_w=0, has_stroke_color=False):
    """حساب سُمك حد خارجي متناسب مع حجم الخط الحقيقي (للعناوين الكبيرة والتسميات الصغيرة)."""
    try:
        sw = int(round(float(explicit_stroke_w or 0)))
    except Exception:
        sw = 0
    if sw > 0:
        return max(1, min(40, sw))
    ow = str(outline_weight or "none").strip().lower()
    if ow == "none" and has_stroke_color:
        ow = "medium"
    px = max(6.0, float(font_px or 16.0))
    ratios = {
        "thin": 0.030,
        "medium": 0.055,
        "thick": 0.085,
        "heavy": 0.120,
    }
    mins = {
        "thin": 2,
        "medium": 3,
        "thick": 4,
        "heavy": 6,
    }
    if ow not in ratios:
        return 0
    return max(mins[ow], min(40, int(round(px * ratios[ow]))))


def fit_display_text_to_box(
    text,
    box_w,
    box_h,
    font_family="Bahij Nassim",
    bold=True,
    stretch=100,
    v_stretch=100,
    line_spacing=88,
    fill_box=True,
    min_px=8,
    max_px=420,
):
    """
    حساب أكبر حجم خط مناسب يملأ صندوق العرض/الشعار بدقة (بلا سقف الفقاعات الصغير 24px).
    تعيد: (fitted_px, adjusted_stretch, adjusted_v_stretch).
    """
    clean = str(text or "").strip()
    tw = max(16.0, float(box_w or 60.0))
    th = max(14.0, float(box_h or 30.0))
    base_st = max(60, min(180, int(round(float(stretch or 100)))))
    base_vst = max(60, min(180, int(round(float(v_stretch or 100)))))
    if not clean:
        return max(min_px, int(round(th * 0.5))), base_st, base_vst

    safe_w = tw * 0.94
    safe_h = th * 0.92
    v_scale = base_vst / 100.0
    words = clean.split()
    single_line_mode = ("\n" not in clean) and (len(words) <= 2 or tw >= th * 2.1)

    def _measure_at(px_sz):
        f = QFont(font_family)
        f.setPixelSize(int(px_sz))
        f.setBold(bool(bold))
        f.setStretch(base_st)
        if single_line_mode:
            fm = QFontMetricsF(f)
            w_m = max(1.0, fm.horizontalAdvance(clean))
            tb = fm.tightBoundingRect(clean)
            base_h = (fm.ascent() + fm.descent()) * 0.72
            raw_h = max(tb.height(), base_h) if tb.height() > 1.0 else base_h
            h_m = max(1.0, raw_h * v_scale)
            return w_m, h_m
        doc = QTextDocument()
        doc.setDocumentMargin(1.0)
        doc.setDefaultFont(f)
        opt = QTextOption()
        opt.setAlignment(Qt.AlignCenter)
        opt.setWrapMode(QTextOption.WordWrap)
        opt.setTextDirection(Qt.RightToLeft)
        doc.setDefaultTextOption(opt)
        doc.setPlainText(clean)
        cur = QTextCursor(doc)
        cur.select(QTextCursor.Document)
        bf = QTextBlockFormat()
        bf.setAlignment(Qt.AlignCenter)
        bf.setLayoutDirection(Qt.RightToLeft)
        bf.setLineHeight(max(60, int(line_spacing)), QTextBlockFormat.LineHeightTypes.ProportionalHeight.value if USE_QT6 else QTextBlockFormat.ProportionalHeight)
        cur.setBlockFormat(bf)
        cf = QTextCharFormat()
        cf.setFont(f)
        cur.setCharFormat(cf)
        doc.setTextWidth(safe_w)
        sz = doc.size()
        return max(1.0, doc.idealWidth()), max(1.0, sz.height() * v_scale)

    lo = max(6, int(min_px))
    hi = max(lo + 1, min(int(max_px), int(round(max(th * 2.2, tw * 1.1)))))
    best_px = lo
    best_w, best_h = _measure_at(lo)
    while lo <= hi:
        mid = (lo + hi) // 2
        mw, mh = _measure_at(mid)
        if mw <= safe_w and mh <= safe_h:
            best_px = mid
            best_w, best_h = mw, mh
            lo = mid + 1
        else:
            hi = mid - 1

    adj_st = base_st
    adj_vst = base_vst
    if fill_box and single_line_mode and best_w > 1.0 and best_h > 1.0:
        # إذا كان النص يملأ الارتفاع لكن عرضه أقل بكثير من الصندوق (مثل «كونان» في شعار عريض)
        w_ratio = safe_w / best_w
        h_ratio = safe_h / best_h
        if w_ratio >= 1.20 and h_ratio <= 1.25 and base_st <= 115:
            adj_st = max(base_st, min(135, int(round(base_st * min(w_ratio * 0.90, 1.32)))))
        elif h_ratio >= 1.22 and w_ratio <= 1.22 and base_vst <= 115:
            adj_vst = max(base_vst, min(135, int(round(base_vst * min(h_ratio * 0.90, 1.32)))))

    return int(best_px), int(adj_st), int(adj_vst)


def _bgr_to_qpixmap(img_bgr, max_w=420, max_h=560):
    if img_bgr is None or getattr(img_bgr, "size", 0) == 0:
        return QPixmap()
    work = img_bgr
    if work.ndim == 2:
        rgb = cv2.cvtColor(work, cv2.COLOR_GRAY2RGB)
    else:
        rgb = cv2.cvtColor(work, cv2.COLOR_BGR2RGB)
    rgb = np.ascontiguousarray(rgb)
    h, w = rgb.shape[:2]
    qimg = QImage(rgb.data, w, h, w * 3, QImage.Format_RGB888).copy()
    pix = QPixmap.fromImage(qimg)
    if max_w and max_h and (pix.width() > max_w or pix.height() > max_h):
        pix = pix.scaled(max_w, max_h, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    return pix


def item_box_to_page_xyxy(region_rect, box_2d, page_w, page_h):
    """تحويل صندوق box_2d المُطبّع [0..1000] داخل region_rect إلى إحداثيات الصفحة."""
    rx1, ry1, rx2, ry2 = [int(v) for v in region_rect]
    rw = max(1.0, float(rx2 - rx1))
    rh = max(1.0, float(ry2 - ry1))
    ymin, xmin, ymax, xmax = [float(v) for v in box_2d]
    x1 = int(round(rx1 + (xmin / 1000.0) * rw))
    y1 = int(round(ry1 + (ymin / 1000.0) * rh))
    x2 = int(round(rx1 + (xmax / 1000.0) * rw))
    y2 = int(round(ry1 + (ymax / 1000.0) * rh))
    x1 = max(0, min(int(page_w) - 1, x1))
    y1 = max(0, min(int(page_h) - 1, y1))
    x2 = max(x1 + 1, min(int(page_w), x2))
    y2 = max(y1 + 1, min(int(page_h), y2))
    return x1, y1, x2, y2


def resolve_item_bold(it, font_family):
    """تحديد التغميق التلقائي مع احترام إعداد الخط المعايَر (مثل Bahij Nassim العريض دائمًا)."""
    fam = str(font_family or "Bahij Nassim").strip()
    low = fam.lower()
    if "nafis" in low:
        return False
    prof = {}
    cleaner_mod = _get_cleaner_module()
    if cleaner_mod is not None and hasattr(cleaner_mod, "get_font_profile"):
        try:
            prof = cleaner_mod.get_font_profile(fam) or {}
        except Exception:
            prof = {}
    if prof.get("bold") is True or "bahij nassim" in low:
        return True
    raw_b = it.get("bold") if isinstance(it, dict) else None
    if raw_b is not None:
        return bool(raw_b)
    if "bold" in prof:
        return bool(prof["bold"])
    style = str((it or {}).get("font_style") or "").strip().lower()
    return style in ("logo_heavy", "title", "shout", "sfx")


def compute_item_resolved_metrics(it, region_rect, page_w, page_h, default_font="Bahij Nassim"):
    """حساب وتحديث الحجم الحقيقي والتمدد وسُمك الحد لعنصر واحد قبل المعاينة أو التطبيق."""
    x1, y1, x2, y2 = item_box_to_page_xyxy(region_rect, it["box_2d"], page_w, page_h)
    tw = max(18.0, float(x2 - x1))
    th = max(16.0, float(y2 - y1))
    fam = str(it.get("font_family") or default_font)
    bold = resolve_item_bold(it, fam)
    raw_ar = str(it.get("ar") or "").strip()
    base_st = max(60, min(180, int(round(float(it.get("stretch", 100) or 100)))))
    base_vst = max(60, min(180, int(round(float(it.get("v_stretch", 100) or 100)))))
    custom_fs = int(it.get("font_size") or 0)
    fill_box = bool(it.get("fill_box", it.get("font_style") != "dialogue"))

    if custom_fs > 0:
        px_sz = max(6, min(500, custom_fs))
        adj_st, adj_vst = base_st, base_vst
    else:
        px_sz, adj_st, adj_vst = fit_display_text_to_box(
            raw_ar, tw, th, font_family=fam, bold=bold, stretch=base_st, v_stretch=base_vst, fill_box=fill_box
        )

    stroke_hex = str(it.get("stroke_color") or "").strip()
    ow = str(it.get("outline_weight") or "none").strip().lower()
    exp_sw = int(it.get("stroke_width", 0) or 0)
    stroke_w = compute_proportional_stroke_width(px_sz, outline_weight=ow, explicit_stroke_w=exp_sw, has_stroke_color=bool(stroke_hex))
    if stroke_w > 0 and not stroke_hex:
        stroke_hex = "#ffffff"

    return {
        "x1": x1, "y1": y1, "x2": x2, "y2": y2, "tw": tw, "th": th,
        "cx": float(x1) + tw / 2.0, "cy": float(y1) + th / 2.0,
        "font_family": fam, "bold": bold,
        "font_pixel_size": int(px_sz),
        "stretch": int(adj_st), "v_stretch": int(adj_vst),
        "stroke_color": stroke_hex, "stroke_width": int(stroke_w),
    }


def render_items_live_preview_bgr(crop_bgr, items, region_rect, page_w=None, page_h=None, default_font="Bahij Nassim"):
    """رسم معاينة حيّة فورية للعناصر العربية فوق نسخة من القصاصة (للإظهار المباشر والتحسين الدائري)."""
    if crop_bgr is None or getattr(crop_bgr, "size", 0) == 0:
        return crop_bgr
    ch, cw = crop_bgr.shape[:2]
    rx1, ry1, rx2, ry2 = [int(v) for v in region_rect]
    pw = int(page_w or max(rx2, cw))
    ph = int(page_h or max(ry2, ch))

    work_rgb = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2RGB)
    work_rgb = np.ascontiguousarray(work_rgb)
    qimg = QImage(work_rgb.data, cw, ch, cw * 3, QImage.Format_RGB888).copy().convertToFormat(QImage.Format_ARGB32_Premultiplied)

    painter = QPainter(qimg)
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setRenderHint(QPainter.TextAntialiasing, True)
    cleaner_mod = _get_cleaner_module()

    align_map = {
        "center": Qt.AlignCenter,
        "right": Qt.AlignRight | Qt.AlignVCenter,
        "left": Qt.AlignLeft | Qt.AlignVCenter,
    }

    for it in (items or []):
        if not it.get("enabled", True):
            continue
        raw_ar = str(it.get("ar") or "").strip()
        if not raw_ar:
            continue
        m = compute_item_resolved_metrics(it, region_rect, pw, ph, default_font=default_font)
        tw, _th = m["tw"], m["th"]
        cx_local = m["cx"] - float(rx1)
        cy_local = m["cy"] - float(ry1)

        txt_col = QColor(str(it.get("text_color") or "#000000"))
        if not txt_col.isValid():
            txt_col = QColor(0, 0, 0)
        stroke_col = QColor(m["stroke_color"]) if m["stroke_color"] else QColor(255, 255, 255)
        if not stroke_col.isValid():
            stroke_col = QColor(255, 255, 255)
        stroke_w = float(m["stroke_width"])
        align_val = align_map.get(str(it.get("align") or "center").lower(), Qt.AlignCenter)

        w_style = str(it.get("warp_style") or "none").strip().lower()
        w_bend = max(-100, min(100, int(round(float(it.get("warp_bend", 0) or 0)))))
        warp_dict = {"style": w_style, "bend": w_bend, "h_distort": 0, "v_distort": 0} if (w_style != "none" and w_bend != 0) else None

        td = {
            "text": raw_ar,
            "font_family": m["font_family"],
            "font_pixel_size": m["font_pixel_size"],
            "bold": m["bold"],
            "italic": False,
            "line_spacing": 88,
            "letter_spacing": 0,
            "stretch": m["stretch"],
            "v_stretch": m["v_stretch"],
            "rotation": float(it.get("angle", 0.0) or 0.0),
            "skew_x": float(it.get("skew_x", 0.0) or 0.0),
            "warp": warp_dict,
            "color": txt_col,
            "stroke_color": stroke_col,
            "stroke_width": stroke_w,
            "stroke_position": "outside",
            "alignment": align_val,
            "width": tw,
        }

        doc = QTextDocument()
        doc.setDocumentMargin(2.0)
        doc.setTextWidth(tw)
        stroke_doc = None
        if cleaner_mod is not None and hasattr(cleaner_mod, "_apply_text_dict_to_document"):
            try:
                spans = cleaner_mod._apply_text_dict_to_document(doc, td, raw_ar)
                stroke_doc = cleaner_mod._prepare_stroke_outline_doc(doc, stroke_w, stroke_col, "outside", resolved_spans=spans)
            except Exception:
                cleaner_mod = None

        if cleaner_mod is None:
            f = QFont(m["font_family"])
            f.setPixelSize(m["font_pixel_size"])
            f.setBold(m["bold"])
            f.setStretch(m["stretch"])
            doc.setDefaultFont(f)
            opt = QTextOption()
            opt.setAlignment(align_val)
            opt.setWrapMode(QTextOption.WordWrap)
            opt.setTextDirection(Qt.RightToLeft)
            doc.setDefaultTextOption(opt)
            doc.setPlainText(raw_ar)
            cur = QTextCursor(doc)
            cur.select(QTextCursor.Document)
            bf = QTextBlockFormat()
            bf.setAlignment(align_val)
            bf.setLayoutDirection(Qt.RightToLeft)
            bf.setLineHeight(88, QTextBlockFormat.LineHeightTypes.ProportionalHeight.value if USE_QT6 else QTextBlockFormat.ProportionalHeight)
            cur.setBlockFormat(bf)
            cf = QTextCharFormat()
            cf.setFont(f)
            cf.setForeground(txt_col)
            cur.setCharFormat(cf)

        _ = doc.size()
        min_top, max_bottom = 99999.0, 0.0
        has_lines = False
        b = doc.firstBlock()
        while b.isValid():
            bl = b.layout()
            if bl is not None:
                bp = bl.position()
                for li in range(bl.lineCount()):
                    ln = bl.lineAt(li)
                    min_top = min(min_top, bp.y() + ln.y())
                    max_bottom = max(max_bottom, bp.y() + ln.rect().bottom())
                    has_lines = True
            b = b.next()
        if not has_lines:
            min_top, max_bottom = 0.0, doc.size().height()
        y_center = (min_top + max_bottom) / 2.0
        x_center = tw / 2.0

        painter.save()
        tx = cx_local - x_center
        ty = cy_local - y_center
        painter.translate(tx, ty)
        if cleaner_mod is not None and hasattr(cleaner_mod, "_build_text_item_transform"):
            painter.setTransform(cleaner_mod._build_text_item_transform(td, tw, min_top, max_bottom), True)
        else:
            t_mat = QTransform()
            t_mat.translate(x_center, y_center)
            if td["rotation"]:
                t_mat.rotate(td["rotation"])
            if td["skew_x"]:
                t_mat.shear(math.tan(math.radians(td["skew_x"])), 0.0)
            vs = m["v_stretch"] / 100.0
            if abs(vs - 1.0) > 1e-3:
                t_mat.scale(1.0, vs)
            t_mat.translate(-x_center, -y_center)
            painter.setTransform(t_mat, True)

        if cleaner_mod is not None and hasattr(cleaner_mod, "_draw_text_document_with_stroke"):
            cleaner_mod._draw_text_document_with_stroke(
                painter, doc, stroke_w, stroke_col, "outside", vvb=(min_top, max_bottom), stroke_doc=stroke_doc, warp=warp_dict
            )
        else:
            doc.drawContents(painter)
        painter.restore()

    painter.end()
    rgba_q = qimg.convertToFormat(QImage.Format_RGBA8888)
    bpl = rgba_q.bytesPerLine()
    ptr = rgba_q.constBits()
    if not USE_QT6:
        ptr.setsize(ch * bpl)
    raw = np.frombuffer(ptr, dtype=np.uint8).reshape((ch, bpl))
    rgb_out = raw[:, :cw * 4].reshape((ch, cw, 4))[:, :, :3]
    return cv2.cvtColor(rgb_out, cv2.COLOR_RGB2BGR).copy()


def is_mostly_grayscale(bgr, sat_thresh=18.0, ratio_thresh=0.92):
    """فحص ما إذا كانت القصاصة أحادية اللون/رمادية (مانغا أبيض وأسود)."""
    if bgr is None or bgr.size == 0 or bgr.ndim != 3:
        return True
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    sat = hsv[:, :, 1]
    return float(np.mean(sat <= sat_thresh)) >= ratio_thresh


def prepare_clean_region_patch(orig_bgr, gen_bgr, feather_px=4, match_tone=True, touch_edges=None):
    """
    تجهيز رقعة التبييض/التنظيف المولّدة لمطابقة مقاس القصاصة الأصلية ونبرتها مع تنعيم الحواف.
    تعيد (patch_bgr, alpha_u8).
    """
    orig_h, orig_w = orig_bgr.shape[:2]
    if gen_bgr.shape[:2] != (orig_h, orig_w):
        interp = cv2.INTER_AREA if (gen_bgr.shape[0] > orig_h or gen_bgr.shape[1] > orig_w) else cv2.INTER_CUBIC
        patch_bgr = cv2.resize(gen_bgr, (orig_w, orig_h), interpolation=interp)
    else:
        patch_bgr = gen_bgr.copy()

    if match_tone and is_mostly_grayscale(orig_bgr):
        orig_g = cv2.cvtColor(orig_bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
        gen_g = cv2.cvtColor(patch_bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
        op5, op95 = np.percentile(orig_g, [5.0, 95.0])
        gp5, gp95 = np.percentile(gen_g, [5.0, 95.0])
        if (gp95 - gp5) > 10.0 and (op95 - op5) > 10.0:
            gen_g = (gen_g - gp5) * ((op95 - op5) / (gp95 - gp5)) + op5
        gen_g_u8 = np.clip(gen_g, 0, 255).astype(np.uint8)
        patch_bgr = cv2.cvtColor(gen_g_u8, cv2.COLOR_GRAY2BGR)

    alpha_u8 = np.full((orig_h, orig_w), 255, dtype=np.uint8)
    edges = set(touch_edges or ())
    f = max(0, min(int(feather_px), orig_h // 4, orig_w // 4))
    if f > 0:
        ramp = np.linspace(0.0, 1.0, f, dtype=np.float32)
        alpha_f = alpha_u8.astype(np.float32) / 255.0
        if "top" not in edges:
            alpha_f[:f, :] = np.minimum(alpha_f[:f, :], ramp[:, None])
        if "bottom" not in edges:
            alpha_f[-f:, :] = np.minimum(alpha_f[-f:, :], ramp[::-1, None])
        if "left" not in edges:
            alpha_f[:, :f] = np.minimum(alpha_f[:, :f], ramp[None, :])
        if "right" not in edges:
            alpha_f[:, -f:] = np.minimum(alpha_f[:, -f:], ramp[None, ::-1])
        alpha_u8 = np.clip(alpha_f * 255.0, 0, 255).astype(np.uint8)

    return patch_bgr, alpha_u8


def composite_patch_preview(orig_bgr, patch_bgr, alpha_u8):
    """دمج رقعة التبييض فوق الأصل للمعاينة داخل النافذة."""
    if orig_bgr is None or patch_bgr is None:
        return orig_bgr
    a = (alpha_u8.astype(np.float32) / 255.0)[:, :, None]
    out = patch_bgr.astype(np.float32) * a + orig_bgr.astype(np.float32) * (1.0 - a)
    return np.clip(out, 0, 255).astype(np.uint8)


class VisionTypesetWorker(QThread):
    """تحليل مواضع النصوص وتنسيقها في الخلفية (عبر API أو جسر Gemini إن وُجد)."""
    resultReady = pyqtSignal(list, str)
    errorOccurred = pyqtSignal(str)
    statusUpdate = pyqtSignal(str)

    def __init__(
        self,
        crop_bgr,
        backend="api",
        api_cfg=None,
        extra_instructions="",
        context_hint="",
        skip_dialogue_bubbles=False,
        user_arabic_lines=None,
        allow_fallback_translate=True,
        parent=None,
    ):
        super().__init__(parent)
        self.crop_bgr = crop_bgr.copy()
        self.backend = backend
        self.api_cfg = dict(api_cfg or {})
        self.extra_instructions = extra_instructions
        self.context_hint = context_hint
        self.skip_dialogue_bubbles = bool(skip_dialogue_bubbles)
        self.user_arabic_lines = [str(x).strip() for x in (user_arabic_lines or []) if str(x).strip()]
        self.allow_fallback_translate = bool(allow_fallback_translate)
        self._cancelled = False

    def cancel(self):
        self._cancelled = True
        if self.backend == "bridge" and _bridge_available():
            try:
                creator_bridge.cancel_remote_task("")
            except Exception:
                pass

    def _is_cancelled(self):
        return self._cancelled

    def _on_tick(self, elapsed_s):
        self.statusUpdate.emit(f"جارٍ تحليل المواضع عبر Gemini... ({int(elapsed_s)} ث)")

    def run(self):
        try:
            if self.backend == "bridge" and _bridge_available():
                self.statusUpdate.emit("إرسال القصاصة إلى Gemini...")
                items, raw = creator_bridge.analyze_region_vision_via_bridge(
                    self.crop_bgr,
                    extra_instructions=self.extra_instructions,
                    context_hint=self.context_hint,
                    skip_dialogue_bubbles=self.skip_dialogue_bubbles,
                    user_arabic_lines=self.user_arabic_lines,
                    allow_fallback_translate=self.allow_fallback_translate,
                    is_cancelled_fn=self._is_cancelled,
                    status_cb=self._on_tick,
                )
                if self._cancelled:
                    return
                self.resultReady.emit(items, raw or "")
                return

            if api_translator is None:
                raise RuntimeError("وحدة api_translator غير متاحة.")
            self.statusUpdate.emit("جارٍ تحليل المواضع عبر مفتاح API...")
            _gl_txt = ""
            try:
                _mw = self.parent()
                if _mw is not None and hasattr(_mw, "main_window"):
                    _mw = _mw.main_window
                if _mw is not None and hasattr(_mw, "get_active_glossary_prompt_text"):
                    _gl_txt = _mw.get_active_glossary_prompt_text()
            except Exception:
                _gl_txt = ""
            items = api_translator.analyze_region_vision_via_api(
                self.crop_bgr,
                cfg=self.api_cfg,
                extra_instructions=self.extra_instructions,
                context_hint=self.context_hint,
                skip_dialogue_bubbles=self.skip_dialogue_bubbles,
                user_arabic_lines=self.user_arabic_lines,
                allow_fallback_translate=self.allow_fallback_translate,
                glossary_text=_gl_txt,
            )
            if self._cancelled:
                return
            self.resultReady.emit(items, "")
        except Exception as e:
            if self._cancelled:
                return
            if creator_bridge is not None and isinstance(e, getattr(creator_bridge, "BridgeCancelledError", ())):
                return
            self.errorOccurred.emit(str(e))


class VisionRefineWorker(QThread):
    """جولة تحسين بصري دائري تقارن المعاينة العربية المرسومة مع الصورة الأصلية."""
    resultReady = pyqtSignal(list, str)
    errorOccurred = pyqtSignal(str)
    statusUpdate = pyqtSignal(str)

    def __init__(self, orig_bgr, rendered_bgr, current_items, backend="api", api_cfg=None, extra_instructions="", parent=None):
        super().__init__(parent)
        self.orig_bgr = orig_bgr.copy()
        self.rendered_bgr = rendered_bgr.copy()
        self.current_items = [dict(it) for it in (current_items or [])]
        self.backend = backend
        self.api_cfg = dict(api_cfg or {})
        self.extra_instructions = extra_instructions
        self._cancelled = False

    def cancel(self):
        self._cancelled = True
        if self.backend == "bridge" and _bridge_refine_available():
            try:
                creator_bridge.cancel_remote_task("")
            except Exception:
                pass

    def _is_cancelled(self):
        return self._cancelled

    def _on_tick(self, elapsed_s):
        self.statusUpdate.emit(f"جارٍ تحسين التنسيق بالمقارنة مع الأصل... ({int(elapsed_s)} ث)")

    def run(self):
        try:
            if self.backend == "bridge" and _bridge_refine_available():
                self.statusUpdate.emit("إرسال الأصل والمعاينة إلى Gemini للمقارنة...")
                items, raw = creator_bridge.refine_region_vision_via_bridge(
                    self.orig_bgr,
                    self.rendered_bgr,
                    self.current_items,
                    extra_instructions=self.extra_instructions,
                    is_cancelled_fn=self._is_cancelled,
                    status_cb=self._on_tick,
                )
                if self._cancelled:
                    return
                self.resultReady.emit(items, raw or "")
                return

            if api_translator is None:
                raise RuntimeError("وحدة api_translator غير متاحة.")
            self.statusUpdate.emit("جارٍ التحسين البصري عبر مفتاح API...")
            items = api_translator.refine_region_vision_via_api(
                self.orig_bgr,
                self.rendered_bgr,
                self.current_items,
                cfg=self.api_cfg,
                extra_instructions=self.extra_instructions,
            )
            if self._cancelled:
                return
            self.resultReady.emit(items, "")
        except Exception as e:
            if self._cancelled:
                return
            if creator_bridge is not None and isinstance(e, getattr(creator_bridge, "BridgeCancelledError", ())):
                return
            self.errorOccurred.emit(str(e))


class CleanRegionWorker(QThread):
    """تنظيف / تبييض القصاصة المحدّدة بـ AI (حذف النص الأصلي وترميم الخلفية بلا نص عربي)."""
    statusUpdate = pyqtSignal(str)
    imageReady = pyqtSignal(object)
    errorOccurred = pyqtSignal(str)

    def __init__(
        self,
        crop_bgr,
        backend="api",
        api_cfg=None,
        extra_instructions="",
        grab_latest_only=False,
        parent=None,
    ):
        super().__init__(parent)
        self.crop_bgr = crop_bgr.copy()
        self.backend = backend
        self.api_cfg = dict(api_cfg or {})
        self.extra_instructions = extra_instructions
        self.grab_latest_only = bool(grab_latest_only)
        self._cancelled = False

    def cancel(self):
        self._cancelled = True
        if self.backend == "bridge" and _bridge_clean_available():
            try:
                creator_bridge.cancel_remote_task("")
            except Exception:
                pass

    def _is_cancelled(self):
        return self._cancelled

    def _on_tick(self, elapsed_s):
        self.statusUpdate.emit(f"جارٍ تبييض وتنظيف القصاصة بـ AI... ({int(elapsed_s)} ث)")

    def run(self):
        try:
            if self.grab_latest_only:
                if not _bridge_grab_image_available():
                    raise RuntimeError("جسر سحب الصورة غير متاح.")
                self.statusUpdate.emit("جارٍ سحب آخر صورة مولّدة من تبويب Gemini...")
                img_bgr = creator_bridge.grab_latest_image_from_bridge(
                    is_cancelled_fn=self._is_cancelled,
                    status_cb=self._on_tick,
                )
                if self._cancelled:
                    return
                self.imageReady.emit(img_bgr)
                return

            if self.backend == "bridge" and _bridge_clean_available():
                self.statusUpdate.emit("إرسال القصاصة إلى Gemini لتبييضها وترميم الخلفية...")
                img_bgr = creator_bridge.redraw_region_graphic_via_bridge(
                    self.crop_bgr,
                    mode="clean_only",
                    extra_instructions=self.extra_instructions,
                    is_cancelled_fn=self._is_cancelled,
                    status_cb=self._on_tick,
                )
                if self._cancelled:
                    return
                self.imageReady.emit(img_bgr)
                return

            if api_translator is None:
                raise RuntimeError("وحدة api_translator غير متاحة.")
            self.statusUpdate.emit("جارٍ تبييض القصاصة عبر مفتاح API...")
            img_bgr = api_translator.redraw_region_graphic_via_api(
                self.crop_bgr,
                cfg=self.api_cfg,
                mode="clean_only",
                extra_instructions=self.extra_instructions,
            )
            if self._cancelled:
                return
            self.imageReady.emit(img_bgr)
        except Exception as e:
            if self._cancelled:
                return
            if creator_bridge is not None and isinstance(e, getattr(creator_bridge, "BridgeCancelledError", ())):
                return
            self.errorOccurred.emit(str(e))


class AIRegionToolDialog(QDialog):
    """نافذة واحدة لتنزيل طبقات نص حيّة بأحجام وحدود متناسبة ومعاينة حيّة فورية."""

    def __init__(self, main_win, file_path, region_rect, crop_bgr, is_full_page=False, parent=None):
        super().__init__(parent or main_win)
        self.main_win = main_win
        self.file_path = file_path
        self.region_rect = tuple(int(v) for v in region_rect)
        self.crop_bgr = crop_bgr.copy()
        self.is_full_page = bool(is_full_page)
        self.detected_items = []
        self._vision_worker = None
        self._clean_worker = None
        self.cleaned_raw_bgr = None
        self.cleaned_patch_bgr = None
        self.cleaned_alpha_u8 = None
        self.cleaned_preview_bgr = None
        self._table_updating = False

        self.setLayoutDirection(Qt.RightToLeft)
        self.setWindowTitle("أداة التنسيق الذكي لمنطقة (طبقات نص حيّة)")
        self.setMinimumSize(960, 640)
        self.resize(1160, 740)
        self.setSizeGripEnabled(True)
        self.setStyleSheet("""
            QDialog { background-color: #141720; color: #e2e8f0; }
            QLabel { color: #e2e8f0; font-size: 12px; }
            QPushButton { min-height: 30px; padding: 4px 12px; border-radius: 6px; font-weight: 600; }
            QLineEdit, QPlainTextEdit {
                background-color: #1e2230;
                color: #f1f5f9;
                border: 1px solid #334155;
                border-radius: 5px;
                padding: 2px 8px;
            }
            QLineEdit { min-height: 28px; }
            QTableWidget {
                background-color: #181c27;
                color: #e2e8f0;
                border: 1px solid #334155;
                gridline-color: #293042;
                border-radius: 6px;
            }
            QHeaderView::section {
                background-color: #232838;
                color: #cbd5e1;
                padding: 4px;
                border: 1px solid #334155;
                font-weight: 700;
                font-size: 11px;
            }
        """)

        self._build_ui()
        self._update_vision_preview()

    def _page_dims(self):
        if self.main_win is not None and getattr(self.main_win, "current_cv_img", None) is not None:
            return self.main_win.current_cv_img.shape[1], self.main_win.current_cv_img.shape[0]
        return max(self.region_rect[2], self.crop_bgr.shape[1]), max(self.region_rect[3], self.crop_bgr.shape[0])

    def _current_backend(self):
        return str(self.backend_combo.currentData() or "api")

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(8)

        # شريط اختيار المحرك العلوي
        top_card = QFrame()
        top_card.setStyleSheet("QFrame { background-color: #1b202e; border: 1px solid #2d3748; border-radius: 7px; }")
        top_l = QHBoxLayout(top_card)
        top_l.setContentsMargins(10, 6, 10, 6)
        top_l.setSpacing(8)

        rw = self.region_rect[2] - self.region_rect[0]
        rh = self.region_rect[3] - self.region_rect[1]
        scope_lbl = "الصفحة كاملةً" if self.is_full_page else f"قصاصة {rw}×{rh} px"
        info_lbl = QLabel(f"النطاق: {scope_lbl}")
        info_lbl.setStyleSheet("color: #7dd3fc; font-weight: 700; border: none;")
        top_l.addWidget(info_lbl)

        top_l.addSpacing(8)
        self.backend_lbl = QLabel("المحرك:")
        self.backend_lbl.setStyleSheet("border: none;")
        top_l.addWidget(self.backend_lbl)

        self.backend_combo = QComboBox()
        self.backend_combo.setMinimumWidth(145)
        has_bridge = _bridge_available()
        if has_bridge:
            self.backend_combo.addItem("جسر Gemini المباشر", "bridge")
        self.backend_combo.addItem("مفتاح API", "api")
        if has_bridge:
            try:
                bridge_on = bool(creator_bridge.is_bridge_enabled())
                self.backend_combo.setCurrentIndex(0 if bridge_on else 1)
            except Exception:
                self.backend_combo.setCurrentIndex(0)
        else:
            self.backend_lbl.setVisible(False)
            self.backend_combo.setVisible(False)
        top_l.addWidget(self.backend_combo)
        self.backend_combo.currentIndexChanged.connect(lambda _i: self._update_bridge_controls_visibility())

        self.api_provider_lbl = QLabel("المزوّد:")
        self.api_provider_lbl.setStyleSheet("border: none;")
        top_l.addWidget(self.api_provider_lbl)

        self.api_provider_combo = QComboBox()
        self.api_provider_combo.setMinimumWidth(135)
        self.api_provider_combo.setToolTip("اختر المزوّد الأب ثم اختر أحد نماذجه الفرعية من القائمة التالية")
        top_l.addWidget(self.api_provider_combo)

        self.api_model_lbl = QLabel("النموذج:")
        self.api_model_lbl.setStyleSheet("border: none;")
        top_l.addWidget(self.api_model_lbl)

        self.api_model_combo = QComboBox()
        self.api_model_combo.setEditable(True)
        self.api_model_combo.setMinimumWidth(220)
        self.api_model_combo.setToolTip("اختر النموذج البصري للتحليل (يُفضَّل Gemini 3.6 Flash أو أحدث بدل النماذج الخفيفة)")
        top_l.addWidget(self.api_model_combo)
        self._populate_vision_provider_combo()
        self.api_provider_combo.currentIndexChanged.connect(lambda _i: self._populate_vision_model_combo())

        top_l.addStretch()

        self.btn_open_api_settings = QPushButton("إعدادات API")
        if set_widget_variant:
            set_widget_variant(self.btn_open_api_settings, "secondary")
        self.btn_open_api_settings.clicked.connect(self._open_api_settings)
        top_l.addWidget(self.btn_open_api_settings)
        root.addWidget(top_card)

        # تقسيم أفقي مرن: جدول واسع يمينًا + معاينة حيّة بكامل الارتفاع يسارًا
        self.main_splitter = QSplitter(Qt.Horizontal)
        self.main_splitter.setChildrenCollapsible(False)
        self.main_splitter.setHandleWidth(6)

        right_pane = QWidget()
        right_l = QVBoxLayout(right_pane)
        right_l.setContentsMargins(0, 0, 4, 0)
        right_l.setSpacing(7)

        ut_hdr = QHBoxLayout()
        ut_hdr.setSpacing(6)
        ut_lbl = QLabel("نصوصك العربية (اختياري — اتركها فارغة ليترجم تلقائيًّا):")
        ut_lbl.setStyleSheet("color: #bae6fd; font-weight: 600;")
        ut_hdr.addWidget(ut_lbl, 1)

        btn_ut_paste = QPushButton("لصق")
        btn_ut_paste.setMinimumHeight(24)
        if set_widget_variant:
            set_widget_variant(btn_ut_paste, "secondary")
        btn_ut_paste.clicked.connect(self._paste_user_texts_from_clipboard)
        ut_hdr.addWidget(btn_ut_paste)

        btn_ut_clear = QPushButton("مسح")
        btn_ut_clear.setMinimumHeight(24)
        if set_widget_variant:
            set_widget_variant(btn_ut_clear, "danger-ghost")
        btn_ut_clear.clicked.connect(lambda: self.vision_user_texts_edit.clear())
        ut_hdr.addWidget(btn_ut_clear)
        right_l.addLayout(ut_hdr)

        self.vision_user_texts_edit = QPlainTextEdit()
        self.vision_user_texts_edit.setMaximumHeight(56)
        self.vision_user_texts_edit.setPlaceholderText("اختياري: اتركه فارغًا للترجمة والتنسيق التلقائي، أو ألصق نصوصك سطرًا لكل نص...")
        if configure_rtl_plain_text_edit:
            configure_rtl_plain_text_edit(self.vision_user_texts_edit)
        right_l.addWidget(self.vision_user_texts_edit)

        opt_row = QHBoxLayout()
        opt_row.setSpacing(10)
        self.chk_skip_bubbles = QCheckBox("تجاهل فقاعات الحوار العادية")
        self.chk_skip_bubbles.setChecked(self.is_full_page)
        opt_row.addWidget(self.chk_skip_bubbles)

        self.chk_fallback_translate = QCheckBox("ترجمة تلقائية للنصوص (قابلة للتعديل الكامل)")
        self.chk_fallback_translate.setChecked(True)
        opt_row.addWidget(self.chk_fallback_translate)
        opt_row.addStretch()
        right_l.addLayout(opt_row)

        self.vision_notes_edit = QLineEdit()
        self.vision_notes_edit.setPlaceholderText("ملاحظة اختيارية للنموذج (مثل: ركّز على الشعار الكبير والحدود البيضاء)...")
        right_l.addWidget(self.vision_notes_edit)

        act_row = QHBoxLayout()
        act_row.setSpacing(8)

        self.btn_vision_analyze = QPushButton("تحليل المواضع والتنسيق")
        if svg_icon:
            self.btn_vision_analyze.setIcon(svg_icon("sparkles", "#fde68a", 14))
            self.btn_vision_analyze.setIconSize(QSize(14, 14))
        if set_widget_variant:
            set_widget_variant(self.btn_vision_analyze, "primary")
        self.btn_vision_analyze.clicked.connect(self._start_vision_analysis)
        act_row.addWidget(self.btn_vision_analyze)

        self.btn_vision_refine = QPushButton("تحسين مقارنةً بالأصل")
        self.btn_vision_refine.setEnabled(False)
        if set_widget_variant:
            set_widget_variant(self.btn_vision_refine, "purple")
        self.btn_vision_refine.setToolTip("يرسل الأصل مع المعاينة العربية الحالية لـ Gemini ليحسّن الأحجام والحدود والمواضع بصريًّا")
        self.btn_vision_refine.clicked.connect(self._start_vision_refine)
        act_row.addWidget(self.btn_vision_refine)

        self.btn_clean_region = QPushButton("تنظيف القصاصة آليًّا")
        if set_widget_variant:
            set_widget_variant(self.btn_clean_region, "secondary")
        self.btn_clean_region.setToolTip("يزيل النص الأصلي ويعيد ترميم الخلفية نظيفةً بدون أي نص عربي مدمج (اختياري)")
        self.btn_clean_region.clicked.connect(lambda: self._start_clean_region(grab_latest_only=False))
        act_row.addWidget(self.btn_clean_region)

        self.btn_grab_clean_image = QPushButton("سحب آخر صورة")
        if set_widget_variant:
            set_widget_variant(self.btn_grab_clean_image, "secondary")
        self.btn_grab_clean_image.setToolTip("سحب آخر صورة ولّدها Gemini في التبويب المفتوح")
        self.btn_grab_clean_image.clicked.connect(lambda: self._start_clean_region(grab_latest_only=True))
        act_row.addWidget(self.btn_grab_clean_image)

        self.btn_vision_cancel = QPushButton("إلغاء")
        self.btn_vision_cancel.setVisible(False)
        self.btn_vision_cancel.setStyleSheet("background-color: #7f1d1d; color: #fecaca; border: 1px solid #ef4444;")
        self.btn_vision_cancel.clicked.connect(self._cancel_vision_analysis)
        act_row.addWidget(self.btn_vision_cancel)
        act_row.addStretch()
        right_l.addLayout(act_row)

        self.vision_status_lbl = QLabel("اضغط «تحليل المواضع والتنسيق» لرصد النصوص.")
        self.vision_status_lbl.setWordWrap(True)
        self.vision_status_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.vision_status_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.vision_status_lbl.setStyleSheet("color: #94a3b8; padding: 2px 4px;")
        self.vision_status_lbl.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        right_l.addWidget(self.vision_status_lbl)

        # جدول النتائج بـ 7 أعمدة مضبوطة العرض لتظهر كلها بلا أي قصّ
        self.vision_table = QTableWidget(0, 7)
        self.vision_table.setHorizontalHeaderLabels(["✓", "النص العربي", "الخط", "الحجم", "الزاوية °", "الحد", "اللون"])
        self.vision_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.vision_table.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.vision_table.verticalHeader().setVisible(False)
        self.vision_table.verticalHeader().setDefaultSectionSize(34)
        self.vision_table.setMinimumHeight(260)
        hdr = self.vision_table.horizontalHeader()
        hdr.setMinimumSectionSize(28)
        hdr.setStretchLastSection(False)
        hdr.setDefaultAlignment(Qt.AlignCenter)
        hdr.setSectionResizeMode(0, QHeaderView.Fixed)
        hdr.setSectionResizeMode(1, QHeaderView.Stretch)
        hdr.setSectionResizeMode(2, QHeaderView.Fixed)
        hdr.setSectionResizeMode(3, QHeaderView.Fixed)
        hdr.setSectionResizeMode(4, QHeaderView.Fixed)
        hdr.setSectionResizeMode(5, QHeaderView.Fixed)
        hdr.setSectionResizeMode(6, QHeaderView.Fixed)
        self.vision_table.setColumnWidth(0, 34)
        self.vision_table.setColumnWidth(2, 135)
        self.vision_table.setColumnWidth(3, 50)
        self.vision_table.setColumnWidth(4, 54)
        self.vision_table.setColumnWidth(5, 44)
        self.vision_table.setColumnWidth(6, 62)
        self.vision_table.itemChanged.connect(self._on_vision_table_item_changed)
        right_l.addWidget(self.vision_table, 1)

        # لوحة المعاينة الحيّة اليسرى
        preview_pane = QWidget()
        prev_l = QVBoxLayout(preview_pane)
        prev_l.setContentsMargins(4, 0, 0, 0)
        prev_l.setSpacing(5)

        prev_hdr = QHBoxLayout()
        self.chk_live_preview = QCheckBox("معاينة التنسيق الحيّ فوق الأصل")
        self.chk_live_preview.setChecked(True)
        self.chk_live_preview.toggled.connect(lambda _c: self._update_vision_preview())
        prev_hdr.addWidget(self.chk_live_preview)

        self.chk_show_cleaned = QCheckBox("عرض القصاصة بعد التبييض")
        self.chk_show_cleaned.setChecked(False)
        self.chk_show_cleaned.setVisible(False)
        self.chk_show_cleaned.toggled.connect(lambda _c: self._update_vision_preview())
        prev_hdr.addWidget(self.chk_show_cleaned)
        prev_hdr.addStretch()
        prev_l.addLayout(prev_hdr)

        self.vision_preview_lbl = QLabel()
        self.vision_preview_lbl.setAlignment(Qt.AlignCenter)
        self.vision_preview_lbl.setMinimumSize(280, 420)
        self.vision_preview_lbl.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.vision_preview_lbl.setStyleSheet(
            "background-color: #0e1118; border: 1px solid #2d3748; border-radius: 6px; padding: 6px;"
        )
        prev_l.addWidget(self.vision_preview_lbl, 1)

        self.main_splitter.addWidget(right_pane)
        self.main_splitter.addWidget(preview_pane)
        self.main_splitter.setStretchFactor(0, 3)
        self.main_splitter.setStretchFactor(1, 2)
        self.main_splitter.setSizes([700, 420])
        self.main_splitter.splitterMoved.connect(lambda _pos, _idx: self._update_vision_preview())
        root.addWidget(self.main_splitter, 1)

        bottom_l = QHBoxLayout()
        bottom_l.setSpacing(8)
        btn_del_row = QPushButton("حذف الصف المحدّد")
        if set_widget_variant:
            set_widget_variant(btn_del_row, "danger-ghost")
        btn_del_row.clicked.connect(self._delete_selected_vision_row)
        bottom_l.addWidget(btn_del_row)
        bottom_l.addStretch()

        self.btn_apply_clean = QPushButton("تطبيق التبييض")
        self.btn_apply_clean.setEnabled(False)
        if set_widget_variant:
            set_widget_variant(self.btn_apply_clean, "purple")
        self.btn_apply_clean.setToolTip("تطبيق القصاصة المبيّضة على طبقة الترميم مع دعم التراجع Ctrl+Z والممحاة Shift+E")
        self.btn_apply_clean.clicked.connect(self._apply_clean_region)
        bottom_l.addWidget(self.btn_apply_clean)

        self.btn_vision_apply = QPushButton("تنزيل النصوص")
        self.btn_vision_apply.setEnabled(False)
        if set_widget_variant:
            set_widget_variant(self.btn_vision_apply, "teal")
        self.btn_vision_apply.clicked.connect(self._apply_vision_typeset)
        bottom_l.addWidget(self.btn_vision_apply)

        btn_close = QPushButton("إغلاق")
        if set_widget_variant:
            set_widget_variant(btn_close, "secondary")
        btn_close.clicked.connect(self.reject)
        bottom_l.addWidget(btn_close)
        root.addLayout(bottom_l)
        if USE_QT6:
            from quick_workspace import commands
            commands(self, bottom_l, [
                ("تنزيل النصوص", "text_fields", self.btn_vision_apply),
                ("تطبيق التبييض", "brush", self.btn_apply_clean),
                ("حذف الصف", "ink_eraser", btn_del_row),
                ("إغلاق", "close", btn_close),
            ])
        if install_rtl_button_icon_fix:
            install_rtl_button_icon_fix(self)
        self._update_bridge_controls_visibility()

    def _selected_vision_provider(self):
        if not hasattr(self, "api_provider_combo") or self.api_provider_combo is None:
            return "gemini"
        return str(self.api_provider_combo.currentData() or "gemini").strip()

    def _populate_vision_provider_combo(self):
        if not hasattr(self, "api_provider_combo") or self.api_provider_combo is None:
            return
        self.api_provider_combo.blockSignals(True)
        self.api_provider_combo.clear()
        cfg = api_translator.load_api_translation_config() if api_translator else {}
        saved_prov = (cfg.get("provider") or "gemini").strip()
        vision_providers = [
            ("gemini", "Google Gemini"),
            ("openai", "OpenAI"),
            ("openai_compat", "خادم مخصّص"),
        ]
        for pid, default_label in vision_providers:
            pinfo = (api_translator.API_PROVIDERS.get(pid, {}) if api_translator else {})
            label = default_label if pid == "openai_compat" else (pinfo.get("label") or default_label)
            self.api_provider_combo.addItem(label, pid)
        target_prov = saved_prov if any(pid == saved_prov for pid, _ in vision_providers) else "gemini"
        matched_idx = self.api_provider_combo.findData(target_prov)
        self.api_provider_combo.setCurrentIndex(matched_idx if matched_idx >= 0 else 0)
        self.api_provider_combo.blockSignals(False)
        self._populate_vision_model_combo()

    def _populate_vision_model_combo(self):
        if not hasattr(self, "api_model_combo") or self.api_model_combo is None:
            return
        self.api_model_combo.blockSignals(True)
        self.api_model_combo.clear()
        cfg = api_translator.load_api_translation_config() if api_translator else {}
        prov = self._selected_vision_provider()
        saved_m = (cfg.get("model") or "").strip() if prov == (cfg.get("provider") or "gemini").strip() else ""
        prov_info = (api_translator.API_PROVIDERS.get(prov, {}) if api_translator else {})
        models = list(prov_info.get("models") or [])
        added_ids = set()
        for full_label, mid in models:
            short_label = full_label.split(" — ", 1)[0].strip() if " — " in str(full_label) else str(full_label)
            self.api_model_combo.addItem(short_label, mid)
            idx = self.api_model_combo.count() - 1
            self.api_model_combo.setItemData(idx, str(full_label), Qt.ToolTipRole)
            added_ids.add(mid)
        if saved_m and saved_m not in added_ids:
            self.api_model_combo.addItem(saved_m, saved_m)
            added_ids.add(saved_m)

        # في التحليل البصري نتجنّب النماذج الخفيفة (lite) افتراضيًّا لضعف دقتها ونختار Gemini 3.6 Flash
        preferred = saved_m
        if prov == "gemini" and (not preferred or "lite" in preferred.lower()):
            preferred = "gemini-3.6-flash"
        matched_idx = -1
        for i in range(self.api_model_combo.count()):
            if (self.api_model_combo.itemData(i) or self.api_model_combo.itemText(i)) == preferred:
                matched_idx = i
                break
        if matched_idx >= 0:
            self.api_model_combo.setCurrentIndex(matched_idx)
        elif preferred:
            self.api_model_combo.setEditText(preferred)
        elif self.api_model_combo.count() > 0:
            self.api_model_combo.setCurrentIndex(0)
        self.api_model_combo.blockSignals(False)

    def _selected_vision_model(self):
        if not hasattr(self, "api_model_combo") or self.api_model_combo is None:
            return ""
        idx = self.api_model_combo.currentIndex()
        cur_txt = self.api_model_combo.currentText().strip()
        if idx >= 0 and self.api_model_combo.itemText(idx) == cur_txt:
            return str(self.api_model_combo.itemData(idx) or cur_txt).strip()
        return cur_txt

    def _update_bridge_controls_visibility(self):
        is_api = (self._current_backend() == "api")
        if hasattr(self, "api_provider_lbl") and self.api_provider_lbl is not None:
            self.api_provider_lbl.setVisible(is_api)
        if hasattr(self, "api_provider_combo") and self.api_provider_combo is not None:
            self.api_provider_combo.setVisible(is_api)
        if hasattr(self, "api_model_lbl") and self.api_model_lbl is not None:
            self.api_model_lbl.setVisible(is_api)
        if hasattr(self, "api_model_combo") and self.api_model_combo is not None:
            self.api_model_combo.setVisible(is_api)
        if hasattr(self, "btn_grab_clean_image") and self.btn_grab_clean_image is not None:
            show_grab = _bridge_grab_image_available() and (self._current_backend() == "bridge")
            self.btn_grab_clean_image.setVisible(show_grab)

    def _preview_base_bgr(self):
        if (
            self.cleaned_preview_bgr is not None
            and hasattr(self, "chk_show_cleaned")
            and self.chk_show_cleaned.isChecked()
        ):
            return self.cleaned_preview_bgr
        return self.crop_bgr

    def _paste_user_texts_from_clipboard(self):
        cb = QApplication.clipboard()
        txt = cb.text() if cb else ""
        if txt and txt.strip():
            self.vision_user_texts_edit.setPlainText(txt.strip())

    def _open_api_settings(self):
        if hasattr(self.main_win, "open_api_translation_settings_dialog"):
            self.main_win.open_api_translation_settings_dialog()
            self._populate_vision_provider_combo()

    def _render_live_preview_full(self):
        pw, ph = self._page_dims()
        return render_items_live_preview_bgr(self._preview_base_bgr(), self.detected_items, self.region_rect, page_w=pw, page_h=ph)

    def _update_vision_preview(self):
        lw = self.vision_preview_lbl.width()
        lh = self.vision_preview_lbl.height()
        max_w = max(240, lw - 16) if lw > 120 else 400
        max_h = max(320, lh - 16) if lh > 120 else 540

        if self.detected_items and self.chk_live_preview.isChecked():
            rendered_bgr = self._render_live_preview_full()
            pix = _bgr_to_qpixmap(rendered_bgr, max_w=max_w, max_h=max_h)
            self.vision_preview_lbl.setPixmap(pix)
            return

        base_pix = _bgr_to_qpixmap(self._preview_base_bgr(), max_w=max_w, max_h=max_h)
        if base_pix.isNull():
            return
        if self.detected_items:
            canvas = QPixmap(base_pix)
            p = QPainter(canvas)
            p.setRenderHint(QPainter.Antialiasing, True)
            pw, ph = float(canvas.width()), float(canvas.height())
            p.setFont(QFont("Arial", 8, QFont.Bold))
            for idx, it in enumerate(self.detected_items, 1):
                enabled = bool(it.get("enabled", True))
                ymin, xmin, ymax, xmax = it.get("box_2d", [0, 0, 10, 10])
                rx = (xmin / 1000.0) * pw
                ry = (ymin / 1000.0) * ph
                rw = max(6.0, ((xmax - xmin) / 1000.0) * pw)
                rh = max(6.0, ((ymax - ymin) / 1000.0) * ph)
                col = QColor(0, 229, 255, 235) if enabled else QColor(148, 163, 184, 150)
                p.setPen(QPen(col, 1.8 if enabled else 1.1, Qt.SolidLine if enabled else Qt.DashLine))
                p.setBrush(QColor(0, 229, 255, 32) if enabled else Qt.NoBrush)
                p.drawRect(int(rx), int(ry), int(rw), int(rh))
                bx_t = max(2, int(rx))
                by_t = max(2, int(ry) - 16)
                p.setPen(Qt.NoPen)
                p.setBrush(col)
                p.drawRoundedRect(bx_t, by_t, 20, 15, 3, 3)
                p.setPen(QColor("#0f172a"))
                p.drawText(bx_t, by_t, 20, 15, Qt.AlignCenter, str(idx))
            p.end()
            self.vision_preview_lbl.setPixmap(canvas)
        else:
            self.vision_preview_lbl.setPixmap(base_pix)

    def _populate_vision_table(self):
        self._table_updating = True
        try:
            self.vision_table.setRowCount(0)
            fonts = list(getattr(self.main_win, "manga_fonts", None) or ["Bahij Nassim"])
            presets = getattr(self.main_win, "manga_presets", None)
            pw, ph = self._page_dims()
            for row, it in enumerate(self.detected_items):
                if not it.get("font_family"):
                    it["font_family"] = resolve_font_for_style(it.get("font_style"), fonts, presets)
                m = compute_item_resolved_metrics(it, self.region_rect, pw, ph)
                it["font_size"] = m["font_pixel_size"]
                it["stretch"] = m["stretch"]
                it["v_stretch"] = m["v_stretch"]
                it["stroke_width"] = m["stroke_width"]
                if m["stroke_color"]:
                    it["stroke_color"] = m["stroke_color"]

                self.vision_table.insertRow(row)
                chk_item = QTableWidgetItem(str(row + 1))
                chk_item.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable)
                chk_item.setCheckState(Qt.Checked if it.get("enabled", True) else Qt.Unchecked)
                self.vision_table.setItem(row, 0, chk_item)

                tip_parts = []
                if it.get("jp"):
                    tip_parts.append(f"الأصل: {it['jp']}")
                if it.get("font_style"):
                    tip_parts.append(f"النمط: {it['font_style']}")
                if it.get("stretch", 100) != 100 or it.get("v_stretch", 100) != 100:
                    tip_parts.append(f"تمدد: {it['stretch']}%×{it['v_stretch']}%")
                if it.get("skew_x"):
                    tip_parts.append(f"ميل X: {it['skew_x']}°")
                if it.get("warp_style", "none") != "none":
                    tip_parts.append(f"تقويس: {it['warp_style']} ({it.get('warp_bend', 0)}%)")
                ar_item = QTableWidgetItem(str(it.get("ar") or ""))
                if tip_parts:
                    ar_item.setToolTip(" | ".join(tip_parts))
                self.vision_table.setItem(row, 1, ar_item)

                f_combo = QComboBox()
                f_combo.addItems(fonts)
                if it["font_family"] in fonts:
                    f_combo.setCurrentText(it["font_family"])
                f_combo.currentTextChanged.connect(lambda txt, r=row: self._on_row_font_changed(r, txt))
                self.vision_table.setCellWidget(row, 2, f_combo)

                fs_item = QTableWidgetItem(str(int(it["font_size"])))
                fs_item.setTextAlignment(Qt.AlignCenter)
                self.vision_table.setItem(row, 3, fs_item)

                ang_item = QTableWidgetItem(f"{float(it.get('angle', 0.0)):.1f}")
                ang_item.setTextAlignment(Qt.AlignCenter)
                self.vision_table.setItem(row, 4, ang_item)

                sw_item = QTableWidgetItem(str(int(it["stroke_width"])))
                sw_item.setTextAlignment(Qt.AlignCenter)
                self.vision_table.setItem(row, 5, sw_item)

                col_hex = str(it.get("text_color") or "#000000")
                col_btn = QPushButton(col_hex)
                col_btn.setMinimumHeight(24)
                col_btn.setStyleSheet(
                    f"background-color: {col_hex}; color: {'#000000' if (QColor(col_hex).red() + QColor(col_hex).green() + QColor(col_hex).blue()) > 380 else '#ffffff'}; border: 1px solid #475569; border-radius: 4px; padding: 1px 4px; font-size: 10px;"
                )
                col_btn.clicked.connect(lambda _=False, r=row: self._pick_row_color(r))
                self.vision_table.setCellWidget(row, 6, col_btn)
        finally:
            self._table_updating = False
        has_enabled = any(it.get("enabled", True) and str(it.get("ar", "")).strip() for it in self.detected_items)
        self.btn_vision_apply.setEnabled(has_enabled)
        self.btn_vision_refine.setEnabled(has_enabled)
        self._update_vision_preview()

    def _on_vision_table_item_changed(self, item):
        if self._table_updating or item is None:
            return
        row, col = item.row(), item.column()
        if not (0 <= row < len(self.detected_items)):
            return
        it = self.detected_items[row]
        if col == 0:
            it["enabled"] = (item.checkState() == Qt.Checked)
        elif col == 1:
            it["ar"] = item.text().strip()
        elif col == 3:
            raw_s = item.text().strip()
            if not raw_s or raw_s in ("0", "تلقائي"):
                it["font_size"] = 0
            else:
                try:
                    it["font_size"] = max(6, min(500, int(round(float(raw_s)))))
                except Exception:
                    it["font_size"] = 0
        elif col == 4:
            try:
                it["angle"] = max(-85.0, min(85.0, float(item.text().strip())))
            except Exception:
                it["angle"] = 0.0
        elif col == 5:
            try:
                sw = max(0, min(40, int(round(float(item.text().strip())))))
                it["stroke_width"] = sw
                it["outline_weight"] = "none" if sw == 0 else (it.get("outline_weight") or "medium")
                if sw > 0 and not it.get("stroke_color"):
                    it["stroke_color"] = "#ffffff"
            except Exception:
                it["stroke_width"] = 0
        has_enabled = any(x.get("enabled", True) and str(x.get("ar", "")).strip() for x in self.detected_items)
        self.btn_vision_apply.setEnabled(has_enabled)
        self.btn_vision_refine.setEnabled(has_enabled)
        self._update_vision_preview()

    def _on_row_font_changed(self, row, font_name):
        if 0 <= row < len(self.detected_items):
            self.detected_items[row]["font_family"] = font_name
            self.detected_items[row]["bold"] = resolve_item_bold(
                {"font_style": self.detected_items[row].get("font_style")}, font_name
            )
            self._update_vision_preview()

    def _pick_row_color(self, row):
        if not (0 <= row < len(self.detected_items)):
            return
        cur = QColor(str(self.detected_items[row].get("text_color") or "#000000"))
        btn = self.vision_table.cellWidget(row, 6)

        def _apply_col(chosen):
            if not chosen or not chosen.isValid() or not (0 <= row < len(self.detected_items)):
                return
            hx = chosen.name().lower()
            self.detected_items[row]["text_color"] = hx
            cell_btn = self.vision_table.cellWidget(row, 6)
            if isinstance(cell_btn, QPushButton):
                fg = "#000000" if (chosen.red() + chosen.green() + chosen.blue()) > 380 else "#ffffff"
                cell_btn.setText(hx)
                cell_btn.setStyleSheet(
                    f"background-color: {hx}; color: {fg}; border: 1px solid #475569; border-radius: 4px; padding: 1px 4px; font-size: 10px;"
                )
            self._update_vision_preview()

        if QuickColorPopup is not None:
            pop = QuickColorPopup(
                cur,
                _apply_col,
                parent=self,
                title="لون النص",
                dialog_title="اختر لون النص",
            )
            pop.popup_at(btn if isinstance(btn, QPushButton) else None)
            return

        chosen = QColorDialog.getColor(cur, self, "اختر لون النص")
        _apply_col(chosen)

    def _delete_selected_vision_row(self):
        rows = sorted({idx.row() for idx in self.vision_table.selectedIndexes()}, reverse=True)
        if not rows:
            return
        for r in rows:
            if 0 <= r < len(self.detected_items):
                self.detected_items.pop(r)
        self._populate_vision_table()

    def _set_busy_ui(self, busy):
        self.btn_vision_analyze.setEnabled(not busy)
        has_items = any(it.get("enabled", True) and str(it.get("ar", "")).strip() for it in self.detected_items)
        self.btn_vision_refine.setEnabled((not busy) and has_items)
        self.btn_vision_apply.setEnabled((not busy) and has_items)
        if hasattr(self, "btn_clean_region"):
            self.btn_clean_region.setEnabled(not busy)
        if hasattr(self, "btn_grab_clean_image"):
            self.btn_grab_clean_image.setEnabled(not busy)
        if hasattr(self, "btn_apply_clean"):
            self.btn_apply_clean.setEnabled((not busy) and (self.cleaned_patch_bgr is not None))
        self.btn_vision_cancel.setVisible(busy)

    def _start_vision_analysis(self):
        if self._vision_worker is not None and self._vision_worker.isRunning():
            return
        backend = self._current_backend()
        api_cfg = api_translator.load_api_translation_config() if api_translator else {}
        sel_prov = self._selected_vision_provider()
        if sel_prov:
            api_cfg["provider"] = sel_prov
        sel_m = self._selected_vision_model()
        if sel_m:
            api_cfg["model"] = sel_m
        self._set_busy_ui(True)
        self.vision_status_lbl.setStyleSheet("color: #fde68a;")
        self.vision_status_lbl.setText("جارٍ تحليل المواضع والتنسيق...")

        user_lines = [ln.strip() for ln in self.vision_user_texts_edit.toPlainText().splitlines() if ln.strip()]
        w = VisionTypesetWorker(
            self.crop_bgr,
            backend=backend,
            api_cfg=api_cfg,
            extra_instructions=self.vision_notes_edit.text().strip(),
            skip_dialogue_bubbles=self.chk_skip_bubbles.isChecked(),
            user_arabic_lines=user_lines,
            allow_fallback_translate=self.chk_fallback_translate.isChecked(),
            parent=self,
        )
        w.statusUpdate.connect(lambda msg: self.vision_status_lbl.setText(msg))
        w.resultReady.connect(self._on_vision_ready)
        w.errorOccurred.connect(self._on_vision_error)
        w.finished.connect(self._on_vision_finished)
        self._vision_worker = w
        w.start()

    def _start_vision_refine(self):
        if (self._vision_worker is not None and self._vision_worker.isRunning()) or not self.detected_items:
            return
        backend = self._current_backend()
        api_cfg = api_translator.load_api_translation_config() if api_translator else {}
        sel_prov = self._selected_vision_provider()
        if sel_prov:
            api_cfg["provider"] = sel_prov
        sel_m = self._selected_vision_model()
        if sel_m:
            api_cfg["model"] = sel_m
        rendered_bgr = self._render_live_preview_full()
        self._set_busy_ui(True)
        self.vision_status_lbl.setStyleSheet("color: #fde68a;")
        self.vision_status_lbl.setText("جارٍ مقارنة المعاينة بالأصل وتحسين التنسيق...")

        w = VisionRefineWorker(
            self.crop_bgr,
            rendered_bgr,
            self.detected_items,
            backend=backend,
            api_cfg=api_cfg,
            extra_instructions=self.vision_notes_edit.text().strip(),
            parent=self,
        )
        w.statusUpdate.connect(lambda msg: self.vision_status_lbl.setText(msg))
        w.resultReady.connect(self._on_vision_ready)
        w.errorOccurred.connect(self._on_vision_error)
        w.finished.connect(self._on_vision_finished)
        self._vision_worker = w
        w.start()

    def _cancel_vision_analysis(self):
        if self._vision_worker is not None and self._vision_worker.isRunning():
            self._vision_worker.cancel()
        if self._clean_worker is not None and self._clean_worker.isRunning():
            self._clean_worker.cancel()
        self.vision_status_lbl.setStyleSheet("color: #fca5a5;")
        self.vision_status_lbl.setText("أُلغيت العملية.")

    def _start_clean_region(self, grab_latest_only=False):
        if (self._clean_worker is not None and self._clean_worker.isRunning()) or (
            self._vision_worker is not None and self._vision_worker.isRunning()
        ):
            return
        backend = self._current_backend()
        api_cfg = api_translator.load_api_translation_config() if api_translator else {}
        sel_prov = self._selected_vision_provider()
        if sel_prov:
            api_cfg["provider"] = sel_prov
        sel_m = self._selected_vision_model()
        if sel_m:
            api_cfg["model"] = sel_m
        self._set_busy_ui(True)
        self.vision_status_lbl.setStyleSheet("color: #fde68a;")
        self.vision_status_lbl.setText(
            "جارٍ سحب آخر صورة من Gemini..." if grab_latest_only else "جارٍ تبييض وتنظيف القصاصة بـ AI..."
        )
        w = CleanRegionWorker(
            self.crop_bgr,
            backend=backend,
            api_cfg=api_cfg,
            extra_instructions=self.vision_notes_edit.text().strip(),
            grab_latest_only=grab_latest_only,
            parent=self,
        )
        w.statusUpdate.connect(lambda msg: self.vision_status_lbl.setText(msg))
        w.imageReady.connect(self._on_clean_ready)
        w.errorOccurred.connect(self._on_clean_error)
        w.finished.connect(self._on_clean_finished)
        self._clean_worker = w
        w.start()

    def _on_clean_ready(self, gen_bgr):
        if gen_bgr is None or getattr(gen_bgr, "size", 0) == 0:
            self._on_clean_error("لم يُعِد النموذج صورة صالحة.")
            return
        pw, ph = self._page_dims()
        x1, y1, x2, y2 = self.region_rect
        touch_edges = set()
        if x1 <= 2:
            touch_edges.add("left")
        if y1 <= 2:
            touch_edges.add("top")
        if x2 >= pw - 2:
            touch_edges.add("right")
        if y2 >= ph - 2:
            touch_edges.add("bottom")

        patch_bgr, alpha_u8 = prepare_clean_region_patch(
            self.crop_bgr,
            gen_bgr,
            feather_px=4,
            match_tone=True,
            touch_edges=touch_edges,
        )
        self.cleaned_raw_bgr = gen_bgr.copy()
        self.cleaned_patch_bgr = patch_bgr
        self.cleaned_alpha_u8 = alpha_u8
        self.cleaned_preview_bgr = composite_patch_preview(self.crop_bgr, patch_bgr, alpha_u8)
        if hasattr(self, "chk_show_cleaned"):
            self.chk_show_cleaned.setVisible(True)
            self.chk_show_cleaned.setChecked(True)
        if hasattr(self, "btn_apply_clean"):
            self.btn_apply_clean.setEnabled(True)
        self._update_vision_preview()
        self.vision_status_lbl.setStyleSheet("color: #86efac;")
        self.vision_status_lbl.setText("جهّزنا القصاصة المبيّضة — اضغط «تطبيق التبييض» لحفظها على طبقة الترميم.")

    def _on_clean_error(self, err_msg):
        self.vision_status_lbl.setStyleSheet("color: #fca5a5;")
        self.vision_status_lbl.setText(f"تعذّر التبييض: {err_msg}")
        QMessageBox.warning(self, "تعذّر التبييض", str(err_msg))

    def _on_clean_finished(self):
        self._clean_worker = None
        self._set_busy_ui(False)

    def _apply_clean_region(self):
        if self.cleaned_patch_bgr is None:
            return
        if hasattr(self.main_win, "apply_ai_clean_region_patch"):
            ok = self.main_win.apply_ai_clean_region_patch(
                self.region_rect,
                self.cleaned_patch_bgr,
                self.cleaned_alpha_u8,
            )
            if ok:
                self.vision_status_lbl.setStyleSheet("color: #86efac;")
                self.vision_status_lbl.setText("طبّقنا التبييض على طبقة الترميم — يمكنك الآن تنزيل النصوص أو إغلاق النافذة.")

    def _on_vision_ready(self, items, _raw):
        fonts = list(getattr(self.main_win, "manga_fonts", None) or ["Bahij Nassim"])
        presets = getattr(self.main_win, "manga_presets", None)
        for it in items:
            if not it.get("font_family"):
                it["font_family"] = resolve_font_for_style(it.get("font_style"), fonts, presets)
        self.detected_items = list(items or [])
        self._populate_vision_table()
        if self.detected_items:
            self.vision_status_lbl.setStyleSheet("color: #86efac;")
            self.vision_status_lbl.setText(f"رصدنا {len(self.detected_items)} موضعًا — راجع المعاينة أو اضغط تحسين ثم تنزيل.")
        else:
            self.vision_status_lbl.setStyleSheet("color: #fde68a;")
            self.vision_status_lbl.setText("لم يرصد النموذج أي نصوص واضحة داخل هذا النطاق.")

    def _on_vision_error(self, err_msg):
        self.vision_status_lbl.setStyleSheet("color: #fca5a5;")
        self.vision_status_lbl.setText(f"تعذّر التحليل: {err_msg}")
        QMessageBox.warning(self, "تعذّر التحليل", str(err_msg))

    def _on_vision_finished(self):
        self._vision_worker = None
        self._set_busy_ui(False)

    def _apply_vision_typeset(self):
        approved = [dict(it) for it in self.detected_items if it.get("enabled", True) and str(it.get("ar", "")).strip()]
        if not approved:
            return
        if hasattr(self.main_win, "apply_ai_vision_typeset_result"):
            self.main_win.apply_ai_vision_typeset_result(self.region_rect, approved)
        self.accept()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "vision_preview_lbl") and self.vision_preview_lbl is not None:
            self._update_vision_preview()

    def closeEvent(self, event):
        if self._vision_worker is not None and self._vision_worker.isRunning():
            self._vision_worker.cancel()
        if self._clean_worker is not None and self._clean_worker.isRunning():
            self._clean_worker.cancel()
        super().closeEvent(event)
