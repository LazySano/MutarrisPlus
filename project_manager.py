# -*- coding: utf-8 -*-
"""
Mutarris Project Manager (مدير مشروع المُطَرِّس بلس للمانغا)
نظام حفظ واسترجاع مشاريع المانغا القابلة للتعديل الكامل:
- حفظ جميع النصوص والخطوط والألوان ومواضع الفقاعات كطبقات حية.
- حفظ أقنعة التبييض والترميم الذكي.
- استقلالية تامة دون قيود ملكية أو برمجيات طرف ثالث (ملف مفتوح وخفيف).
"""

import os
import json
import time
from qt_runtime import USE_QT6

if USE_QT6:
    from PySide6.QtGui import QImage, QColor, QPolygonF
else:
    from PyQt5.QtGui import QImage, QColor, QPolygonF
if USE_QT6:
    from PySide6.QtCore import QPointF
else:
    from PyQt5.QtCore import QPointF

PROJECT_FILENAME = "project.mutarris"
LEGACY_PROJECT_FILENAME = "project.cleanmanga"
MASKS_DIRNAME = ".mutarris_masks"
LEGACY_MASKS_DIRNAME = ".cleanmanga_masks"


def has_chapter_project(chapter_dir):
    """التحقق من وجود ملف مشروع المُطَرِّس بلس في مجلد الفصل"""
    if not chapter_dir or not os.path.isdir(chapter_dir):
        return False
    return (os.path.exists(os.path.join(chapter_dir, PROJECT_FILENAME)) or
            os.path.exists(os.path.join(chapter_dir, LEGACY_PROJECT_FILENAME)))


def get_project_file_path(chapter_dir):
    """إرجاع المسار الكامل لملف المشروع في مجلد الفصل"""
    primary = os.path.join(chapter_dir, PROJECT_FILENAME)
    if os.path.exists(primary):
        return primary
    legacy = os.path.join(chapter_dir, LEGACY_PROJECT_FILENAME)
    if os.path.exists(legacy):
        return legacy
    return primary


def _safe_utf8_text(val):
    """تنظيف أي محارف تالفة (surrogates) في النصوص أو أسماء الملفات لمنع فشل الحفظ بترميز UTF-8"""
    if isinstance(val, str):
        return val.encode("utf-8", errors="replace").decode("utf-8")
    if isinstance(val, list):
        return [_safe_utf8_text(x) for x in val]
    if isinstance(val, dict):
        return {_safe_utf8_text(k): _safe_utf8_text(v) for k, v in val.items()}
    return val


def _json_safe(obj):
    """تحويل متكرر وآمن لكل الأنواع (بما فيها QColor داخل rich_spans وأرقام NumPy) إلى أنواع قابلة للتخزين في JSON."""
    if obj is None or isinstance(obj, (str, int, float, bool)):
        return _safe_utf8_text(obj) if isinstance(obj, str) else obj
    if isinstance(obj, QColor):
        return obj.name()
    try:
        import numpy as np
        if isinstance(obj, np.integer):
            return int(obj)
        if isinstance(obj, np.floating):
            return float(obj)
        if isinstance(obj, np.bool_):
            return bool(obj)
        if isinstance(obj, np.ndarray):
            return _json_safe(obj.tolist())
    except Exception:
        pass
    if isinstance(obj, dict):
        return {_safe_utf8_text(str(k)): _json_safe(v) for k, v in obj.items() if k != "item"}
    if isinstance(obj, (list, tuple, set)):
        return [_json_safe(v) for v in obj]
    return _safe_utf8_text(str(obj))


def _qimage_has_content(qimg, thresh=1):
    """فحص ما إذا كانت صورة QImage تحتوي على بكسلات غير شفافة مع احترام تنسيق الصورة وbytesPerLine."""
    if qimg is None or qimg.isNull():
        return False
    w, h = qimg.width(), qimg.height()
    if w <= 0 or h <= 0:
        return False
    q_argb = qimg if qimg.format() in (QImage.Format_ARGB32, QImage.Format_ARGB32_Premultiplied) else qimg.convertToFormat(QImage.Format_ARGB32)
    bpl = q_argb.bytesPerLine()
    ptr = q_argb.constBits()
    if not USE_QT6:
        ptr.setsize(h * bpl)
    import numpy as np
    raw = np.frombuffer(ptr, np.uint8).reshape((h, bpl))
    arr = raw[:, :w * 4].reshape((h, w, 4))
    return bool(np.any(arr[:, :, 3] >= thresh))


