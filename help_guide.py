# -*- coding: utf-8 -*-
"""
دليل استخدام المُطَرِّس بلس المصوّر والمختصر.
يعمل مستقلًّا بالكامل بلا صور خارجية — يولّد الرسوم التوضيحية والأيقونات مباشرةً داخل الذاكرة.
تطوير وصناعة: @adil7sai
"""

import base64
from functools import lru_cache
import re
import sys

from qt_runtime import USE_QT6

if USE_QT6:
    from PySide6.QtCore import QBuffer, QIODevice, QRectF, QSize, Qt, QUrl
else:
    from PyQt5.QtCore import QBuffer, QIODevice, QRectF, QSize, Qt, QUrl
if USE_QT6:
    from PySide6.QtGui import (
        QColor,
        QDesktopServices,
        QFont,
        QImage,
        QPainter,
        QPen,
        QTextBlockFormat,
        QTextCursor,
        QTextOption,
    )
else:
    from PyQt5.QtGui import (
        QColor,
        QDesktopServices,
        QFont,
        QImage,
        QPainter,
        QPen,
        QTextBlockFormat,
        QTextCursor,
        QTextOption,
    )
if USE_QT6:
    from PySide6.QtWidgets import (
        QDialog,
        QFrame,
        QHBoxLayout,
        QLabel,
        QListWidget,
        QListWidgetItem,
        QPushButton,
        QTextBrowser,
        QVBoxLayout,
    )
else:
    from PyQt5.QtWidgets import (
        QDialog,
        QFrame,
        QHBoxLayout,
        QLabel,
        QListWidget,
        QListWidgetItem,
        QPushButton,
        QTextBrowser,
        QVBoxLayout,
    )

try:
    from ui_theme import set_widget_variant, svg_icon
except Exception:
    set_widget_variant = None
    svg_icon = None


SUPPORT_URL = "https://buymeacoffee.com/adil7sai"
CREATOR_HANDLE = "\u200e@adil7sai"


def _get_tool_icon_fn():
    for mod_name in ("cleaner", "__main__"):
        m = sys.modules.get(mod_name)
        if m is not None and hasattr(m, "create_custom_tool_icon"):
            return m.create_custom_tool_icon
    return None


def _qimage_to_data_uri(img: QImage) -> str:
    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "PNG")
    raw = bytes(buf.data())
    buf.close()
    return "data:image/png;base64," + base64.b64encode(raw).decode("ascii")


@lru_cache(maxsize=48)
def _icon_data_uri(icon_name: str, badge: str = "", color: str = "#93c5fd") -> str:
    fn = _get_tool_icon_fn()
    if fn is not None:
        try:
            ico = fn(icon_name, badge, QSize(44, 30), color)
            pm = ico.pixmap(44, 30)
            if not pm.isNull():
                return _qimage_to_data_uri(pm.toImage())
        except Exception:
            pass
    if svg_icon is not None:
        try:
            pm = svg_icon(icon_name, color, 24).pixmap(28, 28)
            if not pm.isNull():
                return _qimage_to_data_uri(pm.toImage())
        except Exception:
            pass
    return ""


@lru_cache(maxsize=48)
def _render_workflow_banner() -> str:
    w, h = 560, 96
    img = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
    img.fill(QColor("#111622"))
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setRenderHint(QPainter.TextAntialiasing, True)

    steps = [
        ("1", "افتح الفصل", "#0e7490", "#67e8f9"),
        ("2", "بيّض ورمّم", "#991b1b", "#fca5a5"),
        ("3", "جهّز النص", "#5b21b6", "#d8b4fe"),
        ("4", "نسّق الفقاعات", "#1e40af", "#93c5fd"),
        ("5", "صدّر الفصل", "#065f46", "#6ee7b7"),
    ]
    bw, bh = 94, 68
    gap = 16
    start_x = w - 14 - bw
    y = 14

    f_num = QFont("Bahij Nassim", 13, QFont.Bold)
    f_lbl = QFont("Bahij Nassim", 11, QFont.Bold)

    for idx, (num, title, bg, border) in enumerate(steps):
        x = start_x - idx * (bw + gap)
        rect = QRectF(x, y, bw, bh)
        p.setBrush(QColor(bg))
        p.setPen(QPen(QColor(border), 1.6))
        p.drawRoundedRect(rect, 9, 9)

        p.setFont(f_num)
        p.setPen(QColor("#ffffff"))
        p.drawText(QRectF(x, y + 6, bw, 24), Qt.AlignCenter, num)

        p.setFont(f_lbl)
        p.setPen(QColor("#f8fafc"))
        p.drawText(QRectF(x + 3, y + 32, bw - 6, 30), Qt.AlignCenter | Qt.TextWordWrap, title)

        if idx < len(steps) - 1:
            ax1 = x - 2
            ax2 = x - gap + 2
            ay = y + bh / 2.0
            p.setPen(QPen(QColor("#94a3b8"), 2.0))
            p.drawLine(int(ax1), int(ay), int(ax2), int(ay))
            p.drawLine(int(ax2), int(ay), int(ax2 + 5), int(ay - 4))
            p.drawLine(int(ax2), int(ay), int(ax2 + 5), int(ay + 4))

    p.end()
    return _qimage_to_data_uri(img)


