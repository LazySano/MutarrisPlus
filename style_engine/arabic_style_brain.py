# -*- coding: utf-8 -*-
"""
Arabic Style Brain & Distance-Field Solver
Powered strictly by golden_corpus_185_187.json and qt_font_calibration.json:
1. Contextual Role & Font Predictor
2. Retrieval-Guided (k-NN) Arabic Line-Breaker & Subtle Kashida Stylist
3. k-NN Target Size + Pixel-Exact Ink-to-Wall Distance-Field Solver
"""

import os
import re
import json
import math
import sys
import time
from collections import defaultdict

import cv2
import numpy as np

from qt_runtime import USE_QT6

if USE_QT6:
    from PySide6.QtGui import QFont, QFontMetrics, QImage, QPainter, QTextDocument, QColor
else:
    from PyQt5.QtGui import QFont, QFontMetrics, QImage, QPainter, QTextDocument, QColor
if USE_QT6:
    from PySide6.QtCore import Qt
else:
    from PyQt5.QtCore import Qt


USER_MEMORY_PATH = os.path.expanduser("~/.config/Mutarris/user_style_memory.json")
RESTORE_POINT_PATH = os.path.expanduser("~/.config/Mutarris/user_style_memory.restore_point_20261224.json")
CUSTOM_RESTORE_POINT_PATH = os.path.expanduser("~/.config/Mutarris/user_style_memory.restore_point.json")


def _host_cleaner():
    """
    Lazily resolve the host Mutarris module whether running inside `python cleaner.py`
    (__main__) or imported as `cleaner`, avoiding circular imports and duplicate loading.
    """
    mod_c = sys.modules.get("cleaner")
    if mod_c is not None and hasattr(mod_c, "clean_manga_arabic_text"):
        return mod_c
    mod_m = sys.modules.get("__main__")
    if mod_m is not None and hasattr(mod_m, "clean_manga_arabic_text"):
        return mod_m
    root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if root_dir not in sys.path:
        sys.path.insert(0, root_dir)
    import cleaner as _c
    return _c


def render_qt_ink_mask(text, font_family, px_size, lsp_pct, bold=True, stretch=100, v_stretch=100, box_w=700):
    """Render text via QTextDocument and return exact ink crop & dimensions."""
    W, H = max(200, int(box_w + 160)), 1400
    qimg = QImage(W, H, QImage.Format_ARGB32_Premultiplied)
    qimg.fill(Qt.white)

    doc = QTextDocument()
    doc.setDocumentMargin(0)
    doc.setTextWidth(float(box_w))
    t_dict = {
        "text": text,
        "font_family": font_family,
        "font_pixel_size": int(max(1, round(px_size))),
        "bold": bool(bold),
        "italic": False,
        "line_spacing": int(round(lsp_pct)),
        "letter_spacing": 0,
        "stretch": int(round(stretch)),
        "v_stretch": int(round(v_stretch)),
        "alignment": int(Qt.AlignCenter),
        "color": QColor(0, 0, 0),
    }
    _host_cleaner()._apply_text_dict_to_document(doc, t_dict, text)

    line_widths = []
    blk = doc.begin()
    while blk.isValid():
        lay = blk.layout()
        if lay is not None:
            for li in range(lay.lineCount()):
                ln = lay.lineAt(li)
                if ln.isValid():
                    line_widths.append(float(ln.naturalTextWidth()))
        blk = blk.next()

    p = QPainter(qimg)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setRenderHint(QPainter.TextAntialiasing, True)
    p.scale(1.0, float(v_stretch) / 100.0)
    doc.drawContents(p)
    p.end()

    ptr = qimg.bits()
    if not USE_QT6:
        ptr.setsize(H * W * 4)
    arr = np.frombuffer(ptr, np.uint8).reshape((H, W, 4))
    gray = cv2.cvtColor(arr, cv2.COLOR_BGRA2GRAY)
    ink_full = (gray < 190).astype(np.uint8) * 255
    iy, ix = np.where(ink_full > 0)
    if len(ix) == 0:
        return None, 0.0, 0.0, line_widths, 0.0, 0.0
    x1, x2 = int(ix.min()), int(ix.max())
    y1, y2 = int(iy.min()), int(iy.max())
    crop = ink_full[y1:y2 + 1, x1:x2 + 1]
    return crop, float(x2 - x1 + 1), float(y2 - y1 + 1), line_widths, float(x1 + x2) / 2.0, float(y1 + y2) / 2.0