def _pages_have_content(pages_dict):
    """فحص ما إذا كانت بيانات الصفحات تحتوي على أي نصوص أو أشكال أو أقنعة أو صور مضافة."""
    if not isinstance(pages_dict, dict):
        return False
    for pdata in pages_dict.values():
        if not isinstance(pdata, dict):
            continue
        if (
            pdata.get("texts")
            or pdata.get("shapes")
            or pdata.get("bleach_mask_file")
            or pdata.get("inpaint_mask_file")
            or pdata.get("modesty_mask_file")
            or pdata.get("watermarks")
        ):
            return True
    return False


def save_chapter_project(chapter_dir, images_list, texts_history, shapes_history=None,
                         bleach_masks=None, inpaint_layers=None, watermark_images_history=None,
                         extra_meta=None, modesty_layers=None, allow_empty_overwrite=False):
    """
    حفظ كامل حالة الفصل في ملف مشروع محلي قابل للتعديل لاحقًا (project.mutarris)
    مع حفظ الأقنعة النقطية في المجلد الخفي (.mutarris_masks).
    """
    if not chapter_dir or not os.path.isdir(chapter_dir):
        return False, "مجلد الفصل غير صالح."

    shapes_history = shapes_history or {}
    bleach_masks = bleach_masks or {}
    inpaint_layers = inpaint_layers or {}
    modesty_layers = modesty_layers or {}
    watermark_images_history = watermark_images_history or {}

    masks_dir = os.path.join(chapter_dir, MASKS_DIRNAME)
    os.makedirs(masks_dir, exist_ok=True)

    pages_data = {}
    total_texts = 0

    for file_path in images_list:
        fname = os.path.basename(file_path)
        base_stem = _safe_utf8_text(os.path.splitext(fname)[0])

        # 1. تسلسل النصوص المنسقة
        page_texts = texts_history.get(file_path, [])
        serialized_texts = []
        for t in page_texts:
            t_clean = {}
            for k, v in t.items():
                if k == "item":
                    continue
                t_clean[k] = _json_safe(v)
            serialized_texts.append(t_clean)
            total_texts += 1

        # 2. تسلسل أشكال التبييض المتجهة
        page_shapes = shapes_history.get(file_path, [])
        serialized_shapes = []
        for s in page_shapes:
            col = s.get("color", "#ffffff")
            col_str = col.name() if isinstance(col, QColor) else str(col)
            poly_pts = []
            poly = s.get("polygon")
            if poly is not None:
                for pt in poly:
                    poly_pts.append([float(pt.x()), float(pt.y())])
            serialized_shapes.append({"color": col_str, "points": poly_pts})

        # 3. حفظ أقنعة التبييض النقطية ذريًا
        bleach_mask_file = None
        bq = bleach_masks.get(file_path)
        if bq is not None and not bq.isNull() and _qimage_has_content(bq):
            b_fname = f"{base_stem}_bleach.png"
            b_path = os.path.join(masks_dir, b_fname)
            b_tmp = b_path + ".tmp.png"
            q_argb = bq if bq.format() == QImage.Format_ARGB32_Premultiplied else bq.convertToFormat(QImage.Format_ARGB32_Premultiplied)
            if q_argb.save(b_tmp, "PNG"):
                os.replace(b_tmp, b_path)
                bleach_mask_file = b_fname
            elif os.path.exists(b_tmp):
                os.remove(b_tmp)

        # 4. حفظ أقنعة الترميم الذكي ذريًا
        inpaint_mask_file = None
        iq = inpaint_layers.get(file_path)
        if iq is not None and not iq.isNull() and _qimage_has_content(iq):
            i_fname = f"{base_stem}_inpaint.png"
            i_path = os.path.join(masks_dir, i_fname)
            i_tmp = i_path + ".tmp.png"
            q_argb = iq if iq.format() == QImage.Format_ARGB32_Premultiplied else iq.convertToFormat(QImage.Format_ARGB32_Premultiplied)
            if q_argb.save(i_tmp, "PNG"):
                os.replace(i_tmp, i_path)
                inpaint_mask_file = i_fname
            elif os.path.exists(i_tmp):
                os.remove(i_tmp)

        # 4b. حفظ طبقة الستر وتعديل الرسم ذريًا
        modesty_mask_file = None
        mq = modesty_layers.get(file_path)
        if mq is not None and not mq.isNull() and _qimage_has_content(mq):
            m_fname = f"{base_stem}_modesty.png"
            m_path = os.path.join(masks_dir, m_fname)
            m_tmp = m_path + ".tmp.png"
            q_argb = mq if mq.format() == QImage.Format_ARGB32_Premultiplied else mq.convertToFormat(QImage.Format_ARGB32_Premultiplied)
            if q_argb.save(m_tmp, "PNG"):
                os.replace(m_tmp, m_path)
                modesty_mask_file = m_fname
            elif os.path.exists(m_tmp):
                os.remove(m_tmp)

        # 5. الشعارات
        page_wm = watermark_images_history.get(file_path, [])
        serialized_wm = [_json_safe({k: v for k, v in wm.items() if k != "item"}) for wm in page_wm]

        pages_data[fname] = {
            "texts": serialized_texts,
            "shapes": serialized_shapes,
            "bleach_mask_file": bleach_mask_file,
            "inpaint_mask_file": inpaint_mask_file,
            "modesty_mask_file": modesty_mask_file,
            "watermarks": serialized_wm,
        }

    project_payload = {
        "format": "Mutarris_Project",
        "version": "2.0",
        "chapter_name": os.path.basename(chapter_dir),
        "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "total_pages": len(images_list),
        "total_texts": total_texts,
        "pages": pages_data,
        "extra_meta": extra_meta or {}
    }

    proj_file = os.path.join(chapter_dir, PROJECT_FILENAME)
    bak_file = proj_file + ".bak"
    tmp_file = proj_file + ".tmp"
    has_new_content = (total_texts > 0) or _pages_have_content(pages_data)
    try:
        # حماية تلقائية: إنشاء نسخة احتياطية قبل الاستبدال، ومنع مسح تعديلات سابقة بحفظ تلقائي فارغ
        if os.path.exists(proj_file):
            old_data = None
            try:
                with open(proj_file, "r", encoding="utf-8") as f_old:
                    old_data = json.load(f_old)
            except Exception:
                old_data = None
            if isinstance(old_data, dict):
                old_texts = int(old_data.get("total_texts", 0) or 0)
                old_has_content = (old_texts > 0) or _pages_have_content(old_data.get("pages"))
                if old_has_content and (old_texts >= total_texts or not os.path.exists(bak_file)):
                    import shutil
                    shutil.copy2(proj_file, bak_file)
                if old_has_content and not has_new_content and not allow_empty_overwrite:
                    merged_meta = dict(old_data.get("extra_meta") or {})
                    if isinstance(extra_meta, dict):
                        merged_meta.update(extra_meta)
                    preserved_payload = {
                        "format": old_data.get("format", "Mutarris_Project"),
                        "version": old_data.get("version", "2.0"),
                        "chapter_name": old_data.get("chapter_name", os.path.basename(chapter_dir)),
                        "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                        "total_pages": old_data.get("total_pages", len(old_data.get("pages") or {})),
                        "total_texts": old_texts,
                        "pages": old_data.get("pages") or {},
                        "extra_meta": merged_meta,
                    }
                    with open(tmp_file, "w", encoding="utf-8") as f:
                        json.dump(_safe_utf8_text(preserved_payload), f, ensure_ascii=False, indent=2)
                    os.replace(tmp_file, proj_file)
                    return True, "حُفظت بيانات الفصل مع الإبقاء على التعديلات السابقة."

        safe_payload = _safe_utf8_text(project_payload)
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(safe_payload, f, ensure_ascii=False, indent=2)
        os.replace(tmp_file, proj_file)
        return True, f"حُفظ مشروع الفصل ({total_texts} نص منسّق)."
    except Exception as e:
        return False, f"فشل حفظ ملف المشروع: {e}"


