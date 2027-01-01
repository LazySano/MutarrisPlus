# -*- coding: utf-8 -*-
"""جولة تعريفية تفاعلية مختصرة للمُطَرِّس (Mutarris) مع مؤثّر إضاءة (Spotlight)."""

import json
import os
from qt_runtime import USE_QT6

if USE_QT6:
    from PySide6.QtCore import Qt, QEvent, QRect, QRectF, QSize, QTimer
else:
    from PyQt5.QtCore import Qt, QEvent, QRect, QRectF, QSize, QTimer
if USE_QT6:
    from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
else:
    from PyQt5.QtGui import QColor, QPainter, QPainterPath, QPen
if USE_QT6:
    from PySide6.QtWidgets import (
        QFrame,
        QHBoxLayout,
        QLabel,
        QPushButton,
        QScrollArea,
        QVBoxLayout,
        QWidget,
    )
else:
    from PyQt5.QtWidgets import (
        QFrame,
        QHBoxLayout,
        QLabel,
        QPushButton,
        QScrollArea,
        QVBoxLayout,
        QWidget,
    )

try:
    from ui_theme import set_widget_variant, svg_icon
except Exception:
    set_widget_variant = None
    svg_icon = None


def _onboarding_state_path() -> str:
    cfg_dir = os.path.expanduser("~/.config/Mutarris")
    os.makedirs(cfg_dir, exist_ok=True)
    return os.path.join(cfg_dir, "onboarding_seen.json")


def is_onboarding_seen() -> bool:
    path = _onboarding_state_path()
    if not os.path.isfile(path):
        return False
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return bool(data.get("seen", False))
    except Exception:
        return False


def mark_onboarding_seen(seen: bool = True) -> None:
    path = _onboarding_state_path()
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"seen": bool(seen)}, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


TOUR_STEPS = [
    {
        "targets": ["left_panel"],
        "tab_index": None,
        "title": "1. فتح الصور والفصول",
        "bullets": [
            "أضف مجلد فصل أو مجلد مانغا كامل.",
            "انتقل بين الصفحات والفصول من هذه القائمة.",
        ],
    },
    {
        "targets": ["bleach_hub_box"],
        "tab_index": 0,
        "title": "2. التبييض والترميم",
        "bullets": [
            "«تبييض صفحة» أو «تبييض الكل» لمسح النص الياباني والإنجليزي تلقائيًّا.",
            "«ترميم» لإزالة النصوص فوق الرسوم والخلفيات.",
        ],
    },
    {
        "targets": ["queue_box"],
        "tab_index": 0,
        "title": "3. الترجمة ومطابقة السطور",
        "bullets": [
            "افتح «سطور الحلقة» لقراءة الفقاعات وترجمتها أو مطابقة ترجمتك.",
            "انقر على أي سطر لوضعه مباشرة داخل الفقاعة.",
        ],
    },
    {
        "targets": ["preset_box", "ed_box"],
        "tab_index": 0,
        "title": "4. القوالب ومحرّر النص",
        "bullets": [
            "اختر قالبًا جاهزًا (حوار، صراخ، انفعال، بطاقة) بنقرة واحدة.",
            "عدّل الخط والحجم والحدود والتأثيرات من المحرّر أسفلها.",
        ],
    },
    {
        "targets": ["canvas_toolbar"],
        "tab_index": None,
        "title": "5. أدوات اللوحة",
        "bullets": [
            "فرشاة التبييض، الممحاة، التراجع والتقدم، والترميم اليدوي.",
            "مفاتيح سريعة للتكبير والتصغير وإخفاء النصوص للمقارنة.",
        ],
    },
    {
        "targets": ["right_panel"],
        "tab_index": 1,
        "title": "6. العمل الجماعي والتدقيق",
        "bullets": [
            "«التدقيق السريع» لمراجعة كل فقاعات الفصل في نافذة واحدة.",
            "«مشاركة وتسليم الفصل» لتمرير العمل بين المبيّض والمترجم والمنسّق والمدقّق.",
            "«التحقق من التحديثات» لتنزيل أحدث إصدار تلقائيًّا.",
        ],
    },
    {
        "targets": ["right_footer"],
        "tab_index": 0,
        "title": "7. الحفظ والتصدير",
        "bullets": [
            "«حفظ المشروع» لحفظ عملك قابلًا للتعديل لاحقًا (Ctrl+S).",
            "«تصدير الصور» أو «تصدير PSD» لإخراج الفصل النهائي.",
        ],
    },
]