@lru_cache(maxsize=48)
def _render_layers_diagram() -> str:
    w, h = 540, 124
    img = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
    img.fill(QColor("#111622"))
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setRenderHint(QPainter.TextAntialiasing, True)

    cards = [
        ("التبييض (أحمر)", "لفقاعات الحوار البيضاء", "B / E", "#7f1d1d", "#f87171"),
        ("الترميم (بنفسجي)", "للنص فوق الرسم والمؤثرات", "⇧B / ⇧E / R", "#581c87", "#c084fc"),
        ("الستر (زمردي)", "تلوين محصور داخل الحدود", "M / ⇧M", "#115e59", "#5eead4"),
    ]
    cw, ch = 162, 98
    gap = 14
    start_x = w - 12 - cw
    y = 13

    f_t = QFont("Bahij Nassim", 12, QFont.Bold)
    f_d = QFont("Bahij Nassim", 10)
    f_k = QFont("Monospace", 10, QFont.Bold)

    for idx, (title, desc, key, bg, brd) in enumerate(cards):
        x = start_x - idx * (cw + gap)
        p.setBrush(QColor("#1a2030"))
        p.setPen(QPen(QColor(brd), 1.6))
        p.drawRoundedRect(QRectF(x, y, cw, ch), 9, 9)

        p.setBrush(QColor(bg))
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(QRectF(x + 7, y + 7, cw - 14, 26), 6, 6)

        p.setFont(f_t)
        p.setPen(QColor("#ffffff"))
        p.drawText(QRectF(x + 7, y + 7, cw - 14, 26), Qt.AlignCenter, title)

        p.setFont(f_d)
        p.setPen(QColor("#e2e8f0"))
        p.drawText(QRectF(x + 6, y + 36, cw - 12, 26), Qt.AlignCenter | Qt.TextWordWrap, desc)

        p.setBrush(QColor("#0f172a"))
        p.setPen(QPen(QColor(brd), 1.0))
        p.drawRoundedRect(QRectF(x + 26, y + 68, cw - 52, 22), 5, 5)
        p.setFont(f_k)
        p.setPen(QColor(brd))
        p.drawText(QRectF(x + 26, y + 68, cw - 52, 22), Qt.AlignCenter, key)

    p.end()
    return _qimage_to_data_uri(img)


def _ic(icon_name: str, badge: str = "", color: str = "#93c5fd") -> str:
    uri = _icon_data_uri(icon_name, badge, color)
    if not uri:
        return f'<b>({badge})</b>' if badge else ""
    return f'<img src="{uri}" width="26" height="18" style="vertical-align:middle; margin:0 2px;"/>'


_HL_TAG_SPLIT_RE = re.compile(r'(<[^>]+>)')
_HL_QUOTE_RE = re.compile(r'(«[^»]+»)')
_HL_KEY_TERM_RE = re.compile(
    r'(?<![A-Za-z0-9_])('
    r'Ctrl\+Shift\+[A-Z]|Ctrl\+[A-Z]|Shift\+[A-Z]|'
    r'Shift|Ctrl|Alt|Space|Enter|'
    r'Gemini Pro|Gemini|Lite|Word|API|'
    r'PSD|SRT|ASS|TXT|IDML|PNG|JPG|WEBP|1–150 px'
    r')(?![A-Za-z0-9_])'
)
_HL_SINGLE_KEY_RE = re.compile(r'\(([A-Z])\)')


def _highlight_help_body(body: str) -> str:
    """تلوين أسماء الأزرار «...» والاختصارات والمصطلحات المميزة داخل الشروحات دون المساس بوسوم HTML."""
    if not body:
        return ""
    parts = _HL_TAG_SPLIT_RE.split(body)
    out = []
    for part in parts:
        if not part or part.startswith('<'):
            out.append(part)
            continue
        p = _HL_QUOTE_RE.sub(r'<b style="color:#fde68a;">\1</b>', part)
        p = _HL_KEY_TERM_RE.sub(r'<b style="color:#7dd3fc;">\1</b>', p)
        p = _HL_SINGLE_KEY_RE.sub(r'<b style="color:#fbbf24;">(\1)</b>', p)
        out.append(p)
    return "".join(out)


def _item(title: str, body: str, dot_color: str = "#38bdf8") -> str:
    return (
        f'<p dir="rtl" align="justify" style="margin: 7px 0; line-height: 118%; text-align: justify;">'
        f'<span style="color:{dot_color}; font-weight:bold;">◆</span> '
        f'<b style="color:{dot_color};">{title}:</b> '
        f'<span style="color:#dbe4f0;">{_highlight_help_body(body)}</span></p>'
    )