def _natural_sort_key(s):
    import re
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", str(s or ""))]


def load_chapter_project(chapter_dir, images_list=None):
    """
    تحميل مشروع الفصل واستعادة كافة النصوص كطبقات حية قابلة للتعديل،
    واسترجاع أقنعة التبييض والترميم.
    """
    proj_file = get_project_file_path(chapter_dir)
    if not os.path.exists(proj_file):
        return None, "ملف المشروع غير موجود في هذا المجلد."

    try:
        with open(proj_file, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        return None, f"تعذرت قراءة ملف المشروع: {e}"

    masks_dir = os.path.join(chapter_dir, MASKS_DIRNAME)
    if not os.path.isdir(masks_dir):
        legacy_masks = os.path.join(chapter_dir, LEGACY_MASKS_DIRNAME)
        if os.path.isdir(legacy_masks):
            masks_dir = legacy_masks
    pages_map = data.get("pages", {})

    # ربط أسماء الملفات بالمسارات الكاملة المفتوحة حاليًّا (مع بديل الاسم الأساسي ثم الترتيب)
    name_to_path = {}
    stem_to_path = {}
    ambiguous_stems = set()
    if images_list:
        for p in images_list:
            bn = os.path.basename(p)
            name_to_path[bn] = p
            name_to_path[_safe_utf8_text(bn)] = p
            stem_l = os.path.splitext(bn)[0].lower()
            if stem_l in stem_to_path and stem_to_path[stem_l] != p:
                ambiguous_stems.add(stem_l)
            else:
                stem_to_path[stem_l] = p
        for st_amb in ambiguous_stems:
            stem_to_path.pop(st_amb, None)

    pos_to_path = {}
    if images_list and pages_map:
        matched_any = any(
            (fn in name_to_path) or (os.path.splitext(fn)[0].lower() in stem_to_path)
            for fn in pages_map.keys()
        )
        if not matched_any:
            sorted_proj_keys = sorted(pages_map.keys(), key=_natural_sort_key)
            for k, fn in enumerate(sorted_proj_keys):
                if k < len(images_list):
                    pos_to_path[fn] = images_list[k]

    restored_texts = {}
    restored_shapes = {}
    restored_bleach_masks = {}
    restored_inpaint_layers = {}
    restored_modesty_layers = {}
    restored_watermarks = {}

    for fname, p_info in pages_map.items():
        stem_l = os.path.splitext(fname)[0].lower()
        fpath = (
            name_to_path.get(fname)
            or stem_to_path.get(stem_l)
            or pos_to_path.get(fname)
            or os.path.join(chapter_dir, fname)
        )

        # استعادة النصوص
        raw_texts = p_info.get("texts", [])
        t_list = []
        for t in raw_texts:
            item_d = dict(t)
            if "color" in item_d and isinstance(item_d["color"], str):
                item_d["color"] = QColor(item_d["color"])
            if "stroke_color" in item_d and isinstance(item_d["stroke_color"], str):
                item_d["stroke_color"] = QColor(item_d["stroke_color"])
            if "stroke2_color" in item_d and isinstance(item_d["stroke2_color"], str):
                item_d["stroke2_color"] = QColor(item_d["stroke2_color"])
            t_list.append(item_d)
        restored_texts[fpath] = t_list

        # استعادة أشكال التبييض
        raw_shapes = p_info.get("shapes", [])
        s_list = []
        for s in raw_shapes:
            pts = [QPointF(pt[0], pt[1]) for pt in s.get("points", [])]
            col = QColor(s.get("color", "#ffffff"))
            s_list.append({"polygon": QPolygonF(pts), "color": col, "item": None})
        restored_shapes[fpath] = s_list

        # استعادة أقنعة التبييض النقطية
        b_file = p_info.get("bleach_mask_file")
        if b_file and os.path.exists(os.path.join(masks_dir, b_file)):
            qimg = QImage(os.path.join(masks_dir, b_file))
            if not qimg.isNull():
                restored_bleach_masks[fpath] = qimg.convertToFormat(QImage.Format_ARGB32_Premultiplied)

        # استعادة أقنعة الترميم الذكي
        i_file = p_info.get("inpaint_mask_file")
        if i_file and os.path.exists(os.path.join(masks_dir, i_file)):
            qimg = QImage(os.path.join(masks_dir, i_file))
            if not qimg.isNull():
                restored_inpaint_layers[fpath] = qimg.convertToFormat(QImage.Format_ARGB32_Premultiplied)

        # استعادة طبقة الستر وتعديل الرسم
        m_file = p_info.get("modesty_mask_file")
        if m_file and os.path.exists(os.path.join(masks_dir, m_file)):
            qimg = QImage(os.path.join(masks_dir, m_file))
            if not qimg.isNull():
                restored_modesty_layers[fpath] = qimg.convertToFormat(QImage.Format_ARGB32_Premultiplied)

        # استعادة الشعارات
        restored_watermarks[fpath] = p_info.get("watermarks", [])

    return {
        "texts_history": restored_texts,
        "shapes_history": restored_shapes,
        "bleach_masks": restored_bleach_masks,
        "inpaint_layers": restored_inpaint_layers,
        "modesty_layers": restored_modesty_layers,
        "watermark_images_history": restored_watermarks,
        "raw_data": data
    }, "تم استرجاع المشروع بنجاح."