def inspect_bubble_mask_1200(lobe_mask_1200, raw_shape="oval"):
    """
    Compute solidity, circularity, and convexity defect counts on a 1200px binary mask,
    refining oval vs wavy/jagged shout classification.
    """
    cnts, _ = cv2.findContours(lobe_mask_1200, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not cnts:
        return raw_shape, 1.0, 1.0, 0, 0
    cm_raw = max(cnts, key=cv2.contourArea)
    solid = np.zeros_like(lobe_mask_1200)
    cv2.drawContours(solid, [cm_raw], -1, 255, -1)
    cnts2, _ = cv2.findContours(solid, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not cnts2:
        return raw_shape, 1.0, 1.0, 0, 0
    cm = max(cnts2, key=cv2.contourArea)
    area = max(1.0, cv2.contourArea(cm))
    perim = max(1.0, cv2.arcLength(cm, True))
    circularity = (4.0 * math.pi * area) / (perim * perim)
    hull_pts = cv2.convexHull(cm)
    solidity = area / max(1.0, cv2.contourArea(hull_pts))
    hull = cv2.convexHull(cm, returnPoints=False)
    deep_defects, med_defects = 0, 0
    try:
        defects = cv2.convexityDefects(cm, hull)
        if defects is not None:
            for row in defects.reshape(-1, 4):
                depth_px = float(row[3]) / 256.0
                if depth_px >= 3.0:
                    deep_defects += 1
                if depth_px >= 1.3:
                    med_defects += 1
    except cv2.error:
        pass

    b_shape = raw_shape
    is_jagged_or_wavy = (solidity < 0.885) or (deep_defects >= 6 and med_defects >= 9 and solidity < 0.96)
    if b_shape == "shout" and not is_jagged_or_wavy:
        b_shape = "oval"
    elif b_shape == "oval" and is_jagged_or_wavy:
        b_shape = "shout"
    return b_shape, round(circularity, 3), round(solidity, 3), int(deep_defects), int(med_defects)


def build_mask_from_poly_1200(poly_pts, orig_bbox, img_w, img_h):
    """
    Rasterize a Mutarris bubble polygon (or fallback ellipse/rect from orig_bbox) onto a canonical
    page mask scaled to height=1200px and return (mask_1200, w_1200, 1200, scale_from_page_to_1200).
    """
    h_img = max(1.0, float(img_h or 1200.0))
    w_img = max(1.0, float(img_w or 764.0))
    to_1200 = 1200.0 / h_img
    w_1200 = max(64, int(round(w_img * to_1200)))
    h_1200 = 1200
    mask = np.zeros((h_1200, w_1200), dtype=np.uint8)
    if poly_pts and len(poly_pts) >= 4:
        arr = np.round(np.array(poly_pts, dtype=np.float32) * to_1200).astype(np.int32).reshape(-1, 1, 2)
        arr[:, 0, 0] = np.clip(arr[:, 0, 0], 0, w_1200 - 1)
        arr[:, 0, 1] = np.clip(arr[:, 0, 1], 0, h_1200 - 1)
        cv2.fillPoly(mask, [arr], 255)
    elif orig_bbox and len(orig_bbox) == 4:
        bx, by, bw, bh = [float(v) * to_1200 for v in orig_bbox]
        cx_i = int(np.clip(round(bx + bw / 2.0), 0, w_1200 - 1))
        cy_i = int(np.clip(round(by + bh / 2.0), 0, h_1200 - 1))
        rx_i = max(8, int(round(bw / 2.0)))
        ry_i = max(8, int(round(bh / 2.0)))
        cv2.ellipse(mask, (cx_i, cy_i), (rx_i, ry_i), 0, 0, 360, 255, -1)
    return mask, w_1200, h_1200, to_1200


ARABIC_NO_END_LINE_PARTICLES = {
    "في", "من", "إلى", "الى", "عن", "على", "مع", "يا", "لا", "ما", "لم", "لن",
    "قد", "هل", "بل", "أو", "او", "أم", "ام", "أن", "ان", "إن", "كي", "لو",
    "ذا", "ذو", "ذي", "هذه", "هذا", "تلك", "ذلك", "الذي", "التي", "الذين",
    "كل", "غير", "بين", "عند", "نحو", "ضد", "دون", "فوق", "تحت", "قبل", "بعد",
    "مثل", "سوى", "حتى", "منذ", "ربما", "كأن", "كان", "كانت", "ليس", "ليست",
    "ولم", "ولا", "وما", "وفي", "ومن", "وإلى", "وعلى", "بأن", "لأن", "كما",
    "فقد", "وقد", "ثم", "أي", "اي", "ألا", "إلا", "الا",
}


def _strip_diacritics_punct(w):
    s = re.sub(r"[\u064B-\u065F\u0670\u0640]", "", w)
    return re.sub(r"[،,\.\!\؟\?\:\;\-\"\'\(\)\[\]«»…]", "", s).strip()


class ArabicStyleBrain:
    """Style cloning engine backed by pixel-exact golden corpus, Qt calibration & continuous user learning."""

    def __init__(self, corpus_path=None, calib_path=None, user_memory_path=None):
        candidates = []
        if getattr(sys, "frozen", False):
            exe_dir = os.path.dirname(sys.executable)
            candidates.append(os.path.join(exe_dir, "style_engine"))
            meipass = getattr(sys, "_MEIPASS", "")
            if meipass:
                candidates.append(os.path.join(meipass, "style_engine"))
        candidates.append(os.path.dirname(os.path.abspath(__file__)))
        base = candidates[0]
        for cand in candidates:
            if os.path.isdir(cand) and os.path.exists(os.path.join(cand, "qt_font_calibration.json")):
                base = cand
                break
        self.corpus_path = corpus_path or os.path.join(base, "golden_corpus_185_187.json")
        self.calib_path = calib_path or os.path.join(base, "qt_font_calibration.json")
        self.user_memory_path = user_memory_path or USER_MEMORY_PATH

        with open(self.corpus_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        self.base_records = data.get("records", [])

        with open(self.calib_path, "r", encoding="utf-8") as f:
            self.base_calib = json.load(f)

        self.user_records = []
        self.next_batch_id = 1
        self._load_user_memory()
        self._rebuild_active_state()

    def _load_user_memory(self):
        self.user_records = []
        self.next_batch_id = 1
        if not self.user_memory_path or not os.path.exists(self.user_memory_path):
            return
        try:
            with open(self.user_memory_path, "r", encoding="utf-8") as f:
                udata = json.load(f)
            if isinstance(udata, dict):
                self.user_records = list(udata.get("records", []) or [])
                self.next_batch_id = max(
                    [int(r.get("batch_id", 0)) for r in self.user_records] + [0]
                ) + 1
        except Exception as e:
            print(f"Warning: failed loading user_style_memory: {e}")

    def _save_user_memory(self):
        if not self.user_memory_path:
            return
        os.makedirs(os.path.dirname(self.user_memory_path), exist_ok=True)
        tmp_path = self.user_memory_path + ".tmp"
        payload = {
            "version": 1,
            "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "next_batch_id": self.next_batch_id,
            "total_learned": len(self.user_records),
            "records": self.user_records,
        }
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, self.user_memory_path)

    def _rebuild_active_state(self):
        """Merge base corpus with user's approved style memory and refresh dynamic font calibration."""
        self.records = list(self.base_records) + list(self.user_records)
        self.calib = {k: dict(v) for k, v in self.base_calib.items()}

        # Gently update calibration from user's own approved pages when >= 3 samples exist for a font
        by_user_font = defaultdict(list)
        for r in self.user_records:
            if r.get("font"):
                by_user_font[r["font"]].append(r)

        for fam, u_recs in by_user_font.items():
            if len(u_recs) < 3:
                continue
            cal = dict(self.calib.get(fam, {
                "resolved_qt_family": fam,
                "samples_enclosed": 0,
                "px_per_pt": 0.985,
                "qt_line_spacing_pct": 80,
                "default_lead_ratio": 1.25,
                "natural_h_ratio": 1.55,
                "default_bold": (fam == "Bahij Nassim"),
                "default_hscale": 100,
                "default_vscale": 100,
            }))
            recent = u_recs[-30:]
            cal["default_bold"] = bool(np.mean([bool(r.get("bold", True)) for r in recent]) >= 0.5)
            hscs = [float(r["hscale"]) for r in recent if r.get("hscale", 0) > 0]
            if hscs:
                cal["default_hscale"] = int(round(float(np.median(hscs))))
            vscs = [float(r["vscale"]) for r in recent if r.get("vscale", 0) > 0]
            if vscs:
                cal["default_vscale"] = int(round(float(np.median(vscs))))
            lsps = [int(r["line_spacing_pct"]) for r in recent if r.get("line_spacing_pct")]
            if lsps:
                med_u_lsp = float(np.median(lsps))
                alpha = min(0.95, len(recent) / 10.0)
                base_lsp = float(cal.get("qt_line_spacing_pct", med_u_lsp))
                cal["qt_line_spacing_pct"] = int(round(alpha * med_u_lsp + (1.0 - alpha) * base_lsp))
            cal["user_samples"] = len(u_recs)
            self.calib[fam] = cal

        self.default_pt_by_font = {}
        by_f = defaultdict(list)
        for r in self.records:
            by_f[r["font"]].append(r["font_size_pt"])
        for fam, pts in by_f.items():
            u_pts = [float(r["font_size_pt"]) for r in by_user_font.get(fam, []) if r.get("font_size_pt", 0) > 0]
            if len(u_pts) >= 5:
                self.default_pt_by_font[fam] = float(np.median(u_pts[-40:]))
            else:
                self.default_pt_by_font[fam] = float(np.median(pts))

    def record_approved_samples(self, samples, batch_label=""):
        """
        Persist newly approved/exported bubbles into user_style_memory.json and update k-NN & calib.
        Deduplicates by (page_key, flat_text) so changing a bubble's font cleanly updates its record.
        Returns (added_count, updated_count, total_user_count).
        """
        if not samples:
            return 0, 0, len(self.user_records)

        existing_idx = {}
        for i, r in enumerate(self.user_records):
            key = (str(r.get("page_key", "")), " ".join(str(r.get("text", "")).split()))
            existing_idx[key] = i

        bid = int(self.next_batch_id)
        ts = time.strftime("%Y-%m-%dT%H:%M:%S")
        added, updated = 0, 0

        for s in samples:
            txt = (s.get("text") or "").strip()
            fam = (s.get("font") or "").strip()
            if not txt or not fam:
                continue
            flat = " ".join(txt.split())
            pkey = str(s.get("page_key", ""))
            lines = [l.strip() for l in txt.splitlines() if l.strip()] or [flat]
            words = flat.split()

            rec = {
                "source": "user_approved",
                "chapter": "user",
                "batch_id": bid,
                "batch_label": str(batch_label or "حفظ نهائي"),
                "timestamp": ts,
                "page_key": pkey,
                "text": txt,
                "lines": lines,
                "line_count": len(lines),
                "word_count": len(words),
                "has_kashida": ("ـ" in txt),
                "font": fam,
                "font_size_pt": round(float(s.get("font_size_pt", 21.0)), 2),
                "bold": bool(s.get("bold", True)),
                "hscale": float(s.get("hscale", 100.0)),
                "vscale": float(s.get("vscale", 100.0)),
                "line_spacing_pct": int(s.get("line_spacing_pct", 80)),
                "rotation": float(s.get("rotation", 0.0)),
                "is_inverted": bool(s.get("is_inverted", False)),
                "is_screentone": bool(s.get("is_screentone", False)),
                "bubble_shape": str(s.get("bubble_shape", "oval")),
                "circularity": float(s.get("circularity", 0.75)),
                "solidity": float(s.get("solidity", 0.95)),
                "area_1200": round(float(s.get("area_1200", 14000.0)), 1),
                "aspect_hw": round(float(s.get("aspect_hw", 1.15)), 3),
                "min_wall_dist": round(float(s.get("min_wall_dist", 6.5)), 2),
                "offset_x_rel": round(float(s.get("offset_x_rel", 0.0)), 4),
                "offset_y_rel": round(float(s.get("offset_y_rel", -0.01)), 4),
                "measured_wall": bool(s.get("measured_wall", False)),
                "measured_offset": bool(s.get("measured_offset", False)),
            }
            dkey = (pkey, flat)
            if dkey in existing_idx:
                self.user_records[existing_idx[dkey]] = rec
                updated += 1
            else:
                existing_idx[dkey] = len(self.user_records)
                self.user_records.append(rec)
                added += 1

        if added > 0 or updated > 0:
            self.next_batch_id = bid + 1
            self._rebuild_active_state()
            self._save_user_memory()
        return added, updated, len(self.user_records)

    def undo_last_learned_batch(self):
        """Remove all samples from the latest learned batch."""
        if not self.user_records:
            return 0, ""
        last_bid = max(int(r.get("batch_id", 0)) for r in self.user_records)
        removed = [r for r in self.user_records if int(r.get("batch_id", 0)) == last_bid]
        last_lbl = removed[0].get("batch_label", "") if removed else ""
        self.user_records = [r for r in self.user_records if int(r.get("batch_id", 0)) != last_bid]
        self._rebuild_active_state()
        self._save_user_memory()
        return len(removed), str(last_lbl)

    def _resolve_restore_point_path(self, restore_path=None):
        if restore_path:
            return restore_path
        if CUSTOM_RESTORE_POINT_PATH and os.path.exists(CUSTOM_RESTORE_POINT_PATH):
            return CUSTOM_RESTORE_POINT_PATH
        return RESTORE_POINT_PATH

    def has_restore_point(self, restore_path=None):
        rp = self._resolve_restore_point_path(restore_path)
        return bool(rp and os.path.exists(rp))

    def get_restore_point_info(self, restore_path=None):
        """Return (exists, record_count, date_str) for the active restore point."""
        rp = self._resolve_restore_point_path(restore_path)
        if not rp or not os.path.exists(rp):
            return False, 0, ""
        try:
            with open(rp, "r", encoding="utf-8") as f:
                udata = json.load(f)
            if not isinstance(udata, dict):
                return False, 0, ""
            recs = udata.get("records", []) or []
            raw_ts = str(udata.get("updated_at") or "").strip()
            if len(raw_ts) >= 10:
                date_str = raw_ts[:10]
            else:
                date_str = time.strftime("%Y-%m-%d", time.localtime(os.path.getmtime(rp)))
            return True, len(recs), date_str
        except Exception:
            return False, 0, ""

    def save_restore_point(self, restore_path=None):
        """Save current user style memory as the active safety restore point."""
        rp = restore_path or CUSTOM_RESTORE_POINT_PATH
        if not rp:
            return False, 0, ""
        os.makedirs(os.path.dirname(rp), exist_ok=True)
        tmp_path = rp + ".tmp"
        now_ts = time.strftime("%Y-%m-%dT%H:%M:%S")
        payload = {
            "version": 1,
            "updated_at": now_ts,
            "next_batch_id": self.next_batch_id,
            "total_learned": len(self.user_records),
            "records": self.user_records,
        }
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, rp)
        return True, len(self.user_records), now_ts[:10]

    def restore_to_baseline(self, restore_path=None):
        """Restore user_style_memory.json strictly back to the active saved restore point."""
        rp = self._resolve_restore_point_path(restore_path)
        if not rp or not os.path.exists(rp):
            return False, 0, 0
        prev_count = len(self.user_records)
        with open(rp, "r", encoding="utf-8") as f:
            udata = json.load(f)
        if not isinstance(udata, dict):
            return False, 0, prev_count
        self.user_records = list(udata.get("records", []) or [])
        self.next_batch_id = max(
            [int(r.get("batch_id", 0)) for r in self.user_records] + [0]
        ) + 1
        self._rebuild_active_state()
        self._save_user_memory()
        return True, len(self.user_records), prev_count

    def get_learning_stats(self):
        """Return (base_count, user_count, num_batches, last_label)."""
        batches = {}
        for r in self.user_records:
            batches[int(r.get("batch_id", 0))] = str(r.get("batch_label", ""))
        last_lbl = batches[max(batches.keys())] if batches else ""
        return len(self.base_records), len(self.user_records), len(batches), last_lbl

    def predict_font_and_style(self, flat_text, bubble_geom):
        """
        Predict font family, bold, hscale, vscale, rotation, stroke, and line spacing
        from clean flat text & real bubble geometry.
        """
        b_shape = bubble_geom.get("bubble_shape", "oval")
        is_inv = bool(bubble_geom.get("is_inverted", False))
        is_screentone = bool(bubble_geom.get("is_screentone", False))
        solidity = float(bubble_geom.get("solidity", 0.95))
        cbw = float(bubble_geom.get("core_bw", 100.0))
        cbh = float(bubble_geom.get("core_bh", 100.0))
        aspect_hw = cbh / max(1.0, cbw)
        words = flat_text.split()
        wc = len(words)

        rotation = 0.0
        has_white_stroke = False
        white_stroke_px_1200 = 0.0
        override_stretch = None

        if is_inv:
            fam = "Lyon Arabic Display"
        elif is_screentone:
            fam = "Hacen Extender X4 Deeper"
            has_white_stroke = True
            white_stroke_px_1200 = 0.82
        elif b_shape == "box":
            is_card = (
                bool(re.search(r"\d+\s*(?:عامًا|عاما|سنة)", flat_text))
                or (cbw / max(1.0, cbh) >= 1.9 and wc <= 10)
            )
            fam = "Hacen Extender X4 Deeper" if is_card else "Bahij Nassim"
        elif aspect_hw >= 2.3 and wc == 1 and (
            "..." in flat_text or "…" in flat_text or any(k in flat_text for k in ("فو", "هو", "آه", "أف", "تنهد"))
        ):
            fam = "A Nafis"
            rotation = -77.0
        elif b_shape == "shout":
            if wc == 1 and "!" not in flat_text:
                fam = "A Nafis"
            elif any(t in flat_text for t in ("!", "؟!", "حذار")) or solidity < 0.86:
                fam = "DG 3asomy"
                if wc == 1 and aspect_hw >= 1.10:
                    override_stretch = 80
            else:
                fam = "Bahij Nassim"
        elif ((flat_text.startswith("(") and flat_text.endswith(")"))
              or (wc == 1 and ("..." in flat_text or "…" in flat_text) and "!" not in flat_text)
              or (wc == 1 and "!" not in flat_text and (cbw * cbh) < 5200.0)):
            fam = "A Nafis"
        elif wc <= 2 and (flat_text.endswith("؟!") or flat_text.endswith("!")) and (cbw * cbh) < 9500.0:
            fam = "DG 3asomy"
            if wc == 1 and aspect_hw >= 1.10:
                override_stretch = 80
        else:
            fam = "Bahij Nassim"

        # Learned user font preference (confident k-NN over user's own approved pages)
        learned_fam = self._predict_user_font_vote(
            flat_text, b_shape, is_inv, is_screentone, wc, cbw, cbh, solidity
        )
        if learned_fam:
            fam = learned_fam
            if fam != "DG 3asomy":
                override_stretch = None

        # Check glyph coverage in Qt! Never allow missing-glyph tofu boxes (□)
        test_font = QFont(fam)
        test_font.setBold(bool(self.calib.get(fam, {}).get("default_bold", fam == "Bahij Nassim")))
        test_font.setPixelSize(24)
        fm_chk = QFontMetrics(test_font)
        has_missing = False
        for ch in flat_text:
            if ch.isspace():
                continue
            if not fm_chk.inFont(ch):
                has_missing = True
                break
        # Also check Arabic Lam-Alif ligature (U+FEFB) — some fonts like A Nafis lack it in Qt
        if not has_missing and any(lig in flat_text for lig in ("لا", "لأ", "لإ", "لآ")):
            if not fm_chk.inFont("\ufefb") or fam == "A Nafis":
                has_missing = True
        if has_missing:
            fam = "Bahij Nassim"
            override_stretch = None

        cal = self.calib.get(fam, self.calib.get("Bahij Nassim", {}))
        return {
            "font_family": fam,
            "bold": bool(cal.get("default_bold", fam == "Bahij Nassim")),
            "stretch": int(override_stretch if override_stretch is not None else cal.get("default_hscale", 100)),
            "v_stretch": int(cal.get("default_vscale", 100)),
            "line_spacing": int(cal.get("qt_line_spacing_pct", 80)),
            "px_per_pt": float(cal.get("px_per_pt", 0.985)),
            "rotation": rotation,
            "is_inverted": is_inv,
            "is_screentone": is_screentone,
            "has_white_stroke": has_white_stroke,
            "white_stroke_px_1200": white_stroke_px_1200,
        }

    @staticmethod
    def _text_mood_flags(txt):
        s = (txt or "").strip()
        return (
            ("؟!" in s or "!؟" in s),
            ("!" in s),
            ("..." in s or "…" in s),
            (s.startswith("(") and s.endswith(")")),
        )

    def _predict_user_font_vote(self, flat_text, bubble_shape, is_inverted, is_screentone, word_count, cbw, cbh, solidity):
        """
        Learn font family selection from user_approved memory via weighted k-NN voting.
        Only overrides the rule-based prior when user memory has strong, consistent local consensus.
        """
        if len(self.user_records) < 12:
            return None
        aspect_hw = cbh / max(1.0, cbw)
        area_1200 = max(400.0, cbw * cbh)
        q_qe, q_ex, q_el, q_pr = self._text_mood_flags(flat_text)

        scored = []
        for r in self.user_records:
            rfam = r.get("font")
            if not rfam:
                continue
            if abs(float(r.get("rotation", 0.0))) >= 25.0:
                continue
            r_inv = bool(r.get("is_inverted", False))
            r_st = bool(r.get("is_screentone", False))
            r_shape = str(r.get("bubble_shape", "oval"))
            r_wc = max(1, int(r.get("word_count", 1)))
            r_asp = max(0.2, float(r.get("aspect_hw", 1.15)))
            r_area = max(400.0, float(r.get("area_1200", 14000.0)))
            r_sol = float(r.get("solidity", 0.95))
            r_qe, r_ex, r_el, r_pr = self._text_mood_flags(r.get("text", ""))

            d = (
                (0.0 if r_inv == is_inverted else 4.5)
                + (0.0 if r_st == is_screentone else 4.5)
                + (0.0 if r_shape == bubble_shape else 2.2)
                + abs(math.log1p(word_count) - math.log1p(r_wc)) * 1.6
                + abs(math.log(max(0.2, aspect_hw)) - math.log(r_asp)) * 2.1
                + abs(math.log(area_1200) - math.log(r_area)) * 0.85
                + abs(solidity - r_sol) * 2.5
                + (0.0 if r_qe == q_qe else 0.75)
                + (0.0 if r_ex == q_ex else 0.45)
                + (0.0 if r_el == q_el else 0.45)
                + (0.0 if r_pr == q_pr else 0.90)
            )
            bid = int(r.get("batch_id", 1))
            recency_mul = 0.82 if (self.next_batch_id - 1 - bid) <= 1 else 0.94
            d *= recency_mul
            scored.append((d, rfam))

        if not scored:
            return None
        scored.sort(key=lambda x: x[0])
        top = scored[:9]

        votes = defaultdict(float)
        close_counts = defaultdict(int)
        for d, rfam in top:
            w = 1.0 / (0.20 + d * d)
            votes[rfam] += w
            if d <= 2.3:
                close_counts[rfam] += 1

        total_w = sum(votes.values()) or 1.0
        best_fam, best_w = max(votes.items(), key=lambda x: x[1])
        share = best_w / total_w
        if share >= 0.60 and close_counts.get(best_fam, 0) >= 3:
            return best_fam
        return None

    def _retrieve_neighbors(self, font_family, bubble_shape, word_count, core_bw, core_bh, line_count=None, k=15):
        """Weighted k-NN retrieval from golden corpus (prioritizing matured chapters)."""
        aspect_hw = core_bh / max(1.0, core_bw)
        area_1200 = core_bw * core_bh
        scored = []
        for r in self.records:
            if abs(r.get("rotation", 0.0)) >= 20.0:
                continue
            d = (
                abs(r["word_count"] - word_count) * 1.4
                + abs(math.log(max(0.2, aspect_hw)) - math.log(max(0.2, r["aspect_hw"]))) * 3.6
                + abs(math.log(max(400.0, area_1200)) - math.log(max(400.0, r["area_1200"]))) * 1.0
                + (0.0 if r["font"] == font_family else 1.2)
                + (0.0 if r["bubble_shape"] == bubble_shape else 1.0)
            )
            if line_count is not None:
                d += abs(r["line_count"] - line_count) * 0.85
            ch = str(r.get("chapter", ""))
            if r.get("source") == "user_approved":
                bid = int(r.get("batch_id", 1))
                is_newest = (self.next_batch_id - 1 - bid) <= 1
                d *= (0.68 if is_newest else 0.75)
            elif ch == "187":
                d *= 0.82
            elif ch == "186":
                d *= 0.92
            elif ch == "185":
                d *= 1.18
            scored.append((d, r))
        scored.sort(key=lambda x: x[0])
        return scored[:k]

    def _estimate_target_pt(self, neighbors, font_family, word_count):
        if not neighbors:
            return self.default_pt_by_font.get(font_family, 21.5)
        same_font = [(d, r) for d, r in neighbors if r["font"] == font_family]
        use = same_font[:10] if len(same_font) >= 3 else neighbors[:10]
        w_sum, v_sum = 0.0, 0.0
        for d, r in use:
            w = 1.0 / (0.25 + d * d)
            w_sum += w
            v_sum += w * float(r["font_size_pt"])
        est = v_sum / max(1e-6, w_sum)
        # Keep font size within a broad authentic sanity range while honoring user learning
        user_same = [r for _, r in use if r.get("source") == "user_approved" and r.get("font") == font_family]
        if font_family == "Bahij Nassim":
            if len(user_same) >= 3:
                est = max(14.5, min(34.0, est))
            else:
                est = max(17.5, min(26.5, est))
        else:
            est = max(12.5, min(44.0, est))
        return est

    def break_and_style_lines(self, flat_text, bubble_geom, style_info):
        """
        Retrieval-guided DP line partitioner coupled with achievable font-size harmony
        and subtle authentic kashida balancing.
        """
        protected = flat_text.replace("ـ-", "__TATWEEL_HYPHEN__")
        clean = _host_cleaner().clean_manga_arabic_text(protected).replace("__TATWEEL_HYPHEN__", "ـ-")
        raw_words = clean.split()
        fam = style_info["font_family"]
        b_shape = bubble_geom.get("bubble_shape", "oval")
        cbx, cby, cbw, cbh = bubble_geom["core_bbox"]
        ccx, ccy = bubble_geom["core_center"]
        cpoly = bubble_geom.get("core_poly")

        # Split hyphenated tokens in narrow bubbles so names/stutters (ساكاتا-هان, حَـ-حَذارِ) can wrap cleanly
        words = []
        join_no_space_prev = []  # True if words[i] was attached to words[i-1] with no space
        if cbw < 92.0:
            for tok in raw_words:
                if "-" in tok and not tok.startswith("-") and not tok.endswith("-"):
                    parts = tok.split("-")
                    if len(parts) == 2 and parts[0] and parts[1]:
                        words.append(parts[0] + "-")
                        join_no_space_prev.append(False)
                        words.append(parts[1])
                        join_no_space_prev.append(True)
                        continue
                words.append(tok)
                join_no_space_prev.append(False)
        else:
            words = raw_words
            join_no_space_prev = [False] * len(words)

        N = len(words)
        if N <= 1:
            return clean, 1, self.default_pt_by_font.get(fam, 22.0)

        neighbors = self._retrieve_neighbors(fam, b_shape, len(raw_words), cbw, cbh, line_count=None, k=15)
        target_pt = self._estimate_target_pt(neighbors, fam, len(raw_words))

        # Weighted distribution over line counts K from retrieved neighbors
        k_weights = defaultdict(float)
        for d, r in neighbors:
            w = 1.0 / (0.3 + d * d)
            k_weights[min(N, max(1, int(r["line_count"])))] += w
        total_kw = sum(k_weights.values()) or 1.0
        k_probs = {kk: vv / total_kw for kk, vv in k_weights.items()}
        K_star = max(k_probs.items(), key=lambda x: x[1])[0] if k_probs else max(1, min(N, int(round(N / 2.2))))

        # Exact word widths at 24px reference
        ref_font = QFont(fam)
        ref_font.setBold(style_info["bold"])
        ref_font.setStretch(style_info["stretch"])
        ref_font.setPixelSize(24)
        fm = QFontMetrics(ref_font)
        word_ws = [max(1.0, float(fm.horizontalAdvance(w))) for w in words]
        space_w = max(1.0, float(fm.horizontalAdvance(" ")))
        total_w = sum(word_ws) + space_w * max(0, sum(1 for f in join_no_space_prev[1:] if not f))
        clean_toks = [_strip_diacritics_punct(w) for w in words]

        pref_w = [0.0] * (N + 1)
        pref_spaces = [0] * (N + 1)
        for i in range(N):
            pref_w[i + 1] = pref_w[i] + word_ws[i]
            pref_spaces[i + 1] = pref_spaces[i] + (0 if join_no_space_prev[i] else 1)

        min_k = max(1, K_star - 2)
        max_k = min(N, K_star + 3)
        aspect_hw = cbh / max(1.0, cbw)
        if cbw < 85.0 and N >= 4:
            max_k = min(N, max(max_k, N))
            min_k = max(min_k, min(N, max(2, int(math.ceil(N / 2.0)))))
        elif b_shape == "box" and cbw / max(1.0, cbh) >= 1.8:
            min_k = 1
        elif aspect_hw < 1.05 and N >= 4:
            min_k = max(1, min(min_k, 3))
        elif N >= 3 and aspect_hw >= 1.2:
            min_k = max(min_k, 2)

        px_per_pt = style_info["px_per_pt"]
        lsp_pct = style_info["line_spacing"]
        nat_h_ratio = float(self.calib.get(fam, {}).get("natural_h_ratio", 1.54))
        line_step_ratio = nat_h_ratio * (lsp_pct / 100.0)

        def _join_slice(lo_i, hi_i):
            out_s = words[lo_i]
            for idx_w in range(lo_i + 1, hi_i):
                out_s += ("" if join_no_space_prev[idx_w] else " ") + words[idx_w]
            return out_s

        candidates = []
        for K in range(min_k, max_k + 1):
            raw_factors = []
            chords_1200 = []
            for li in range(K):
                if K == 1:
                    u = 0.0
                elif aspect_hw < 1.0:
                    u = -0.56 + 1.12 * (li + 0.5) / K
                else:
                    u = -0.78 + 1.56 * (li + 0.5) / K
                if b_shape == "box":
                    cf = 0.95
                    cw_1200 = cbw * 0.88
                else:
                    y_v = ccy + u * (cbh * 0.36)
                    cw_1200 = _host_cleaner().compute_polygon_chord_width(
                        cpoly, y_v, cbx, cbw, cby, cbh, b_shape, center_x=ccx
                    )
                    poly_f = max(0.38, min(1.0, cw_1200 / max(1.0, cbw)))
                    oval_f = 0.58 + 0.42 * math.sqrt(max(0.0, 1.0 - u * u))
                    cf = 0.55 * poly_f + 0.45 * oval_f
                raw_factors.append(cf)
                chords_1200.append(cw_1200)

            sum_f = sum(raw_factors) or 1.0
            targets = [total_w * (f / sum_f) for f in raw_factors]

            dp = {(0, 0): 0.0}
            parent = {}
            for k_i in range(1, K + 1):
                targ = targets[k_i - 1]
                for i in range(k_i, N + 1):
                    best_c = 1e15
                    best_j = -1
                    for j in range(k_i - 1, i):
                        if (k_i - 1, j) not in dp:
                            continue
                        n_sp = max(0, (pref_spaces[i] - pref_spaces[j + 1]))
                        sub_w = (pref_w[i] - pref_w[j]) + space_w * n_sp
                        diff = sub_w - targ
                        n_wl = i - j

                        if b_shape != "box" and K >= 3 and (k_i == 1 or k_i == K) and diff > 0:
                            pen = diff * diff * 4.5
                        else:
                            pen = (diff * diff * 2.0) if diff > 0 else (diff * diff)

                        # Avoid pinched 1-word middle lines or isolated 1-word particle lines
                        if n_wl == 1 and N >= 4:
                            if 1 < k_i < K:
                                pen += 25000.0
                            elif K == 2:
                                pen += 4000.0
                            elif clean_toks[j] in ARABIC_NO_END_LINE_PARTICLES:
                                pen += 8000.0
                            elif len(clean_toks[j]) <= 3 and not words[j].endswith("-"):
                                pen += 6000.0

                        # Gentle tie-breaker against ending lines on particles (allows smooth oval taper when needed)
                        if k_i < K:
                            last_t = clean_toks[i - 1]
                            if last_t in ARABIC_NO_END_LINE_PARTICLES:
                                pen += 380.0

                        # Punctuation pause bonus
                        if k_i < K and words[i - 1].endswith(("،", ".", "!", "؟", "?", "…", ":")):
                            pen = max(0.0, pen - 1400.0)

                        c_tot = dp[(k_i - 1, j)] + pen
                        if c_tot < best_c:
                            best_c = c_tot
                            best_j = j
                    if best_j != -1:
                        dp[(k_i, i)] = best_c
                        parent[(k_i, i)] = best_j

            if (K, N) not in dp:
                continue

            lines = []
            curr = N
            for k_i in range(K, 0, -1):
                p_j = parent[(k_i, curr)]
                lines.append(_join_slice(p_j, curr))
                curr = p_j
            lines.reverse()

            # Geometric achievable font size harmony & fullness with target_pt
            safe_margin_w = 10.0 if b_shape == "oval" else (12.0 if b_shape == "shout" else 8.0)
            safe_margin_h = 12.0 if b_shape == "oval" else 10.0
            line_ws_24 = [max(1.0, float(fm.horizontalAdvance(l))) for l in lines]
            max_px_by_w = min(
                24.0 * max(12.0, chords_1200[idx_l] - safe_margin_w) / line_ws_24[idx_l]
                for idx_l in range(K)
            )
            h_units = 1.0 + max(0, K - 1) * line_step_ratio
            max_px_by_h = max(6.0, (cbh - safe_margin_h) / max(1.0, h_units))
            achievable_pt = min(max_px_by_w, max_px_by_h) / max(0.5, px_per_pt)

            size_shortfall = max(0.0, target_pt - achievable_pt)
            full_shortfall = max(0.0, target_pt * 1.04 - min(achievable_pt, target_pt * 1.04))
            size_pen = (size_shortfall ** 2) * 180.0 + (full_shortfall ** 2) * 210.0
            extra_line_pen = (K - 1) * (240.0 if aspect_hw < 1.05 else 60.0)
            k_dist_pen = abs(K - K_star) * 900.0 - k_probs.get(K, 0.0) * 1200.0 + extra_line_pen

            total_score = (dp[(K, N)] / (K ** 1.05)) + size_pen + k_dist_pen
            candidates.append((total_score, K, lines, achievable_pt))

        if not candidates:
            return clean, 1, target_pt

        candidates.sort(key=lambda x: x[0])
        _, best_K, best_lines, _ = candidates[0]

        # Subtle authentic Kashida balancing on 2..4 line oval dialogue
        if b_shape == "oval" and fam in ("Bahij Nassim", "Cooper Arabic", "Lyon Arabic Display") and 2 <= best_K <= 4:
            l_ws = [float(fm.horizontalAdvance(l)) for l in best_lines]
            max_lw = max(l_ws) if l_ws else 1.0
            for idx_l in range(best_K):
                # Prefer interior lines or short top line in 2-line oval if noticeably narrower
                if 0.64 <= (l_ws[idx_l] / max(1.0, max_lw)) <= 0.79:
                    toks = best_lines[idx_l].split()
                    for wi in range(len(toks) - 1, -1, -1):
                        stretched = _host_cleaner().apply_smart_kashida_to_word(toks[wi], count=2)
                        if stretched != toks[wi]:
                            cand_line = " ".join(toks[:wi] + [stretched] + toks[wi + 1:])
                            new_w = float(fm.horizontalAdvance(cand_line))
                            if new_w <= max_lw * 0.92:
                                best_lines[idx_l] = cand_line
                                break
                    break  # at most 1 subtle kashida per bubble

        return "\n".join(best_lines), best_K, target_pt

    def solve_size_and_position(self, styled_text, line_count, target_pt_hint, bubble_geom, style_info, lobe_mask_scale, page_h):
        """
        k-NN target font size + Pixel-Exact Ink-to-Wall Distance-Field Solver.
        Tests actual rendered Qt ink perimeter points directly against cv2.distanceTransform(lobe_mask).
        """
        scale = float(page_h) / 1200.0
        fam = style_info["font_family"]
        b_shape = bubble_geom.get("bubble_shape", "oval")
        cbx, cby, cbw, cbh = bubble_geom["core_bbox"]
        ccx, ccy = bubble_geom["core_center"]
        N = max(1, len(styled_text.split()))

        # Refine target_pt using line_count-aware k-NN
        neighbors = self._retrieve_neighbors(fam, b_shape, N, cbw, cbh, line_count=line_count, k=12)
        target_pt_1200 = self._estimate_target_pt(neighbors, fam, N)
        target_pt_1200 = 0.65 * target_pt_1200 + 0.35 * target_pt_hint

        # Wall clearance target from neighbors
        wall_dists = [r["min_wall_dist"] for _, r in neighbors if r.get("min_wall_dist", 0) > 1.0]
        med_wall_1200 = float(np.median(wall_dists)) if wall_dists else 7.0
        if b_shape == "box":
            min_safe_wall_1200 = max(3.0, min(6.0, med_wall_1200 * 0.65))
        elif b_shape == "shout":
            min_safe_wall_1200 = max(5.5, min(9.0, med_wall_1200 * 0.65))
        else:
            min_safe_wall_1200 = max(4.2, min(8.0, med_wall_1200 * 0.65))
        min_safe_wall_px = min_safe_wall_1200 * scale

        # Optical y offset from neighbors
        oy_rels = [r["offset_y_rel"] for _, r in neighbors]
        opt_oy_rel = float(np.clip(np.median(oy_rels), -0.05, 0.03)) if oy_rels else -0.01

        px_per_pt = style_info["px_per_pt"]
        lsp_pct = style_info["line_spacing"]
        bold = style_info["bold"]
        stretch = style_info["stretch"]
        v_stretch = style_info["v_stretch"]

        dist_pad = cv2.distanceTransform(np.pad(lobe_mask_scale, 2, mode="constant", constant_values=0), cv2.DIST_L2, 5)
        dist_map = dist_pad[2:-2, 2:-2]
        mh, mw = lobe_mask_scale.shape[:2]

        dist_blur = cv2.GaussianBlur(dist_map, (9, 9), 2.0)
        pole_y, pole_x = np.unravel_index(np.argmax(dist_blur), dist_blur.shape)
        max_dist = float(dist_blur[pole_y, pole_x])

        base_cx = ccx * scale
        base_cy = (ccy + opt_oy_rel * cbh) * scale
        asym_y = abs(float(pole_y) - base_cy) / max(1.0, cbh * scale)
        w_pole = 0.80 if asym_y > 0.11 else 0.55
        anchor_cx = w_pole * float(pole_x) + (1.0 - w_pole) * base_cx
        anchor_cy = w_pole * float(pole_y) + (1.0 - w_pole) * base_cy

        cav_ys, cav_xs = np.where(dist_blur >= max_dist * 0.48)
        rx_def = max(4, int(round(cbw * scale * 0.10)))
        ry_def = max(4, int(round(cbh * scale * 0.10)))
        if len(cav_xs) > 0:
            x_min_s = max(0, min(int(cav_xs.min()), int(round(base_cx)) - rx_def))
            x_max_s = min(mw - 1, max(int(cav_xs.max()), int(round(base_cx)) + rx_def))
            y_min_s = max(0, min(int(cav_ys.min()), int(round(base_cy)) - ry_def))
            y_max_s = min(mh - 1, max(int(cav_ys.max()), int(round(base_cy)) + ry_def))
        else:
            x_min_s = max(0, int(round(base_cx)) - rx_def)
            x_max_s = min(mw - 1, int(round(base_cx)) + rx_def)
            y_min_s = max(0, int(round(base_cy)) - ry_def)
            y_max_s = min(mh - 1, int(round(base_cy)) + ry_def)
        step_xy = max(3, int(round(2.5 * scale)))

        def evaluate_px(px_cand):
            crop, iw, ih, _, _, _ = render_qt_ink_mask(
                styled_text, fam, px_cand, lsp_pct,
                bold=bold, stretch=stretch, v_stretch=v_stretch,
                box_w=max(80, int(round(cbw * scale * 1.4)))
            )
            if crop is None or iw < 2 or ih < 2:
                return -999.0, anchor_cx, anchor_cy, 0.0, 0.0

            # Extract perimeter/boundary points of rendered ink for ultra-fast distance-field check
            cnts_i, _ = cv2.findContours(crop, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            pts_list = []
            for c_i in cnts_i:
                pts_list.append(c_i.reshape(-1, 2))
            if pts_list:
                b_pts = np.vstack(pts_list)
            else:
                iy, ix = np.where(crop > 0)
                b_pts = np.column_stack([ix, iy])
            if len(b_pts) > 220:
                idx_sub = np.linspace(0, len(b_pts) - 1, 220, dtype=int)
                b_pts = b_pts[idx_sub]

            px_x = b_pts[:, 0].astype(np.float32) - iw / 2.0
            px_y = b_pts[:, 1].astype(np.float32) - ih / 2.0

            best_score = -1e9
            best_min_d = -1e9
            best_cx, best_cy = anchor_cx, anchor_cy

            for cy_t in range(y_min_s, y_max_s + 1, step_xy):
                ys_q = np.round(cy_t + px_y).astype(int)
                if ys_q.min() < 0 or ys_q.max() >= mh:
                    continue
                for cx_t in range(x_min_s, x_max_s + 1, step_xy):
                    xs_q = np.round(cx_t + px_x).astype(int)
                    if xs_q.min() < 0 or xs_q.max() >= mw:
                        continue
                    min_d = float(dist_map[ys_q, xs_q].min())
                    score = min_d - 0.065 * math.hypot(cx_t - anchor_cx, cy_t - anchor_cy)
                    if score > best_score:
                        best_score = score
                        best_min_d = min_d
                        best_cx = float(cx_t)
                        best_cy = float(cy_t)

            return best_min_d, best_cx, best_cy, iw, ih

        target_qt_px = max(8, int(round(target_pt_1200 * px_per_pt * scale)))
        min_d, cx_opt, cy_opt, iw, ih = evaluate_px(target_qt_px)
        chosen_px = target_qt_px

        if min_d >= min_safe_wall_px:
            # If bubble is generously oversized, step up slightly (+1..+3pt) while keeping safe wall margin
            max_up = int(round(3.0 * scale))
            for delta in range(1, max_up + 1):
                cand = target_qt_px + delta
                d2, cx2, cy2, iw2, ih2 = evaluate_px(cand)
                if d2 >= med_wall_1200 * scale * 0.95:
                    chosen_px, min_d, cx_opt, cy_opt, iw, ih = cand, d2, cx2, cy2, iw2, ih2
                else:
                    break
        else:
            # Step downward until every ink pixel clears min_safe_wall_px (never shrink below authentic 12.5pt floor)
            min_floor = max(8, int(round(12.5 * scale)))
            for cand in range(target_qt_px - 1, min_floor - 1, -1):
                d2, cx2, cy2, iw2, ih2 = evaluate_px(cand)
                chosen_px, min_d, cx_opt, cy_opt, iw, ih = cand, d2, cx2, cy2, iw2, ih2
                if d2 >= min_safe_wall_px:
                    break

        return {
            "font_pixel_size": chosen_px,
            "equiv_pt_1200": round(chosen_px / max(0.1, px_per_pt * scale), 2),
            "opt_cx": cx_opt,
            "opt_cy": cy_opt,
            "ink_w": iw,
            "ink_h": ih,
            "min_wall_dist_1200": round(min_d / scale, 2),
        }

    def typeset_bubble(self, flat_text, bubble_geom, style_info, lobe_mask_scale, page_h):
        """
        Coupled 2D Distance-Field Paragraph-Style Solver:
        Evaluates each candidate line count K directly against the true 2D Euclidean distance
        field of lobe_mask_scale and selects the layout matching authentic InDesign sizing
        and clean Arabic line-breaking without excess line-chopping.
        Returns (styled_text, best_K, sol_dict).
        """
        scale = float(page_h) / 1200.0
        fam = style_info["font_family"]
        b_shape = bubble_geom.get("bubble_shape", "oval")
        cbx, cby, cbw, cbh = bubble_geom["core_bbox"]
        ccx, ccy = bubble_geom["core_center"]
        cpoly = bubble_geom.get("core_poly")
        aspect_hw = cbh / max(1.0, cbw)

        protected = flat_text.replace("ـ-", "__TATWEEL_HYPHEN__")
        clean = _host_cleaner().clean_manga_arabic_text(protected).replace("__TATWEEL_HYPHEN__", "ـ-")
        raw_words = clean.split()

        words, join_no_space_prev = [], []
        if cbw < 92.0:
            for tok in raw_words:
                if "-" in tok and not tok.startswith("-") and not tok.endswith("-"):
                    parts = tok.split("-")
                    if len(parts) == 2 and parts[0] and parts[1]:
                        words.extend([parts[0] + "-", parts[1]])
                        join_no_space_prev.extend([False, True])
                        continue
                words.append(tok)
                join_no_space_prev.append(False)
        else:
            words = raw_words
            join_no_space_prev = [False] * len(words)

        N = len(words)
        neighbors = self._retrieve_neighbors(fam, b_shape, len(raw_words), cbw, cbh, line_count=None, k=15)
        knn_pt = self._estimate_target_pt(neighbors, fam, len(raw_words))
        user_same_n = [r for _, r in neighbors if r.get("source") == "user_approved" and r.get("font") == fam]
        u_alpha = min(0.85, len(user_same_n) / 6.0) if user_same_n else 0.0
        area_c = cbw * cbh
        if fam == "Bahij Nassim":
            std_pt = 23.0 if area_c >= 19000 else (21.6 if area_c >= 13500 else 20.3)
            if u_alpha > 0.0:
                blend_w = max(0.35, u_alpha)
                target_pt = (1.0 - blend_w) * std_pt + blend_w * min(32.0, max(15.0, knn_pt))
            else:
                target_pt = 0.70 * std_pt + 0.30 * min(23.5, max(19.5, knn_pt))
        elif fam == "Hacen Extender X4 Deeper" and style_info.get("is_screentone"):
            base_st_pt = 19.5 if len(raw_words) <= 9 else 17.6
            target_pt = (1.0 - u_alpha) * base_st_pt + u_alpha * knn_pt if u_alpha > 0.0 else base_st_pt
        elif fam == "DG 3asomy":
            if len(raw_words) == 1:
                base_dg = 29.5 if area_c >= 12000 else 24.5
                target_pt = (1.0 - u_alpha * 0.75) * base_dg + (u_alpha * 0.75) * knn_pt
            elif len(raw_words) == 2:
                base_dg = (
                    24.5
                    if (cbw >= 76 and cbh >= 152 and "!" in flat_text and "-" not in flat_text and "..." not in flat_text)
                    else 18.8
                )
                target_pt = (1.0 - u_alpha * 0.75) * base_dg + (u_alpha * 0.75) * knn_pt
            else:
                target_pt = knn_pt if u_alpha >= 0.45 else min(20.2, max(16.8, knn_pt))
        else:
            target_pt = knn_pt

        # Learn user's preferred line-count distribution K from neighbors
        k_weights = defaultdict(float)
        for d, r in neighbors:
            w_k = 1.0 / (0.28 + d * d)
            if r.get("source") == "user_approved":
                w_k *= 1.65
            k_weights[min(max(1, N), max(1, int(r.get("line_count", 1))))] += w_k
        total_kw = sum(k_weights.values()) or 1.0
        k_probs = {kk: vv / total_kw for kk, vv in k_weights.items()}
        K_star = max(k_probs.items(), key=lambda x: x[1])[0] if k_probs else None

        # Learn optical y-offset from measured user neighbors (falling back to -0.01)
        measured_oys = [
            float(r["offset_y_rel"]) for _, r in neighbors
            if r.get("measured_offset") and r.get("offset_y_rel") is not None
        ]
        if len(measured_oys) >= 3:
            opt_oy_rel = float(np.clip(np.median(measured_oys), -0.07, 0.07))
        else:
            all_oys = [float(r["offset_y_rel"]) for _, r in neighbors if r.get("offset_y_rel") is not None]
            opt_oy_rel = float(np.clip(np.median(all_oys), -0.05, 0.03)) if all_oys else -0.01

        dist_pad = cv2.distanceTransform(np.pad(lobe_mask_scale, 2, mode="constant", constant_values=0), cv2.DIST_L2, 5)
        dist_map = dist_pad[2:-2, 2:-2]
        mh, mw = lobe_mask_scale.shape[:2]
        dist_blur = cv2.GaussianBlur(dist_map, (9, 9), 2.0)
        pole_y, pole_x = np.unravel_index(np.argmax(dist_blur), dist_blur.shape)
        max_dist = float(dist_blur[pole_y, pole_x])

        base_cx = ccx * scale
        base_cy = (ccy + opt_oy_rel * cbh) * scale
        asym_y = abs(float(pole_y) - base_cy) / max(1.0, cbh * scale)
        w_pole = 0.80 if asym_y > 0.11 else 0.50
        anchor_cx = w_pole * float(pole_x) + (1.0 - w_pole) * base_cx
        anchor_cy = w_pole * float(pole_y) + (1.0 - w_pole) * base_cy

        cav_ys, cav_xs = np.where(dist_blur >= max_dist * 0.48)
        rx_def = max(6, int(round(cbw * scale * 0.12)))
        ry_def = max(6, int(round(cbh * scale * 0.12)))
        if len(cav_xs) > 0:
            x_min_s = max(0, min(int(cav_xs.min()), int(round(base_cx)) - rx_def))
            x_max_s = min(mw - 1, max(int(cav_xs.max()), int(round(base_cx)) + rx_def))
            y_min_s = max(0, min(int(cav_ys.min()), int(round(base_cy)) - ry_def))
            y_max_s = min(mh - 1, max(int(cav_ys.max()), int(round(base_cy)) + ry_def))
        else:
            x_min_s = max(0, int(round(base_cx)) - rx_def)
            x_max_s = min(mw - 1, int(round(base_cx)) + rx_def)
            y_min_s = max(0, int(round(base_cy)) - ry_def)
            y_max_s = min(mh - 1, int(round(base_cy)) + ry_def)
        step_xy = max(3, int(round(2.5 * scale)))

        base_wall_1200 = 3.8 if b_shape == "box" else (6.5 if b_shape == "shout" else 5.5)
        if style_info.get("is_screentone"):
            base_wall_1200 = 6.2
        measured_walls = [
            float(r["min_wall_dist"]) for _, r in neighbors
            if r.get("measured_wall") and float(r.get("min_wall_dist", 0)) > 1.0
        ]
        if len(measured_walls) >= 3:
            med_w = float(np.median(measured_walls))
            w_blend = min(0.75, len(measured_walls) / 8.0)
            min_safe_wall_1200 = float(np.clip((1.0 - w_blend) * base_wall_1200 + w_blend * (med_w * 0.72), 2.8, 9.0))
        else:
            min_safe_wall_1200 = base_wall_1200
        min_safe_wall_px = min_safe_wall_1200 * scale

        px_per_pt = style_info["px_per_pt"]
        lsp_pct = style_info["line_spacing"]
        bold = style_info["bold"]
        stretch = style_info["stretch"]
        v_stretch = style_info["v_stretch"]

        def eval_px(cand_text, px_c):
            crop, iw, ih, _, _, _ = render_qt_ink_mask(
                cand_text, fam, px_c, lsp_pct, bold=bold, stretch=stretch, v_stretch=v_stretch,
                box_w=max(80, int(round(cbw * scale * 1.45)))
            )
            if crop is None or iw < 2 or ih < 2:
                return -999.0, anchor_cx, anchor_cy, 0.0, 0.0
            cnts_i, _ = cv2.findContours(crop, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            b_pts = np.vstack([ci.reshape(-1, 2) for ci in cnts_i]) if cnts_i else np.column_stack(np.where(crop > 0)[::-1])
            if len(b_pts) > 200:
                b_pts = b_pts[np.linspace(0, len(b_pts) - 1, 200, dtype=int)]
            px_x = b_pts[:, 0].astype(np.float32) - iw / 2.0
            px_y = b_pts[:, 1].astype(np.float32) - ih / 2.0
            best_sc, best_md, bcx, bcy = -1e9, -1e9, anchor_cx, anchor_cy
            for cy_t in range(y_min_s, y_max_s + 1, step_xy):
                ys_q = np.round(cy_t + px_y).astype(int)
                if ys_q.min() < 0 or ys_q.max() >= mh:
                    continue
                for cx_t in range(x_min_s, x_max_s + 1, step_xy):
                    xs_q = np.round(cx_t + px_x).astype(int)
                    if xs_q.min() < 0 or xs_q.max() >= mw:
                        continue
                    md = float(dist_map[ys_q, xs_q].min())
                    sc = md - 0.065 * math.hypot(cx_t - anchor_cx, cy_t - anchor_cy)
                    if sc > best_sc:
                        best_sc, best_md, bcx, bcy = sc, md, float(cx_t), float(cy_t)
            return best_md, bcx, bcy, iw, ih

        def solve_exact_for_text(cand_text, max_allow_pt):
            hi_px = max(8, int(round(max_allow_pt * px_per_pt * scale)))
            lo_px = max(8, int(round(12.5 * px_per_pt * scale)))
            md_hi, cx_h, cy_h, iw_h, ih_h = eval_px(cand_text, hi_px)
            if md_hi >= min_safe_wall_px:
                return hi_px, md_hi, cx_h, cy_h, iw_h, ih_h
            best_res = None
            l_b, r_b = lo_px, hi_px - 1
            while l_b <= r_b:
                mid = (l_b + r_b) // 2
                md_m, cx_m, cy_m, iw_m, ih_m = eval_px(cand_text, mid)
                if md_m >= min_safe_wall_px:
                    best_res = (mid, md_m, cx_m, cy_m, iw_m, ih_m)
                    l_b = mid + 1
                else:
                    r_b = mid - 1
            if best_res is not None:
                return best_res
            md_lo, cx_l, cy_l, iw_l, ih_l = eval_px(cand_text, lo_px)
            return lo_px, md_lo, cx_l, cy_l, iw_l, ih_l

        if N <= 1:
            cpx, md, ocx, ocy, iw, ih = solve_exact_for_text(clean, target_pt * 1.04)
            return clean, 1, {
                "font_pixel_size": cpx,
                "equiv_pt_1200": round(cpx / max(0.1, px_per_pt * scale), 2),
                "opt_cx": ocx,
                "opt_cy": ocy,
                "ink_w": iw,
                "ink_h": ih,
                "min_wall_dist_1200": round(md / scale, 2),
            }

        ref_font = QFont(fam)
        ref_font.setBold(bold)
        ref_font.setStretch(stretch)
        ref_font.setPixelSize(24)
        fm = QFontMetrics(ref_font)
        word_ws = [max(1.0, float(fm.horizontalAdvance(w))) for w in words]
        space_w = max(1.0, float(fm.horizontalAdvance(" ")))
        total_w = sum(word_ws) + space_w * max(0, sum(1 for f in join_no_space_prev[1:] if not f))
        clean_toks = [_strip_diacritics_punct(w) for w in words]

        pref_w, pref_sp = [0.0] * (N + 1), [0] * (N + 1)
        for i in range(N):
            pref_w[i + 1] = pref_w[i] + word_ws[i]
            pref_sp[i + 1] = pref_sp[i] + (0 if join_no_space_prev[i] else 1)

        def _join_slice(lo_i, hi_i):
            s = words[lo_i]
            for iw_i in range(lo_i + 1, hi_i):
                s += ("" if join_no_space_prev[iw_i] else " ") + words[iw_i]
            return s

        est_total_px = total_w * (target_pt * px_per_pt / 24.0)
        usable_w = max(28.0, cbw * 0.78)
        k_est = max(1, min(N, int(round(est_total_px / usable_w))))
        min_k = max(1, k_est - 2)
        max_k = min(N, k_est + 3)
        if K_star is not None:
            min_k = min(min_k, max(1, K_star))
            max_k = max(max_k, min(N, K_star))
        if N >= 2 and aspect_hw >= 1.25:
            min_k = max(2, min_k)

        best_overall = None
        scored_candidates = []
        for K in range(min_k, max_k + 1):
            raw_factors = []
            for li in range(K):
                if K == 1:
                    u = 0.0
                elif aspect_hw < 1.0:
                    u = -0.52 + 1.04 * (li + 0.5) / K
                else:
                    u = -0.76 + 1.52 * (li + 0.5) / K
                if b_shape == "box":
                    cf = 0.96
                else:
                    y_v = ccy + u * (cbh * 0.36)
                    cw_1200 = _host_cleaner().compute_polygon_chord_width(
                        cpoly, y_v, cbx, cbw, cby, cbh, b_shape, center_x=ccx
                    )
                    poly_f = max(0.42, min(1.0, cw_1200 / max(1.0, cbw)))
                    oval_f = 0.62 + 0.38 * math.sqrt(max(0.0, 1.0 - u * u))
                    cf = 0.55 * poly_f + 0.45 * oval_f
                raw_factors.append(cf)
            sum_f = sum(raw_factors) or 1.0
            targets = [total_w * (f / sum_f) for f in raw_factors]

            dp = {(0, 0): 0.0}
            parent = {}
            for k_i in range(1, K + 1):
                targ = targets[k_i - 1]
                for i in range(k_i, N + 1):
                    best_c, best_j = 1e18, -1
                    for j in range(k_i - 1, i):
                        if (k_i - 1, j) not in dp:
                            continue
                        n_sp = max(0, pref_sp[i] - pref_sp[j + 1])
                        sub_w = (pref_w[i] - pref_w[j]) + space_w * n_sp
                        diff = sub_w - targ
                        n_wl = i - j
                        if b_shape != "box" and K >= 3 and (k_i == 1 or k_i == K) and diff > 0:
                            pen = diff * diff * 4.2
                        else:
                            pen = (diff * diff * 1.9) if diff > 0 else (diff * diff)
                        if n_wl == 1 and N >= 3 and clean_toks[j] in ARABIC_NO_END_LINE_PARTICLES:
                            pen += 180000.0
                        elif n_wl == 1 and N >= 4:
                            if 1 < k_i < K and not words[j].endswith("-"):
                                pen += 45000.0
                            elif K == 2:
                                pen += 5000.0
                        if k_i < K and clean_toks[i - 1] in ARABIC_NO_END_LINE_PARTICLES:
                            pen += 350.0
                        if k_i < K and words[i - 1].endswith((".", "!", "؟", "?", "…", ":")):
                            pen = max(0.0, pen - 900.0)
                        elif k_i < K and words[i - 1].endswith("،"):
                            pen = max(0.0, pen - 280.0)
                        c_tot = dp[(k_i - 1, j)] + pen
                        if c_tot < best_c:
                            best_c, best_j = c_tot, j
                    if best_j != -1:
                        dp[(k_i, i)] = best_c
                        parent[(k_i, i)] = best_j

            if (K, N) not in dp:
                continue
            lines, line_wc = [], []
            curr = N
            for k_i in range(K, 0, -1):
                p_j = parent[(k_i, curr)]
                lines.append(_join_slice(p_j, curr))
                line_wc.append(curr - p_j)
                curr = p_j
            lines.reverse()
            line_wc.reverse()
            cand_txt = "\n".join(lines)

            cpx, md, ocx, ocy, iw, ih = solve_exact_for_text(cand_txt, target_pt * 1.02)
            solved_pt = cpx / max(0.1, px_per_pt * scale)

            shortfall = max(0.0, target_pt - solved_pt)
            ink_aspect = ih / max(1.0, iw)
            aspect_w = 0.55 if (len(raw_words) <= 6 and aspect_hw < 1.35) else 2.2
            line_w = 1.9 if (len(raw_words) <= 6 and aspect_hw < 1.35) else 0.95
            aspect_err = abs(math.log(max(0.25, ink_aspect)) - math.log(max(0.25, aspect_hw * 0.78)))

            mid_single_pen = 0.0
            if cbw >= 70.0 and N >= 5 and K >= 4:
                for idx_m in range(1, K - 1):
                    if line_wc[idx_m] == 1 and not lines[idx_m].endswith("-"):
                        mid_single_pen += 14.0

            shape_balance = (dp[(K, N)] / (K ** 1.05)) * 0.0012
            k_learn_term = -k_probs.get(K, 0.0) * 2.2
            if K_star is not None and k_probs.get(K_star, 0.0) >= 0.45:
                k_learn_term += abs(K - K_star) * 0.45
            score_K = (shortfall ** 2) * 8.5 + aspect_err * aspect_w + K * line_w + mid_single_pen + shape_balance + k_learn_term
            if md < min_safe_wall_px:
                score_K += ((min_safe_wall_px - md) / scale) * 25.0

            cand_entry = (score_K, lines, K, cpx, md, ocx, ocy, iw, ih)
            scored_candidates.append(cand_entry)
            if best_overall is None or score_K < best_overall[0]:
                best_overall = cand_entry

        if best_overall is None:
            cpx, md, ocx, ocy, iw, ih = solve_exact_for_text(clean, target_pt)
            return clean, 1, {
                "font_pixel_size": cpx,
                "equiv_pt_1200": round(cpx / max(0.1, px_per_pt * scale), 2),
                "opt_cx": ocx,
                "opt_cy": ocy,
                "ink_w": iw,
                "ink_h": ih,
                "min_wall_dist_1200": round(md / scale, 2),
            }

        _, best_lines, best_K, cpx, md, ocx, ocy, iw, ih = best_overall

        # Subtle authentic Kashida balancing on 2..4 line oval dialogue ONLY if wall clearance holds!
        if b_shape == "oval" and fam in ("Bahij Nassim", "Cooper Arabic", "Lyon Arabic Display") and 2 <= best_K <= 4:
            l_ws = [float(fm.horizontalAdvance(l)) for l in best_lines]
            max_lw = max(l_ws) if l_ws else 1.0
            for idx_l in range(best_K):
                if 0.64 <= (l_ws[idx_l] / max(1.0, max_lw)) <= 0.79:
                    toks = best_lines[idx_l].split()
                    for wi in range(len(toks) - 1, -1, -1):
                        stretched = _host_cleaner().apply_smart_kashida_to_word(toks[wi], count=2)
                        if stretched != toks[wi]:
                            cand_line = " ".join(toks[:wi] + [stretched] + toks[wi + 1:])
                            new_w = float(fm.horizontalAdvance(cand_line))
                            if new_w <= max_lw * 0.92:
                                test_lines = list(best_lines)
                                test_lines[idx_l] = cand_line
                                md_k, ocx_k, ocy_k, iw_k, ih_k = eval_px("\n".join(test_lines), cpx)
                                if md_k >= min_safe_wall_px:
                                    best_lines = test_lines
                                    md, ocx, ocy, iw, ih = md_k, ocx_k, ocy_k, iw_k, ih_k
                                break
                    break

        best_joined = "\n".join(best_lines)
        alt_texts = [best_joined]
        scored_candidates.sort(key=lambda x: x[0])
        for _, cand_l, _, _, _, _, _, _, _ in scored_candidates:
            cj = "\n".join(cand_l)
            if cj not in alt_texts:
                alt_texts.append(cj)
            if len(alt_texts) >= 4:
                break
        if clean not in alt_texts:
            alt_texts.append(clean)

        return best_joined, best_K, {
            "font_pixel_size": cpx,
            "equiv_pt_1200": round(cpx / max(0.1, px_per_pt * scale), 2),
            "opt_cx": ocx,
            "opt_cy": ocy,
            "ink_w": iw,
            "ink_h": ih,
            "min_wall_dist_1200": round(md / scale, 2),
            "alternatives": alt_texts,
        }