class MutarrisHelpDialog(QDialog):
    """نافذة دليل استخدام المُطَرِّس بلس بمحاذاة عربية يمنى كاملة وحجم متوازن وخط مقروء."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setLayoutDirection(Qt.RightToLeft)
        self.setWindowTitle("دليل استخدام المُطَرِّس بلس")
        self.setMinimumSize(680, 450)
        self.resize(780, 540)
        self.setSizeGripEnabled(True)
        self.setStyleSheet("""
            QDialog { background-color: #121621; color: #e2e8f0; }
            QListWidget {
                background-color: #171c29;
                border: 1px solid #2b3447;
                border-radius: 8px;
                padding: 4px;
                font-size: 13px;
                font-weight: 600;
            }
            QListWidget::item { padding: 8px 10px; border-radius: 6px; color: #cbd5e1; }
            QListWidget::item:selected { background-color: #1d4ed8; color: #ffffff; }
            QListWidget::item:hover:!selected { background-color: #232c40; }
            QTextBrowser {
                background-color: #171c29;
                border: 1px solid #2b3447;
                border-radius: 8px;
                padding: 12px 14px;
                color: #e2e8f0;
            }
        """)

        self._pages = self._build_pages()
        self._build_ui()
        self.nav_list.setCurrentRow(0)

    def _html_shell(self, inner: str) -> str:
        return (
            '<html dir="rtl">'
            '<body dir="rtl" style="direction:rtl; text-align:right; color:#e2e8f0; '
            "font-family:'Noto Sans Arabic UI','Segoe UI','Cairo','Tajawal','Tahoma',sans-serif; "
            'font-size:13px; line-height:120%;">'
            f'{inner}'
            '</body></html>'
        )

    def _apply_strict_rtl(self):
        """فرض اتجاه اليمين إلى اليسار والمحاذاة اليمنى الفعلية على كل فقرات المستند في Qt 5."""
        doc = self.viewer.document()
        opt = QTextOption()
        opt.setTextDirection(Qt.RightToLeft)
        opt.setAlignment(Qt.AlignRight | Qt.AlignAbsolute)
        doc.setDefaultTextOption(opt)

        cur = QTextCursor(doc)
        blk = doc.firstBlock()
        while blk.isValid():
            cur.setPosition(blk.position())
            bfmt = blk.blockFormat()
            cur_align = bfmt.alignment()
            is_centered = bool(cur_align & Qt.AlignHCenter) and not bool(cur_align & (Qt.AlignLeft | Qt.AlignRight))
            is_heading = bfmt.headingLevel() > 0 or bool(blk.text().startswith("المُطَرِّس بلس —"))
            in_table = cur.currentTable() is not None
            new_fmt = QTextBlockFormat(bfmt)
            new_fmt.setLayoutDirection(Qt.RightToLeft)
            if is_centered:
                new_fmt.setLineHeight(115, QTextBlockFormat.LineHeightTypes.ProportionalHeight.value if USE_QT6 else QTextBlockFormat.ProportionalHeight)
            elif is_heading or in_table:
                new_fmt.setAlignment(Qt.AlignRight | Qt.AlignAbsolute)
                new_fmt.setLineHeight(115, QTextBlockFormat.LineHeightTypes.ProportionalHeight.value if USE_QT6 else QTextBlockFormat.ProportionalHeight)
            else:
                new_fmt.setAlignment(Qt.AlignJustify)
                new_fmt.setLineHeight(118, QTextBlockFormat.LineHeightTypes.ProportionalHeight.value if USE_QT6 else QTextBlockFormat.ProportionalHeight)
            cur.setBlockFormat(new_fmt)
            blk = blk.next()

    def _build_pages(self):
        wf_uri = _render_workflow_banner()
        ly_uri = _render_layers_diagram()

        tools_rows = [
            ("select", "V", "#90caf9", "التحديد (V)", "تحديد النصوص وتحريكها وتعديلها، ومع Ctrl + سحب يسار ترسم مضلع تبييض حر للفقاعات غير المنتظمة."),
            ("pan", "H", "#ffcc80", "اليد (H)", "تحريك الصفحة بالسحب (أو بالضغط المستمر على Space)."),
            ("compare", "C", "#80deea", "قبل / بعد (C)", "خط فاصل لمقارنة الأصل بالتعديلات."),
            ("show_original", "O", "#a5f3fc", "عرض الأصل (O)", "إظهار الصفحة الخام مؤقتًا مع بقاء الأدوات فعّالة."),
            ("bleach_brush", "B", "#ef9a9a", "فرشاة التبييض (B)", "رسم منطقة التبييض الحمراء للفقاعات البيضاء."),
            ("bleach_eraser", "E", "#ffcc80", "ممحاة التبييض (E)", "مسح طبقة التبييض فقط دون المساس بالترميم."),
            ("inpaint_brush", "⇧B", "#e1bee7", "موسّعة الترميم (Shift+B)", "رسم التحديد البنفسجي للنصوص فوق الرسم."),
            ("inpaint_eraser", "⇧E", "#f8bbd0", "ممسحة الترميم (Shift+E)", "استعادة الرسم الأصلي تحت طبقة الترميم."),
            ("inpaint_direct", "R", "#ea80fc", "ترميم مباشر (R)", "السحب فوق النص لمسحه وترميم خلفيته فورًا."),
            ("clone_stamp", "S", "#99f6e4", "فرشاة الاستنساخ (S)", "يمين (أو Alt + يسار) لالتقاط مصدر من التظليل النقطي أو الخلفية، ثم السحب باليسار فوق النص لنسخ النقشة."),
            ("modesty_brush", "M", "#80cbc4", "فرشاة الستر (M)", "تلوين محصور داخل حدود الخطوط | يمين لالتقاط الخامة."),
            ("modesty_eraser", "⇧M", "#ffab91", "ممحاة الستر (Shift+M)", "مسح طبقة الستر وحدها."),
            ("ai_region", "A", "#fde68a", "منطقة ذكية (A)", "سحب مستطيل حول شعار أو فقاعة لتنسيق نصها أو تنظيفها بمساعدة الذكاء الاصطناعي."),
            ("ai_fullpage", "", "#fde68a", "ضبط آلي للصفحة", "تشغيل التنسيق الذكي على الصفحة كاملةً بمساعدة الذكاء الاصطناعي."),
            ("free_text_tool", "T", "#7dd3fc", "نص حر (T)", "إضافة فقاعة نصية في أي موضع تنقر عليه (مع Shift تبقى الأداة نشطة)."),
            ("insert_image", "", "#38bdf8", "إضافة صورة", "إدراج صورة مستقلّة فوق الصفحة مع شريط تحكّم كامل بالتدوير والقلب والمنظور والقناع والشفافية."),
            ("find_replace", "Ctrl+F", "#93c5fd", "بحث واستبدال", "البحث والاستبدال في نصوص الصفحة الحالية أو الفصل كاملًا مع دعم التشكيل والتراجع."),
        ]

        tool_tr = []
        for ic_name, badge, col, title, desc in tools_rows:
            uri = _icon_data_uri(ic_name, badge, col)
            img_td = f'<img src="{uri}" width="40" height="27"/>' if uri else f'<b>{badge}</b>'
            tool_tr.append(
                '<tr>'
                f'<td align="right" style="padding:6px 8px; border-bottom:1px solid #263044; color:#dbe4f0; font-size:14px;">{_highlight_help_body(desc)}</td>'
                f'<td align="right" style="padding:6px 8px; border-bottom:1px solid #263044; color:{col}; font-weight:bold; width:155px; font-size:14px;">{title}</td>'
                f'<td align="center" style="padding:6px 6px; border-bottom:1px solid #263044; width:50px;">{img_td}</td>'
                '</tr>'
            )
        tools_table = (
            '<table dir="rtl" width="100%" cellspacing="0" cellpadding="0" '
            'style="background:#111622; border:1px solid #2b3447; border-collapse:collapse; margin-top:6px;">'
            + "".join(tool_tr)
            + '</table>'
        )

        # أيقونات الأدوات المدمجة داخل الشرح
        ic_bb = _ic("bleach_brush", "B", "#ef9a9a")
        ic_be = _ic("bleach_eraser", "E", "#ffcc80")
        ic_ib = _ic("inpaint_brush", "⇧B", "#e1bee7")
        ic_ie = _ic("inpaint_eraser", "⇧E", "#f8bbd0")
        ic_r = _ic("inpaint_direct", "R", "#ea80fc")
        ic_s = _ic("clone_stamp", "S", "#99f6e4")
        ic_m = _ic("modesty_brush", "M", "#80cbc4")
        ic_me = _ic("modesty_eraser", "⇧M", "#ffab91")
        ic_a = _ic("ai_region", "A", "#fde68a")
        ic_fp = _ic("ai_fullpage", "", "#fde68a")
        ic_t = _ic("free_text_tool", "T", "#7dd3fc")

        mouse_rows = [
            ("يمين داخل فقاعة", "ينزل السطر المنسوخ في الحافظة منسّقًا فورًا."),
            ("يمين فوق نص موضوع", "تبديل توزيع الأسطر إلى شكل بديل."),
            ("يمين فوق معاينة (حمراء أو بنفسجية أو زرقاء)", "استبعاد الفقاعة أو القطعة وحذفها من المعاينة فورًا."),
            (f"يمين أثناء فرشاة الستر {ic_m}", "التقاط لون القماش وخامته من موضع النقر."),
            (f"يمين (أو Alt + يسار) أثناء الاستنساخ {ic_s}", "تحديد نقطة المصدر من التظليل النقطي أو الخلفية، ثم السحب باليسار فوق النص لنسخ النقشة."),
            ("يمين على مربعات الألوان السريعة", "تلوين الحدّ الخارجي للنص (واليسار لتلوين النص نفسه)."),
            ("يسار على نص موضوع", "تحديده للتحريك أو التدوير أو التكبير من المقابض؛ ونقرتان لتعديل نوع الخط."),
            ("Shift أو Ctrl + يسار (أو سحب مستطيل)", "تحديد عدة فقاعات لتعديل خطّها أو حجمها أو لونها معًا."),
            ("Alt + يسار فوق نصّين متراكبين", "نقل التحديد إلى الطبقة النصية السفلية."),
            ("Ctrl + سحب يسار (مع أداة التحديد V)", "رسم مضلع تبييض حر للفقاعات غير المنتظمة."),
            ("العجلة الوسطى (أو Space + سحب)", "تحريك الصفحة في أي وقت حتى أثناء استخدام الفرشاة. وShift + العجلة (أو [ و ]) لتغيير مقاس الفرشاة."),
        ]
        mouse_tr = []
        for act, eff in mouse_rows:
            mouse_tr.append(
                '<tr>'
                f'<td align="right" style="padding:7px 8px; border-bottom:1px solid #263044; color:#dbe4f0; font-size:14px;">{_highlight_help_body(eff)}</td>'
                f'<td align="right" style="padding:7px 8px; border-bottom:1px solid #263044; color:#93c5fd; font-weight:bold; width:235px; font-size:14px;">{act}</td>'
                '</tr>'
            )
        mouse_table = (
            '<table dir="rtl" width="100%" cellspacing="0" cellpadding="0" '
            'style="background:#111622; border:1px solid #2b3447; border-collapse:collapse; margin-top:6px;">'
            + "".join(mouse_tr)
            + '</table>'
        )

        return [
            (
                "نظرة سريعة",
                self._html_shell(
                    '<h2 dir="rtl" align="right" style="color:#7dd3fc; margin:0 0 8px 0; font-size:18px;">المُطَرِّس بلس — دليلك السريع</h2>'
                    '<p dir="rtl" align="right" style="color:#dbe4f0; margin:0 0 10px 0;">برنامج عربي متكامل لتبييض المانغا وترجمتها وتنسيقها وتصديرها بجودة عالية.</p>'
                    f'<p align="center" style="margin:8px 0;"><img src="{wf_uri}" width="520"/></p>'
                    + _item("افتح صورة أو فصلًا أو مجلدًا", "يمكنك اختيار إما صورة واحدة أو فصل أو مجلد، ولا حاجة لحفظ ملفات المشروع مستقلةً فهي تُحفظ مباشرةً في نفس مجلد الصورة أو الفصل. وما إن تفتح الفصل مرةً أخرى ستجد كافة تعديلاتك محفوظة.")
                    + _item("الأصل يبقى سليمًا دومًا", "التبييض والتنسيق والترميم والنصوص كل شيء يُحفظ مستقلًّا عن الصورة الأصلية، ويمكنك التراجع عن أي خطوة بـ Ctrl+Z.")
                    + _item("تصدير مرن للفصل أو الفصول كلها", "صدّر فصلًا واحدًا أو الفصول كلها صورًا مرقّمةً (1، 2، 3...) بصيغ عديدة أو مضغوطة، أو صدّرها ملفات PSD بطبقات نص حرة.")
                    + f'<p dir="rtl" align="right" style="background:#1e293b; border:1px solid #f59e0b; padding:10px 12px; margin-top:14px; font-size:14px;">'
                    f'<b style="color:#fde047;">صناعة وتطوير:</b> <span style="color:#ffffff;">{CREATOR_HANDLE}</span><br/>'
                    f'<span style="color:#cbd5e1;">أعجبك البرنامج أو وفّر عليك وقتًا؟ يمكنك دعمه من: </span>'
                    f'<a href="{SUPPORT_URL}" style="color:#fde047; font-weight:bold;">{SUPPORT_URL}</a></p>'
                ),
            ),
            (
                "القائمة اليمنى",
                self._html_shell(
                    '<h2 dir="rtl" align="right" style="color:#7dd3fc; margin:0 0 8px 0; font-size:18px;">القائمة اليمنى</h2>'
                    '<p dir="rtl" align="right" style="color:#dbe4f0; margin:0 0 8px 0;">لوحة التحكم الرئيسية، مرتّبة من الأعلى إلى الأسفل وفق خطوات العمل:</p>'
                    + _item("1. التبييض والترميم", f"اضبط لون التبييض ومسافة الأمان عن حافة الفقاعة، ثم اضغط «تبييض صفحة» أو «تبييض الكل» لكشف الفقاعات، و«ترميم صفحة» لمسح النصوص فوق الخلفيات. يمكنك أيضًا استخدام فرشاة التبييض {ic_bb} (B) أو ممحاة التبييض {ic_be} (E) لتعدّل على مقترح التبييض. والأمر نفسه ينطبق على الترميم. ويُقصد بالتبييض إزالة نصوص الفقاعات العادية، أما الترميم فإزالة نصوص الفقاعات الحرة أو المتداخلة مع الخلفية، وأدواته موسّعة الترميم {ic_ib} (Shift+B) وممسحة الترميم {ic_ie} (Shift+E). يمكنك إزالة المنطقة المقترحة بالنقر بالزر الأيمن.", "#2dd4bf")
                    + _item("2. الحافظة الذكية", "إذا كانت ترجمة الفصل موجودة لديك ملفًّا نصيًّا، أو ملف حلقة ما وأردت تفريغها للمانغا، أو بأي صيغة من TXT / SRT / ASS / IDML فيمكنك إما نسخها ولصقها أو استيرادها للبرنامج مباشرةً. ولوضع أي نص في فقاعة، انقر بالزر الأيمن على الفقاعة مباشرةً، حيث تتعامل الأداة مع كل سطر كفقاعة مستقلة.", "#60a5fa")
                    + _item("3. ترقيم الفقاعات", "يكشف فقاعات الصفحة ويرقّمها بالأزرق (\u200e#1، \u200e#2...) مع الخط المقترح. انقر يسارًا لتعديل الترتيب أو تبديل الخط، ويمينًا للاستبعاد، ثم اضغط ✓ لإنزال النصوص دفعةً واحدة.", "#a78bfa")
                    + _item("4. القوالب الجاهزة", "أزرار سريعة لقوالب تحفظها أنت أو فريقك لنصوص معينة (مثل حوار، صراخ، توتر، همس، انفعال، داكن، بطاقة، مؤثر صوتي...) تضبط الخط والتباعد والمطّ بنقرة واحدة، ويمكن تعديلها أو إضافة قوالب خاصة من + والإعدادات.", "#fbbf24")
                    + _item("5. اعتماد تعديلات الخطوط الدائمة", "يختلف عن القوالب الجاهزة: فالقالب يحفظ نمط حوار كامل (مثل صراخ أو همس)، بينما زر «اعتماد تعديلات الخطوط الدائمة» (داخل نافذة إدارة الخطوط) يحفظ ضبط كل خط عدّلتَه في الصفحة الحالية — مثل السماكة وتباعد الأسطر والمطّ — ليصبح الإعداد الافتراضي الدائم لذلك الخط متى اخترتَه لاحقًا من قائمة الخطوط أو عند التبديل بالنقر المزدوج أو في التنسيق التلقائي.", "#38bdf8")
                    + _item("6. محرّر النص والشعار والتصدير", "لضبط الخط والحجم والمنظور والتباعد والتمدد والتقويس والألوان والحدود وكل ما تحتاجه، تليه أزرار سريعة (بديل: لاقتراح تنظيم آخر للفقاعة، موحّد: يزيل التنسيق الخاص عن جزء من الفقاعة، فصل: لقسم النص الطويل قسمين ليناسب فقاعتين، نسخ، لصق التنسيق، حذف)، ثم بطاقة شعار الفريق (نصًّا أو صورةً) بحرية تعديل كاملة، وأخيرًا أزرار حفظ المشروع وتصدير الصور وPSD.", "#34d399")
                ),
            ),
            (
                "أزرار الفأرة",
                self._html_shell(
                    '<h2 dir="rtl" align="right" style="color:#7dd3fc; margin:0 0 8px 0; font-size:18px;">أزرار الفأرة</h2>'
                    '<p dir="rtl" align="right" style="color:#dbe4f0; margin:0 0 8px 0;">معرفة وظيفة كل زر تختصر عليك نصف وقت العمل على الفصل:</p>'
                    + mouse_table
                ),
            ),
            (
                "أدوات الشريط العلوي",
                self._html_shell(
                    '<h2 dir="rtl" align="right" style="color:#7dd3fc; margin:0 0 8px 0; font-size:18px;">أدوات الشريط العلوي</h2>'
                    + tools_table
                    + '<p dir="rtl" align="justify" style="color:#94a3b8; margin-top:10px; font-size:14px;">'
                    '<b style="color:#fde047;">ملاحظة:</b> '
                    + _highlight_help_body('شريط مقاس الفرشاة وحقل الرقم (1–150 px) ظاهران دائمًا؛ أما الأحجام السريعة (15 / 35 / 70 / 130) وأزرار التراجع والتكبير فمطوية خلف السهمين.')
                    + '</p>'
                    '<p dir="rtl" align="justify" style="color:#94a3b8; margin-top:6px; font-size:14px;">'
                    f'<b style="color:#5eead4;">شريط خصائص الفرشاة:</b> '
                    + _highlight_help_body(f'يظهر أسفل الشريط العلوي فقط عند تفعيل فرشاة الاستنساخ {ic_s} أو أدوات الستر {ic_m}{ic_me} (الأدوات التي يفرِق معها التدرّج والشفافية)، لضبط الشفافية (10%–100%) ونوع الفرشاة: <b>مصمتة</b> (حادة الحواف) أو <b>ناعمة الحواف</b> (تتدرّج من بؤرة غامقة إلى أطراف شفافة).')
                    + '</p>'
                    '<p dir="rtl" align="justify" style="color:#94a3b8; margin-top:6px; font-size:14px;">'
                    '<b style="color:#7dd3fc;">شريط أدوات الصورة:</b> '
                    + _highlight_help_body('يظهر أسفل الشريط العلوي عند تحديد أي صورة مضافة أو شعار مصوّر للقلب والتدوير والإمالة والمنظور الحر وقناع القصّ وعكسه والشفافية.')
                    + '</p>'
                ),
            ),
            (
                "التبييض والترميم والستر",
                self._html_shell(
                    '<h2 dir="rtl" align="right" style="color:#7dd3fc; margin:0 0 8px 0; font-size:18px;">التبييض والترميم والستر</h2>'
                    f'<p align="center" style="margin:8px 0;"><img src="{ly_uri}" width="510"/></p>'
                    + _item("التبييض (الأحمر)", f"لفقاعات الحوار البيضاء. وسّعه بـ {ic_bb} (B) أو امسحه بـ {ic_be} (E). وللفقاعات غير المنتظمة اضغط Ctrl واسحب بالزر الأيسر أثناء أداة التحديد (V) لرسم مضلع تبييض حر.", "#f87171")
                    + _item("الترميم (البنفسجي)", f"للنصوص فوق الخلفيات أو الملابس أو المؤثرات الصوتية. استخدم {ic_r} (R) للترميم المباشر، و{ic_ib} (Shift+B) لتوسيع التحديد، و{ic_ie} (Shift+E) لاستعادة الأصل.", "#c084fc")
                    + _item("الستر الذكي (الزمردي)", f"يلوّن داخل الحدود المغلقة فقط فلا يتجاوز حواف الرسم. انقر يمينًا لالتقاط خامة القماش، وShift + يسار لتعبئة المنطقة المغلقة فورًا، أو امسحها بـ {ic_me} (Shift+M).", "#2dd4bf")
                ),
            ),
            (
                "تنسيق النصوص والتأثيرات",
                self._html_shell(
                    '<h2 dir="rtl" align="right" style="color:#7dd3fc; margin:0 0 8px 0; font-size:18px;">تنسيق النصوص والتأثيرات</h2>'
                    + _item("تخصيص كلمة داخل الفقاعة", "ظلّل الكلمة في مربع التعديل لتغيير حجمها أو لونها أو سماكتها منفردةً، واضغط «موحّد» لإعادة الفقاعة كلها لنمط واحد.", "#38bdf8")
                    + _item("نسخ التنسيق ولصقه", "حدّد فقاعةً واضغط «نسخ» (Ctrl+C)، ثم حدّد أخرى واضغط «لصق التنسيق» (Ctrl+Shift+V) لنقل الخط والحجم واللون والتدرّج والحدود والتباعد دون تغيير النص.", "#c084fc")
                    + _item("الحدّ المزدوج", "فعّل «حدّ ثانٍ» بجانب قائمة الحدّ الخارجي واضبط مقاسه ولونه لإضافة إطار إضافي في العناوين والمؤثرات.", "#f472b6")
                    + _item("التدرّج اللوني", "من نافذة لون النص، اختر «تدرّج» ثم «خطي» أو «دائري»؛ أضِف حتى 10 ألوان (+) أو احذف (−)، واسحب مؤشرات الألوان أو اضبط «الموضع» لقوّة كل لون ومساحته، وفي الدائري اضبط «المدى» وفي الخطي اضبط «الزاوية»، ثم اضغط «تطبيق التدرّج».", "#fb923c")
                    + _item("التقويس والمنظور وقناع القصّ", "اثنِ النص كقوس أو موجة أو علم من «التقويس»؛ واسحب الزوايا الأربع من «منظور حر» لمطابقة الأسطح المائلة؛ واخفِ جزءًا من النص خلف عنصر أو حافة إطار عبر «قناع قصّ» أو «عكس القناع».", "#fbbf24")
                    + _item("مدّ السطور بالكشيدة", "يمدّ خيار «مشدود الطرفين» الكلمات العربية بتناسق على عرض الفقاعة حتى مع فصل الأسطر يدويًّا بـ Enter.", "#34d399")
                    + _item("النصوص الأجنبية وتقسيم الأسطر", "إذا كتبت نصًّا أعجميًّا خالصًا دون حروف عربية يتحوّل الاتجاه تلقائيًّا لليسار فتظهر علامات الترقيم في موضعها الصحيح، وتبقى الأسطر اليدوية كما أدخلتَها بـ Enter.", "#7dd3fc")
                ),
            ),
            (
                "متقدم وتخصيص الشريط",
                self._html_shell(
                    '<h2 dir="rtl" align="right" style="color:#7dd3fc; margin:0 0 8px 0; font-size:18px;">متقدم وتخصيص الشريط</h2>'
                    '<p dir="rtl" align="right" style="color:#dbe4f0; margin:0 0 8px 0;">اضغط السهم في بداية الشريط العلوي لإظهار الأدوات الإضافية برموزها (مع أزرار التراجع والتكبير)، وأعد ترتيبها أو اختر ما يظهر منها وما يُطوى خلف السهم برمز الترس.</p>'
                    + _item("1. تنظيف الصور وتصحيح التباين", "يزيل الاصفرار ويصفّي بياض الورق ويعمّق سواد الحبر لصفحة أو للفصل كاملًا.", "#fbbf24")
                    + _item("2. التدقيق السريع للفصل", "يعرض حوارات الفصل في شاشة واحدة قابلة للتعديل المباشر بجانب معاينة مصوّرة لكل فقاعة مع فلاتر رؤوس الأعمدة وتلوين تعديلات المدقّق فقط (الإضافات بالأخضر والمحذوفات بالأحمر المشطوب مع بقائها بعد إعادة التشغيل)، وتنبيهات القاموس الذكية، وزر «تصدير Word» لتصدير نصوص الفصل مرتّبةً بالصفحات مع إبراز التعديلات.", "#34d399")
                    + _item("3. القاموس", "عام افتراضيًّا لكل أعمالك، ويمكنك من داخله إنشاء قواميس مخصّصة لكل عمل والتبديل بينها، وتوحيد الفصل بضغطة واحدة وإرساله تلقائيًّا مع اقتراح الترجمة (ويتجاهل المطّات عند الفحص).", "#c084fc")
                    + _item("4. حزمة إعدادات الفريق", "تصدير واستيراد ملف واحد يضم القوالب والخطوط وإعدادات الشعار النصي والقاموس وترتيب الشريط، مع خيار الدمج أو الاستبدال.", "#f472b6")
                    + _item(f"5. النص الحر {ic_t} (T) والمحاذاة المغناطيسية", f"تضيف أداة {ic_t} (T) فقاعة نصية عند النقر في أي موضع (اضغط Shift لإبقائها نشطة)، وتساعدك الخطوط المغناطيسية على التوسيط الدقيق مع الفقاعة والصفحة وبقية النصوص.", "#60a5fa")
                    + _item("6. إضافة صور مستقلّة على الصفحة", "من أيقونة إضافة صورة في الشريط العلوي، يمكنك إدراج أي صورة (PNG/JPG/WEBP) فوق الصفحة مع تحكّم كامل: ثمانية مقابض تحجيم، مقبض تدوير وزاوية، قلب أفقي وعمودي، إمالة X/Y، منظور حر، قناع قصّ وعكسه، شفافية، وحذف، مع دعم كامل للتراجع والإعادة.", "#2dd4bf")
                    + _item("7. البحث والاستبدال (Ctrl+F) ونقطة الأمان", "ابحث واستبدل في نصوص الصفحة أو الفصل كاملًا من الشريط العلوي أو تبويب الأدوات المتقدمة، واستخدم زرَّي «حفظ نقطة أمان» و«استعادة نقطة الأمان» متى أردت الرجوع إلى حالة سابقة مضمونة.", "#93c5fd")
                ),
            ),
            (
                "العمل الجماعي للفريق",
                self._html_shell(
                    '<h2 dir="rtl" align="right" style="color:#7dd3fc; margin:0 0 8px 0; font-size:18px;">العمل الجماعي للفريق</h2>'
                    '<p dir="rtl" align="right" style="color:#dbe4f0; margin:0 0 8px 0;">مسار العمل البسيط لتمرير الفصل بين أعضاء الفريق بملف واحد:</p>'
                    + _item("1. المبيّض", "يفتح صور الفصل الخام، يبيّض ويرمّم الصفحات، ثم يفتح تبويب «الأدوات المتقدمة» ويضغط «مشاركة وتسليم الفصل...» لتصدير حزمة كاملة بالصور (أو خفيفة إذا كانت الصور عند المنسّق).", "#f87171")
                    + _item("2. المترجم", "إذا كان يستخدم المُطَرِّس بلس يستورد الحزمة ويملأ «سطور الحلقة»، وإذا لم يستخدمه ترسل له ملف نصي أو Word ليعيده لك.", "#38bdf8")
                    + _item("3. المنسّق", "يستورد حزمة الفصل فتعود الأقنعة والنصوص والقاموس فورًا، وينسّق الفقاعات بالقوالب، ثم يصدّرها للمدقّق.", "#c084fc")
                    + _item("4. المدقّق", "يراجع كل الفقاعات في «التدقيق السريع» ويكتب الملاحظات أو يصدّر Word، ثم يعيد الحزمة للمنسّق لإخراج الفصل النهائي.", "#34d399")
                    + _item("متى أستخدم «حزمة إعدادات الفريق»؟", "مرة واحدة عند تأسيس الفريق لتوحيد الخطوط والقوالب والشعار والقاموس وترتيب الشريط بين الجميع.", "#fde047")
                ),
            ),
            (
                "جدول المطابقة والتصدير",
                self._html_shell(
                    '<h2 dir="rtl" align="right" style="color:#7dd3fc; margin:0 0 8px 0; font-size:18px;">جدول مطابقة الأنمي والترجمة والتصدير</h2>'
                    + _item("جدول مطابقة الأنمي (جدول الترجمة)", "أهم أداة في البرنامج لتسريع ترجمة المانغا المقتبسة من الأنمي! افتح زر «جدول الترجمة» ليقرأ فقاعات الفصل اليابانية دون إنترنت، ثم استورد ملف ترجمة الحلقة (SRT أو ASS) — ويمكنك إضافة أكثر من ملف حلقة معًا — ليطابق أسطر الحلقة العربية مع فقاعات المانغا تلقائيًّا مع الحفاظ على النص العربي حرفًا بحرف. يمكنك تفعيل زر «فوريغانا» لإظهار نطق الكانجي فوق النص الياباني (في كلٍّ من جدول الترجمة والتدقيق السريع)، واستخدام فلاتر رؤوس الأعمدة وزر «ملء تلقائي» للتعبيرات القصيرة وزر «كشف المفقود»، والتعديل داخل الجدول مباشرةً، وفصله كنافذة مستقلة أو تثبيته بالأسفل، وتطبيق الصف المحدّد أو الصفحة الحالية أو الفصل كاملًا بضغطة واحدة.", "#38bdf8")
                    + _item(f"الترجمة والضبط الآلي عبر API {ic_a}{ic_fp}", f"أضف مفتاح API (مثل Gemini) من إعدادات API لتفعيل الترجمة بالسياق وأداة «المنطقة الذكية» {ic_a} و«ضبط آلي للصفحة» {ic_fp}. يُنصح بنموذج قوي مثل Gemini Pro، وتجنّب نماذج Lite في التحليل البصري.", "#a78bfa")
                    + _item("الحفظ والتصدير", "Ctrl+S لحفظ المشروع، وCtrl+Shift+S لتصدير صور الفصل. ويمكن تصدير عدة فصول معًا من أسفل القائمة اليسرى، أو التصدير بصيغة PSD. وتعمل جميع الاختصارات بسلاسة سواء كانت لوحة المفاتيح عربيةً أو إنجليزيةً.", "#34d399")
                ),
            ),
        ]

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        body = QHBoxLayout()
        body.setSpacing(10)

        # القائمة الجانبية اليمنى + بطاقة الصانع
        side_col = QVBoxLayout()
        side_col.setSpacing(8)

        brand = QFrame()
        brand.setStyleSheet(
            "QFrame { background: #1a2234; border: 1px solid #334155; border-radius: 8px; }"
        )
        brand_l = QVBoxLayout(brand)
        brand_l.setContentsMargins(10, 8, 10, 8)
        brand_l.setSpacing(2)
        t_lbl = QLabel("المُطَرِّس بلس")
        t_lbl.setStyleSheet("color: #7dd3fc; font-weight: 800; font-size: 15px; border: none;")
        c_lbl = QLabel(f"صناعة وتطوير: {CREATOR_HANDLE}")
        c_lbl.setStyleSheet("color: #fde047; font-size: 12px; font-weight: 600; border: none;")
        brand_l.addWidget(t_lbl)
        brand_l.addWidget(c_lbl)
        side_col.addWidget(brand)

        self.nav_list = QListWidget()
        self.nav_list.setFixedWidth(190)
        for title, _html in self._pages:
            self.nav_list.addItem(QListWidgetItem(title))
        self.nav_list.currentRowChanged.connect(self._on_page_changed)
        side_col.addWidget(self.nav_list, 1)

        body.addLayout(side_col)

        self.viewer = QTextBrowser()
        self.viewer.setLayoutDirection(Qt.RightToLeft)
        self.viewer.setOpenExternalLinks(True)
        body.addWidget(self.viewer, 1)

        root.addLayout(body, 1)

        # الشريط السفلي
        bottom = QHBoxLayout()
        bottom.setSpacing(8)

        credit_lbl = QLabel(f"المُطَرِّس بلس — المطوّر الأصلي {CREATOR_HANDLE}")
        credit_lbl.setStyleSheet("color: #94a3b8; font-size: 12px;")
        bottom.addWidget(credit_lbl)
        bottom.addStretch()

        self.btn_support = QPushButton("ادعمني من: ")
        self.btn_support.setLayoutDirection(Qt.LeftToRight)
        if svg_icon is not None:
            self.btn_support.setIcon(svg_icon("coffee", "#1c1917", 15))
            self.btn_support.setIconSize(QSize(15, 15))
        self.btn_support.setFixedHeight(32)
        self.btn_support.setStyleSheet("""
            QPushButton {
                background-color: #facc15;
                color: #1c1917;
                font-weight: 800;
                border: 1px solid #fde047;
                border-radius: 7px;
                padding: 0 12px;
                font-size: 12px;
            }
            QPushButton:hover { background-color: #fde047; }
        """)
        self.btn_support.setToolTip(f"فتح صفحة الدعم: {SUPPORT_URL}")
        self.btn_support.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(SUPPORT_URL)))
        bottom.addWidget(self.btn_support)

        btn_tour = QPushButton("جولة تعريفية سريعة")
        btn_tour.setFixedHeight(32)
        if svg_icon is not None:
            btn_tour.setIcon(svg_icon("book-open", "#c4b5fd", 14))
            btn_tour.setIconSize(QSize(14, 14))
        if set_widget_variant is not None:
            set_widget_variant(btn_tour, "secondary")
        btn_tour.clicked.connect(self._launch_onboarding_tour)
        bottom.addWidget(btn_tour)

        btn_close = QPushButton("إغلاق")
        btn_close.setFixedHeight(32)
        if set_widget_variant is not None:
            set_widget_variant(btn_close, "secondary")
        btn_close.clicked.connect(self.accept)
        bottom.addWidget(btn_close)

        root.addLayout(bottom)
        if USE_QT6:
            from quick_workspace import commands
            commands(self, bottom, [
                ("جولة سريعة", "visibility", btn_tour),
                ("دعم المطوّر", "open_with", self.btn_support),
                ("إغلاق", "close", btn_close),
            ])

    def _launch_onboarding_tour(self):
        parent = self.parent()
        self.accept()
        if parent is not None and hasattr(parent, "start_onboarding_tour"):
            if USE_QT6:
                from PySide6.QtCore import QTimer
            else:
                from PyQt5.QtCore import QTimer
            QTimer.singleShot(120, parent.start_onboarding_tour)

    def _on_page_changed(self, row: int):
        if 0 <= row < len(self._pages):
            self.viewer.setHtml(self._pages[row][1])
            self._apply_strict_rtl()