class OnboardingTourOverlay(QWidget):
    """طبقة شفافة فوق النافذة الرئيسية لإرشاد المستخدم بخطوات مختصرة."""

    def __init__(self, main_window, steps=None, mark_seen_on_close: bool = True):
        super().__init__(main_window)
        self._main = main_window
        self._steps = list(steps or TOUR_STEPS)
        self._mark_seen_on_close = bool(mark_seen_on_close)
        self._idx = 0
        self._target_rect = QRect()
        self._closed = False

        self.setObjectName("onboardingTourOverlay")
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setLayoutDirection(Qt.RightToLeft)

        self._build_card()
        self._main.installEventFilter(self)
        self._sync_geometry()
        self.raise_()
        self.show()
        self.setFocus()
        self._show_step(0)

    def _build_card(self):
        self._card = QFrame(self)
        self._card.setObjectName("onboardingTourCard")
        self._card.setLayoutDirection(Qt.RightToLeft)
        self._card.setFixedWidth(360)
        self._card.setStyleSheet("""
            QFrame#onboardingTourCard {
                background-color: #0f172a;
                border: 1.5px solid #38bdf8;
                border-radius: 12px;
            }
            QLabel {
                border: none;
                background: transparent;
                color: #e2e8f0;
            }
        """)

        lay = QVBoxLayout(self._card)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(9)

        top_row = QHBoxLayout()
        top_row.setSpacing(8)
        self._lbl_title = QLabel("")
        self._lbl_title.setWordWrap(True)
        self._lbl_title.setStyleSheet("color: #7dd3fc; font-size: 14px; font-weight: 800;")
        self._lbl_step = QLabel("")
        self._lbl_step.setAlignment(Qt.AlignCenter)
        self._lbl_step.setStyleSheet(
            "color: #cbd5e1; background: #1e293b; border: 1px solid #334155;"
            "border-radius: 9px; padding: 2px 8px; font-size: 11px; font-weight: 700;"
        )
        top_row.addWidget(self._lbl_title, 1)
        top_row.addWidget(self._lbl_step, 0)
        lay.addLayout(top_row)

        self._lbl_body = QLabel("")
        self._lbl_body.setWordWrap(True)
        self._lbl_body.setTextFormat(Qt.RichText)
        self._lbl_body.setAlignment(Qt.AlignRight | Qt.AlignTop)
        self._lbl_body.setStyleSheet("color: #e2e8f0; font-size: 12px; line-height: 1.5;")
        lay.addWidget(self._lbl_body)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(6)

        self._btn_skip = QPushButton("تخطي")
        self._btn_skip.setFixedHeight(28)
        if set_widget_variant is not None:
            set_widget_variant(self._btn_skip, "secondary")
        self._btn_skip.clicked.connect(self._finish)

        self._btn_prev = QPushButton("السابق")
        self._btn_prev.setFixedHeight(28)
        if set_widget_variant is not None:
            set_widget_variant(self._btn_prev, "secondary")
        if svg_icon is not None:
            self._btn_prev.setIcon(svg_icon("chevron-right", "#cbd5e1", 13))
            self._btn_prev.setIconSize(QSize(13, 13))
        self._btn_prev.clicked.connect(self._prev_step)

        self._btn_next = QPushButton("التالي")
        self._btn_next.setFixedHeight(28)
        if set_widget_variant is not None:
            set_widget_variant(self._btn_next, "primary")
        if svg_icon is not None:
            self._btn_next.setIcon(svg_icon("chevron-left", "#ffffff", 13))
            self._btn_next.setIconSize(QSize(13, 13))
        self._btn_next.clicked.connect(self._next_step)

        btn_row.addWidget(self._btn_skip)
        btn_row.addStretch()
        btn_row.addWidget(self._btn_prev)
        btn_row.addWidget(self._btn_next)
        lay.addLayout(btn_row)

    def _find_target_widget(self, names):
        for name in names:
            w = getattr(self._main, name, None)
            if isinstance(w, QWidget):
                return w
            w = self._main.findChild(QWidget, name)
            if w is not None:
                return w
        return None

    def _ensure_visible_in_scroll(self, widget):
        p = widget.parentWidget()
        while p is not None and p is not self._main:
            if isinstance(p, QScrollArea):
                try:
                    p.ensureWidgetVisible(widget, 20, 40)
                except Exception:
                    pass
                break
            p = p.parentWidget()

    def _sync_geometry(self):
        if self._closed or self._main is None:
            return
        self.setGeometry(self._main.rect())
        self._recompute_target_rect()
        self._position_card()
        self.update()

    def _recompute_target_rect(self):
        if not (0 <= self._idx < len(self._steps)):
            self._target_rect = QRect()
            return
        step = self._steps[self._idx]
        w = self._find_target_widget(step.get("targets", []))
        if w is None or not w.isVisible():
            self._target_rect = QRect()
            return
        top_left = w.mapTo(self._main, w.rect().topLeft())
        rect = QRect(top_left, w.size())
        rect = rect.adjusted(-6, -6, 6, 6).intersected(self.rect().adjusted(4, 4, -4, -4))
        self._target_rect = rect

    def _position_card(self):
        self._card.adjustSize()
        cw = self._card.width()
        ch = self._card.height()
        mw = self.width()
        mh = self.height()
        pad = 16
        tr = self._target_rect

        if tr.isEmpty():
            x = (mw - cw) // 2
            y = (mh - ch) // 2
        else:
            # حاول وضع البطاقة بجانب العنصر المضاء دون تغطيته
            if tr.left() >= cw + pad * 2:
                x = tr.left() - cw - pad
                y = tr.center().y() - ch // 2
            elif (mw - tr.right()) >= cw + pad * 2:
                x = tr.right() + pad
                y = tr.center().y() - ch // 2
            elif (mh - tr.bottom()) >= ch + pad * 2:
                x = tr.center().x() - cw // 2
                y = tr.bottom() + pad
            elif tr.top() >= ch + pad * 2:
                x = tr.center().x() - cw // 2
                y = tr.top() - ch - pad
            else:
                x = (mw - cw) // 2
                y = (mh - ch) // 2

        x = max(12, min(x, max(12, mw - cw - 12)))
        y = max(12, min(y, max(12, mh - ch - 12)))
        self._card.move(x, y)

    def _show_step(self, index: int):
        if not (0 <= index < len(self._steps)):
            return
        self._idx = index
        step = self._steps[index]

        tab_idx = step.get("tab_index")
        tabs = getattr(self._main, "tool_tabs", None)
        if tabs is not None and tab_idx is not None:
            try:
                if tabs.currentIndex() != tab_idx and 0 <= tab_idx < tabs.count():
                    tabs.setCurrentIndex(tab_idx)
            except Exception:
                pass

        w = self._find_target_widget(step.get("targets", []))
        if w is not None:
            self._ensure_visible_in_scroll(w)

        total = len(self._steps)
        self._lbl_title.setText(step["title"])
        self._lbl_step.setText(f"{index + 1} / {total}")

        bullets_html = "".join(
            f"<div style='margin:0 0 5px 0;'>• {b}</div>" for b in step.get("bullets", [])
        )
        self._lbl_body.setText(f"<div dir='rtl' align='right'>{bullets_html}</div>")

        self._btn_prev.setEnabled(index > 0)
        if index == total - 1:
            self._btn_next.setText("ابدأ العمل")
            if svg_icon is not None:
                self._btn_next.setIcon(svg_icon("check", "#ffffff", 13))
        else:
            self._btn_next.setText("التالي")
            if svg_icon is not None:
                self._btn_next.setIcon(svg_icon("chevron-left", "#ffffff", 13))

        self._sync_geometry()
        QTimer.singleShot(30, self._sync_geometry)

    def _next_step(self):
        if self._idx + 1 < len(self._steps):
            self._show_step(self._idx + 1)
        else:
            self._finish()

    def _prev_step(self):
        if self._idx > 0:
            self._show_step(self._idx - 1)

    def _finish(self):
        if self._closed:
            return
        self._closed = True
        if self._mark_seen_on_close:
            mark_onboarding_seen(True)
        tabs = getattr(self._main, "tool_tabs", None)
        if tabs is not None:
            try:
                tabs.setCurrentIndex(0)
            except Exception:
                pass
        try:
            self._main.removeEventFilter(self)
        except Exception:
            pass
        if getattr(self._main, "_onboarding_overlay", None) is self:
            self._main._onboarding_overlay = None
        self.hide()
        self.deleteLater()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        path = QPainterPath()
        path.setFillRule(Qt.OddEvenFill)
        path.addRect(QRectF(self.rect()))
        if not self._target_rect.isEmpty():
            path.addRoundedRect(QRectF(self._target_rect), 10.0, 10.0)
        p.fillPath(path, QColor(8, 11, 18, 185))
        if not self._target_rect.isEmpty():
            pen = QPen(QColor("#38bdf8"), 2.2)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(QRectF(self._target_rect), 10.0, 10.0)
        p.end()

    def mousePressEvent(self, event):
        # منع النقر من اختراق الطبقة أثناء الجولة
        event.accept()

    def keyPressEvent(self, event):
        k = event.key()
        if k == Qt.Key_Escape:
            self._finish()
        elif k in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space, Qt.Key_Left):
            self._next_step()
        elif k == Qt.Key_Right:
            self._prev_step()
        else:
            super().keyPressEvent(event)

    def eventFilter(self, obj, event):
        if obj is self._main and event.type() in (QEvent.Resize, QEvent.Move, QEvent.WindowStateChange):
            self._sync_geometry()
        return super().eventFilter(obj, event)
