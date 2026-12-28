"""
CleanManga (المُطَرِّس) — Unified Studio Dark Design System & SVG Icon Library.

Zero external dependencies beyond PyQt5 (including PyQt5.QtSvg) and stdlib.
"""

import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import types

from PyQt5.QtCore import QByteArray, QEvent, QLocale, QObject, QPoint, QPointF, QRect, QRectF, QSize, Qt, QUrl
from PyQt5.QtGui import (
    QColor, QDesktopServices, QFont, QFontDatabase, QIcon, QLinearGradient,
    QPainter, QPalette, QPixmap, QRadialGradient,
)
from PyQt5.QtSvg import QSvgRenderer
from PyQt5.QtWidgets import (
    QApplication, QColorDialog, QFrame, QGridLayout, QHBoxLayout, QHeaderView,
    QLabel, QLineEdit, QPushButton, QSlider, QSpinBox, QStackedWidget,
    QStyle, QStyleOptionButton, QStylePainter, QVBoxLayout, QWidget,
)

PRIMARY_FONT_FAMILY = "Noto Sans Arabic UI"
FONT_STACK = "'Noto Sans Arabic UI', 'Segoe UI', 'Cairo', 'Tajawal', 'Tahoma', 'DejaVu Sans', sans-serif"

# Studio Dark palette tokens
C_BG_WINDOW = "#16171d"
C_BG_CANVAS = "#111217"
C_BG_CARD = "#1e2029"
C_BG_INPUT = "#14161c"
C_BG_CONTROL = "#252836"
C_BG_CONTROL_HOVER = "#2f3345"
C_BORDER_CARD = "#2c2f3e"
C_BORDER_INPUT = "#32374a"
C_BORDER_CONTROL = "#363b4f"

C_TEXT_PRIMARY = "#edf1f7"
C_TEXT_SECONDARY = "#9aa4b8"
C_TEXT_MUTED = "#6c758a"

C_ACCENT_BLUE = "#2563eb"
C_ACCENT_BLUE_HOVER = "#3b82f6"
C_ACCENT_BLUE_PRESSED = "#1d4ed8"

C_ACCENT_GREEN = "#15803d"
C_ACCENT_GREEN_HOVER = "#16a34a"
C_ACCENT_GREEN_PRESSED = "#166534"

C_ACCENT_RED = "#b91c1c"
C_ACCENT_RED_HOVER = "#dc2626"
C_ACCENT_RED_PRESSED = "#991b1b"

C_ACCENT_TEAL = "#0f766e"
C_ACCENT_TEAL_HOVER = "#0d9488"
C_ACCENT_TEAL_PRESSED = "#115e59"

C_ACCENT_AMBER = "#c2410c"
C_ACCENT_AMBER_HOVER = "#ea580c"
C_ACCENT_AMBER_PRESSED = "#9a3412"
C_ACCENT_AMBER_DARK = "#9a3412"
C_ACCENT_AMBER_DARK_HOVER = "#c2410c"
C_ACCENT_AMBER_DARK_PRESSED = "#7c2d12"

C_ACCENT_PURPLE = "#6d28d9"
C_ACCENT_PURPLE_HOVER = "#7c3aed"
C_ACCENT_PURPLE_PRESSED = "#5b21b6"
C_ACCENT_PURPLE_DARK = "#5b21b6"
C_ACCENT_PURPLE_DARK_HOVER = "#6d28d9"
C_ACCENT_PURPLE_DARK_PRESSED = "#4c1d95"

# Clean 24x24 Lucide-style stroke SVG icon bodies
_SVG_PATHS = {
    "save": (
        '<path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z"/>'
        '<polyline points="17 21 17 13 7 13 7 21"/>'
        '<polyline points="7 3 7 8 15 8"/>'
    ),
    "export": (
        '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>'
        '<polyline points="17 8 12 3 7 8"/>'
        '<line x1="12" y1="3" x2="12" y2="15"/>'
    ),
    "layers": (
        '<polygon points="12 2 2 7 12 12 22 7 12 2"/>'
        '<polyline points="2 17 12 22 22 17"/>'
        '<polyline points="2 12 12 17 22 12"/>'
    ),
    "folder": (
        '<path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/>'
    ),
    "image-plus": (
        '<rect x="3" y="3" width="18" height="18" rx="2" ry="2"/>'
        '<circle cx="8.5" cy="8.5" r="1.5"/>'
        '<polyline points="21 15 16 10 5 21"/>'
    ),
    "trash": (
        '<polyline points="3 6 5 6 21 6"/>'
        '<path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/>'
        '<path d="M10 11v6"/>'
        '<path d="M14 11v6"/>'
        '<path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"/>'
    ),
    "x": (
        '<line x1="18" y1="6" x2="6" y2="18"/>'
        '<line x1="6" y1="6" x2="18" y2="18"/>'
    ),
    "check": '<polyline points="20 6 9 17 4 12"/>',
    "refresh": (
        '<polyline points="23 4 23 10 17 10"/>'
        '<path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/>'
    ),
    "chevron-left": '<polyline points="15 18 9 12 15 6"/>',
    "chevron-right": '<polyline points="9 18 15 12 9 6"/>',
    "chevron-down": '<polyline points="6 9 12 15 18 9"/>',
    "settings": (
        '<circle cx="12" cy="12" r="3"/>'
        '<path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06'
        'a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09'
        'A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83'
        'l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09'
        'A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83'
        'l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09'
        'a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83'
        'l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09'
        'a1.65 1.65 0 0 0-1.51 1z"/>'
    ),
    "plus": (
        '<line x1="12" y1="5" x2="12" y2="19"/>'
        '<line x1="5" y1="12" x2="19" y2="12"/>'
    ),
    "search": (
        '<circle cx="11" cy="11" r="8"/>'
        '<line x1="21" y1="21" x2="16.65" y2="16.65"/>'
    ),
    "sparkles": (
        '<path d="M12 3l1.9 5.8a2 2 0 0 0 1.3 1.3L21 12l-5.8 1.9a2 2 0 0 0-1.3 1.3L12 21'
        'l-1.9-5.8a2 2 0 0 0-1.3-1.3L3 12l5.8-1.9a2 2 0 0 0 1.3-1.3L12 3z"/>'
    ),
    "clipboard": (
        '<path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"/>'
        '<rect x="8" y="2" width="8" height="4" rx="1" ry="1"/>'
    ),
    "file-text": (
        '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>'
        '<polyline points="14 2 14 8 20 8"/>'
        '<line x1="16" y1="13" x2="8" y2="13"/>'
        '<line x1="16" y1="17" x2="8" y2="17"/>'
        '<line x1="10" y1="9" x2="8" y2="9"/>'
    ),
    "palette": (
        '<circle cx="13.5" cy="6.5" r="0.8"/>'
        '<circle cx="17.5" cy="10.5" r="0.8"/>'
        '<circle cx="8.5" cy="7.5" r="0.8"/>'
        '<circle cx="6.5" cy="12.5" r="0.8"/>'
        '<path d="M12 2C6.5 2 2 6.5 2 12s4.5 10 10 10c.93 0 1.5-.67 1.5-1.5 0-.39-.15-.74-.39-1.01'
        '-.23-.26-.38-.61-.38-.99 0-.83.67-1.5 1.5-1.5H16c3.31 0 6-2.69 6-6 0-4.96-4.49-9-10-9z"/>'
    ),
    "copy": (
        '<rect x="9" y="9" width="13" height="13" rx="2" ry="2"/>'
        '<path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>'
    ),
    "paste": (
        '<path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"/>'
        '<rect x="8" y="2" width="8" height="4" rx="1" ry="1"/>'
        '<path d="M9 14l2 2 4-4"/>'
    ),
    "wand": (
        '<path d="M15 4V2"/>'
        '<path d="M15 16v-2"/>'
        '<path d="M8 9h2"/>'
        '<path d="M20 9h2"/>'
        '<path d="M17.8 11.8L19 13"/>'
        '<path d="M17.8 6.2L19 5"/>'
        '<path d="M3 21l9-9"/>'
        '<path d="M12.2 6.2L11 5"/>'
    ),
    "rotate-ccw": (
        '<polyline points="1 4 1 10 7 10"/>'
        '<path d="M3.51 15a9 9 0 1 0 2.13-9.36L1 10"/>'
    ),
    "shapes": (
        '<circle cx="17" cy="17" r="4"/>'
        '<rect x="3" y="13" width="8" height="8" rx="1"/>'
        '<polygon points="12 3 17 10 7 10 12 3"/>'
    ),
    "tag": (
        '<path d="M20.59 13.41l-7.17 7.17a2 2 0 0 1-2.83 0L2 12V2h10l8.59 8.59a2 2 0 0 1 0 2.82z"/>'
        '<line x1="7" y1="7" x2="7.01" y2="7"/>'
    ),
    "sliders": (
        '<line x1="4" y1="21" x2="4" y2="14"/>'
        '<line x1="4" y1="10" x2="4" y2="3"/>'
        '<line x1="12" y1="21" x2="12" y2="12"/>'
        '<line x1="12" y1="8" x2="12" y2="3"/>'
        '<line x1="20" y1="21" x2="20" y2="16"/>'
        '<line x1="20" y1="12" x2="20" y2="3"/>'
        '<line x1="1" y1="14" x2="7" y2="14"/>'
        '<line x1="9" y1="8" x2="15" y2="8"/>'
        '<line x1="17" y1="16" x2="23" y2="16"/>'
    ),
    "stop": '<rect x="6" y="6" width="12" height="12" rx="2" fill="currentColor" stroke="none"/>',
    "bolt": '<polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>',
    "info": (
        '<circle cx="12" cy="12" r="10"/>'
        '<line x1="12" y1="16" x2="12" y2="12"/>'
        '<line x1="12" y1="8" x2="12.01" y2="8"/>'
    ),
    "eraser": (
        '<path d="M20 20H7L3 16c-.8-.8-.8-2 0-2.8L13.4 2.8c.8-.8 2-.8 2.8 0L21.2 7.8c.8.8.8 2 0 2.8L12 20"/>'
        '<path d="M7.5 8.5l8 8"/>'
    ),
    "brush": (
        '<path d="M9.06 11.9l8.07-8.06a2.85 2.85 0 1 1 4.03 4.03l-8.06 8.08"/>'
        '<path d="M7.07 14.94c-1.66 0-3 1.35-3 3.02 0 1.33-2.5 1.52-2 2.02 1.08 1.1 2.49 2.02 4 2.02'
        ' 2.2 0 4-1.8 4-4.04a3.01 3.01 0 0 0-3-3.02z"/>'
    ),
    "panel-bottom": (
        '<rect x="3" y="3" width="18" height="18" rx="2"/>'
        '<line x1="3" y1="15" x2="21" y2="15"/>'
    ),
    "external-link": (
        '<path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>'
        '<polyline points="15 3 21 3 21 9"/>'
        '<line x1="10" y1="14" x2="21" y2="3"/>'
    ),
    "download": (
        '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>'
        '<polyline points="7 10 12 15 17 10"/>'
        '<line x1="12" y1="15" x2="12" y2="3"/>'
    ),
    "map-pin": (
        '<path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"/>'
        '<circle cx="12" cy="10" r="3"/>'
    ),
    "eye": (
        '<path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/>'
        '<circle cx="12" cy="12" r="3"/>'
    ),
    "eye-off": (
        '<path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94"/>'
        '<path d="M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19"/>'
        '<line x1="1" y1="1" x2="23" y2="23"/>'
    ),
    "scan-text": (
        '<path d="M3 7V5a2 2 0 0 1 2-2h2"/>'
        '<path d="M17 3h2a2 2 0 0 1 2 2v2"/>'
        '<path d="M21 17v2a2 2 0 0 1-2 2h-2"/>'
        '<path d="M7 21H5a2 2 0 0 1-2-2v-2"/>'
        '<line x1="7" y1="8" x2="17" y2="8"/>'
        '<line x1="7" y1="12" x2="17" y2="12"/>'
        '<line x1="7" y1="16" x2="13" y2="16"/>'
    ),
    "scissors": (
        '<circle cx="6" cy="6" r="3"/>'
        '<circle cx="6" cy="18" r="3"/>'
        '<line x1="20" y1="4" x2="8.12" y2="15.88"/>'
        '<line x1="14.47" y1="14.48" x2="20" y2="20"/>'
        '<line x1="8.12" y1="8.12" x2="12" y2="12"/>'
    ),
    "check-check": (
        '<path d="M18 6L7 17l-5-5"/>'
        '<path d="M22 10l-7.5 7.5L13 16"/>'
    ),
    "file-check": (
        '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>'
        '<polyline points="14 2 14 8 20 8"/>'
        '<path d="M9 15l2 2 4-4"/>'
    ),
    "book-open": (
        '<path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"/>'
        '<path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"/>'
    ),
    "help-circle": (
        '<circle cx="12" cy="12" r="10"/>'
        '<path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"/>'
        '<line x1="12" y1="17" x2="12.01" y2="17"/>'
    ),
    "coffee": (
        '<path d="M18 8h1a4 4 0 0 1 0 8h-1"/>'
        '<path d="M2 8h16v9a4 4 0 0 1-4 4H6a4 4 0 0 1-4-4V8z"/>'
        '<line x1="6" y1="1" x2="6" y2="4"/>'
        '<line x1="10" y1="1" x2="10" y2="4"/>'
        '<line x1="14" y1="1" x2="14" y2="4"/>'
    ),
    "stamp": (
        '<path d="M5 20h14"/>'
        '<path d="M6 16h12a2 2 0 0 0 2-2v-1a2 2 0 0 0-2-2h-3l.8-4.5A3.5 3.5 0 0 0 12.35 2h-.7'
        'A3.5 3.5 0 0 0 8.2 6.5L9 11H6a2 2 0 0 0-2 2v1a2 2 0 0 0 2 2z"/>'
    ),
    "check-square": (
        '<polyline points="9 11 12 14 22 4"/>'
        '<path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/>'
    ),
    "package": (
        '<path d="M16.5 9.4l-9-5.19"/>'
        '<path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8'
        'a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/>'
        '<polyline points="3.27 6.96 12 12.01 20.73 6.96"/>'
        '<line x1="12" y1="22.08" x2="12" y2="12"/>'
    ),
    "type": (
        '<polyline points="4 7 4 4 20 4 20 7"/>'
        '<line x1="9" y1="20" x2="15" y2="20"/>'
        '<line x1="12" y1="4" x2="12" y2="20"/>'
    ),
    "crosshair": (
        '<circle cx="12" cy="12" r="9"/>'
        '<line x1="21" y1="12" x2="17" y2="12"/>'
        '<line x1="7" y1="12" x2="3" y2="12"/>'
        '<line x1="12" y1="7" x2="12" y2="3"/>'
        '<line x1="12" y1="21" x2="12" y2="17"/>'
    ),
    "arrow-up": (
        '<line x1="12" y1="19" x2="12" y2="5"/>'
        '<polyline points="5 12 12 5 19 12"/>'
    ),
    "arrow-down": (
        '<line x1="12" y1="5" x2="12" y2="19"/>'
        '<polyline points="19 12 12 19 5 12"/>'
    ),
}

_ICON_CACHE = {}
_QSS_ASSET_DIR = os.path.join(tempfile.gettempdir(), "cleanmanga_ui_icons")
_QSS_ASSETS_READY = False


def svg_icon(name: str, color: str = "#d8dee9", size: int = 16) -> QIcon:
    """Render a crisp 2x HiDPI QIcon from an embedded Lucide-style SVG definition."""
    key = (name, color, size)
    cached = _ICON_CACHE.get(key)
    if cached is not None:
        return cached

    body = _SVG_PATHS.get(name, "")
    if not body:
        return QIcon()

    body = body.replace("currentColor", color)
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" '
        f'width="{size}" height="{size}" fill="none" stroke="{color}" '
        f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        f"{body}</svg>"
    )
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    dpr = 2.0
    px_size = int(round(size * dpr))
    pixmap = QPixmap(px_size, px_size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing, True)
    renderer.render(painter)
    painter.end()
    pixmap.setDevicePixelRatio(dpr)

    icon = QIcon(pixmap)
    _ICON_CACHE[key] = icon
    return icon


def _ensure_qss_svg_assets() -> str:
    """Write tiny SVG indicator files once so QSS url(...) draws crisp arrows & checkmarks."""
    global _QSS_ASSETS_READY
    if not _QSS_ASSETS_READY or not os.path.isdir(_QSS_ASSET_DIR):
        os.makedirs(_QSS_ASSET_DIR, exist_ok=True)
        assets = {
            "spin_up.svg": (
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 12 8">'
                '<polyline points="2,6 6,2 10,6" fill="none" stroke="#b8c2d4" '
                'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>'
            ),
            "spin_down.svg": (
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 12 8">'
                '<polyline points="2,2 6,6 10,2" fill="none" stroke="#b8c2d4" '
                'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>'
            ),
            "spin_up_disabled.svg": (
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 12 8">'
                '<polyline points="2,6 6,2 10,6" fill="none" stroke="#4f566b" '
                'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>'
            ),
            "spin_down_disabled.svg": (
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 12 8">'
                '<polyline points="2,2 6,6 10,2" fill="none" stroke="#4f566b" '
                'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>'
            ),
            "combo_down.svg": (
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 12 8">'
                '<polyline points="2,2 6,6 10,2" fill="none" stroke="#9aa4b8" '
                'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>'
            ),
            "check_white.svg": (
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 14 14">'
                '<polyline points="2.5,7.2 5.7,10.5 11.5,3.5" fill="none" stroke="#ffffff" '
                'stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"/></svg>'
            ),
        }
        for fname, content in assets.items():
            fpath = os.path.join(_QSS_ASSET_DIR, fname)
            if not os.path.exists(fpath):
                with open(fpath, "w", encoding="utf-8") as f:
                    f.write(content)
        _QSS_ASSETS_READY = True
    return _QSS_ASSET_DIR.replace("\\", "/")


def set_widget_variant(widget, variant: str):
    """Apply a semantic QSS variant dynamic property and refresh widget polish."""
    if widget is None:
        return
    widget.setProperty("variant", variant)
    st = widget.style()
    if st is not None:
        st.unpolish(widget)
        st.polish(widget)
    widget.update()


def style_color_swatch(btn, qcolor: QColor, text_mode: bool = False):
    """Style color swatch buttons cleanly with accessible contrast and crisp borders."""
    if btn is None or qcolor is None or not qcolor.isValid():
        return
    fg = "#ffffff" if qcolor.lightness() < 140 else "#111217"
    if text_mode:
        btn.setStyleSheet(
            f"QPushButton {{ background-color: {qcolor.name()}; color: {fg}; "
            f"border: 1px solid #58607a; border-radius: 5px; padding: 3px 8px; "
            f"font-size: 11px; font-weight: 600; }}"
            f"QPushButton:hover {{ border-color: #93c5fd; }}"
        )
    else:
        btn.setStyleSheet(
            f"QPushButton {{ background-color: {qcolor.name()}; color: {fg}; "
            f"border: 1px solid #58607a; border-radius: 5px; padding: 0; }}"
            f"QPushButton:hover {{ border-color: #93c5fd; }}"
        )


def normalize_fill_gradient(grad):
    """تطبيع بيانات التدرّج اللوني (خطي أو دائري) وإرجاع قاموس قياسي أو None."""
    if not isinstance(grad, dict):
        return None
    g_type = str(grad.get("type", "") or "").strip().lower()
    if g_type not in ("linear", "radial"):
        return None
    c1 = QColor(str(grad.get("color1", "#ef4444") or "#ef4444"))
    c2 = QColor(str(grad.get("color2", "#facc15") or "#facc15"))
    if not c1.isValid():
        c1 = QColor("#ef4444")
    if not c2.isValid():
        c2 = QColor("#facc15")
    try:
        ang = float(grad.get("angle", 90.0)) % 360.0
    except Exception:
        ang = 90.0
    return {
        "type": g_type,
        "color1": c1.name().lower(),
        "color2": c2.name().lower(),
        "angle": ang,
    }


def style_gradient_swatch(btn, grad, text_mode: bool = True):
    """تلوين زر اختيار اللون بالتدرّج اللوني النشط (خطي أو دائري)."""
    g = normalize_fill_gradient(grad)
    if btn is None or g is None:
        return
    c1 = QColor(g["color1"])
    c2 = QColor(g["color2"])
    avg_l = (c1.lightness() + c2.lightness()) // 2
    fg = "#ffffff" if avg_l < 145 else "#111217"
    if g["type"] == "radial":
        bg_css = (
            f"qradialgradient(cx:0.5, cy:0.5, radius:0.65, fx:0.5, fy:0.5, "
            f"stop:0 {g['color1']}, stop:1 {g['color2']})"
        )
    else:
        rad = math.radians(g["angle"])
        dx = math.cos(rad) * 0.5
        dy = math.sin(rad) * 0.5
        bg_css = (
            f"qlineargradient(x1:{0.5 - dx:.3f}, y1:{0.5 - dy:.3f}, "
            f"x2:{0.5 + dx:.3f}, y2:{0.5 + dy:.3f}, "
            f"stop:0 {g['color1']}, stop:1 {g['color2']})"
        )
    if text_mode:
        btn.setStyleSheet(
            f"QPushButton {{ background: {bg_css}; color: {fg}; "
            f"border: 1px solid #93c5fd; border-radius: 5px; padding: 3px 8px; "
            f"font-size: 11px; font-weight: 700; }}"
            f"QPushButton:hover {{ border-color: #fde047; }}"
        )
    else:
        btn.setStyleSheet(
            f"QPushButton {{ background: {bg_css}; color: {fg}; "
            f"border: 1px solid #93c5fd; border-radius: 5px; padding: 0; }}"
            f"QPushButton:hover {{ border-color: #fde047; }}"
        )


def configure_spinbox(spin, min_w: int = 64, height: int = 25):
    """Force LTR Western digits (123), left alignment, and comfortable minimum width on a QSpinBox."""
    spin.setLayoutDirection(Qt.LeftToRight)
    spin.setLocale(QLocale(QLocale.English, QLocale.UnitedStates))
    spin.setMinimumWidth(min_w)
    spin.setFixedHeight(height)
    spin.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    le = spin.lineEdit()
    if le is not None:
        le.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        le.setTextMargins(1, 0, 0, 0)


def configure_rtl_plain_text_edit(edit):
    """Force RTL direction and physical right alignment on a QPlainTextEdit/QTextEdit."""
    if edit is None:
        return
    edit.setLayoutDirection(Qt.RightToLeft)
    doc = edit.document()
    if doc is not None:
        opt = doc.defaultTextOption()
        opt.setTextDirection(Qt.RightToLeft)
        opt.setAlignment(Qt.AlignRight | Qt.AlignAbsolute)
        doc.setDefaultTextOption(opt)


def open_folder_in_file_manager(folder_path: str) -> bool:
    """Open a local folder in the OS file manager reliably across Linux/Windows/macOS."""
    raw = str(folder_path or "").strip()
    if not raw:
        return False
    p = os.path.abspath(os.path.expanduser(raw))
    if os.path.isfile(p):
        p = os.path.dirname(p)
    if not os.path.isdir(p):
        return False

    try:
        if sys.platform == "win32":
            os.startfile(p)
            return True
        if sys.platform == "darwin":
            subprocess.Popen(
                ["open", p],
                start_new_session=True,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return True

        file_uri = QUrl.fromLocalFile(p).toString()
        clean_env = os.environ.copy()
        for k in (
            "LD_LIBRARY_PATH",
            "LD_PRELOAD",
            "QT_PLUGIN_PATH",
            "QT_QPA_PLATFORM_PLUGIN_PATH",
            "QML2_IMPORT_PATH",
            "PYTHONHOME",
            "PYTHONPATH",
        ):
            clean_env.pop(k, None)

        # 1. Freedesktop FileManager1 DBus (opens & raises active desktop file manager cleanly)
        gdbus = shutil.which("gdbus")
        if gdbus:
            try:
                res = subprocess.run(
                    [
                        gdbus, "call", "--session",
                        "--dest", "org.freedesktop.FileManager1",
                        "--object-path", "/org/freedesktop/FileManager1",
                        "--method", "org.freedesktop.FileManager1.ShowFolders",
                        f"['{file_uri}']", "",
                    ],
                    env=clean_env,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=3,
                )
                if res.returncode == 0:
                    return True
            except Exception:
                pass

        # 2. Direct desktop file manager binary
        for fm in ("nemo", "nautilus", "dolphin", "thunar", "pcmanfm", "caja"):
            exe = shutil.which(fm)
            if exe:
                try:
                    subprocess.Popen(
                        [exe, p],
                        env=clean_env,
                        start_new_session=True,
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                    return True
                except Exception:
                    pass

        # 3. gio open fallback
        gio = shutil.which("gio")
        if gio:
            try:
                res = subprocess.run(
                    [gio, "open", file_uri],
                    env=clean_env,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=3,
                )
                if res.returncode == 0:
                    return True
            except Exception:
                pass

        # 4. xdg-open fallback
        xdg = shutil.which("xdg-open")
        if xdg:
            try:
                proc = subprocess.Popen(
                    [xdg, p],
                    env=clean_env,
                    start_new_session=True,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                if proc.poll() in (None, 0):
                    return True
            except Exception:
                pass

        return bool(QDesktopServices.openUrl(QUrl.fromLocalFile(p)))
    except Exception:
        return False


class _GlobalRTLFixFilter(QObject):
    """Automatically patch QPushButton icon+text painting and horizontal QHeaderView RTL alignment."""

    def eventFilter(self, obj, event):
        et = event.type()
        if et in (QEvent.Polish, QEvent.Show):
            if isinstance(obj, QPushButton):
                if not getattr(obj, "_rtl_icon_paint_patched", False) and not isinstance(obj, RTLButton):
                    obj.paintEvent = types.MethodType(_paint_rtl_pushbutton, obj)
                    obj._rtl_icon_paint_patched = True
            elif isinstance(obj, QHeaderView):
                if obj.orientation() == Qt.Horizontal and not getattr(obj, "_rtl_hdr_aligned", False):
                    obj.setDefaultAlignment(Qt.AlignCenter)
                    obj._rtl_hdr_aligned = True
        return False


def _paint_rtl_pushbutton(self, event):
    """
    Paint a QPushButton with its full QSS bevel & text color, keeping
    Arabic text and its icon tightly paired and centered:
    [icon] [6px gap] [Arabic text] (reading right-to-left: Arabic text THEN icon).
    Fixes Qt 5's QStyleSheetStyle bug that inserts a wide gap between them.
    """
    opt = QStyleOptionButton()
    self.initStyleOption(opt)
    txt = opt.text
    ic = opt.icon
    if not txt or ic.isNull():
        QPushButton.paintEvent(self, event)
        return

    ic_sz = opt.iconSize if opt.iconSize.isValid() else QSize(14, 14)

    opt_bg = QStyleOptionButton(opt)
    opt_bg.text = ""
    opt_bg.icon = QIcon()
    p = QStylePainter(self)
    p.drawControl(QStyle.CE_PushButtonBevel, opt_bg)

    cr = self.style().subElementRect(QStyle.SE_PushButtonContents, opt_bg, self)
    if not cr.isValid():
        cr = self.rect()

    p.setFont(self.font())
    fm = p.fontMetrics()
    gap = 6
    tw = max(fm.horizontalAdvance(txt), fm.boundingRect(txt).width())
    iw = ic_sz.width()
    ih = ic_sz.height()
    total_w = tw + gap + iw

    start_x = cr.x() + max(0, (cr.width() - total_w) // 2)
    # Icon always sits immediately to the LEFT of the Arabic text (i.e. AFTER the text in RTL reading order)
    ix = start_x
    tx = ix + iw + gap
    iy = cr.y() + (cr.height() - ih) // 2

    mode = QIcon.Disabled if not self.isEnabled() else QIcon.Normal
    ic.paint(p, QRect(ix, iy, iw, ih), Qt.AlignCenter, mode)

    # Paint text via QStyleSheetStyle CE_PushButtonLabel so QSS color/hover/disabled apply verbatim
    opt_lbl = QStyleOptionButton(opt)
    opt_lbl.icon = QIcon()
    opt_lbl.iconSize = QSize(0, 0)
    opt_lbl.rect = QRect(tx, cr.y(), min(tw + 6, max(0, cr.right() - tx + 1)), cr.height())
    p.drawControl(QStyle.CE_PushButtonLabel, opt_lbl)


class RTLButton(QPushButton):
    """QPushButton that pairs Arabic text (right) tightly with its icon (left)."""
    def paintEvent(self, event):
        _paint_rtl_pushbutton(self, event)


def install_rtl_button_icon_fix(root_widget):
    """
    Patch QPushButton instances under root_widget so any button with both text
    and an icon renders cleanly centered in Arabic RTL order: text THEN icon.
    Skips the canvas toolbar buttons (which are icon-only custom vector icons).
    """
    if root_widget is None:
        return
    for btn in root_widget.findChildren(QPushButton):
        if getattr(btn, "_rtl_icon_paint_patched", False):
            continue
        if isinstance(btn, RTLButton):
            continue
        btn.paintEvent = types.MethodType(_paint_rtl_pushbutton, btn)
        btn._rtl_icon_paint_patched = True


def build_master_qss() -> str:
    """Return the single unified Studio Dark QSS stylesheet for CleanManga."""
    asset_dir = _ensure_qss_svg_assets()
    up_url = f"{asset_dir}/spin_up.svg"
    down_url = f"{asset_dir}/spin_down.svg"
    up_dis_url = f"{asset_dir}/spin_up_disabled.svg"
    down_dis_url = f"{asset_dir}/spin_down_disabled.svg"
    combo_down_url = f"{asset_dir}/combo_down.svg"
    check_url = f"{asset_dir}/check_white.svg"

    return f"""
        QMainWindow, QDialog {{
            background-color: {C_BG_WINDOW};
            color: {C_TEXT_PRIMARY};
            font-family: {FONT_STACK};
            font-size: 11px;
        }}
        QWidget {{
            font-family: {FONT_STACK};
            color: {C_TEXT_PRIMARY};
        }}
        #centralWidget, #left_panel, #right_panel, #canvas_container {{
            background-color: {C_BG_WINDOW};
            color: {C_TEXT_PRIMARY};
        }}
        #right_footer {{
            background-color: {C_BG_WINDOW};
            border-top: 1px solid {C_BORDER_CARD};
        }}
        #canvas_toolbar {{
            background-color: #181920;
            border: 1px solid #282b38;
            border-radius: 6px;
        }}

        /* Tabs — identical font-weight on selected/unselected prevents Arabic clipping in Qt5 */
        QTabWidget::pane {{
            border: 1px solid {C_BORDER_CARD};
            border-radius: 6px;
            background-color: {C_BG_WINDOW};
            top: -1px;
        }}
        QTabBar::tab {{
            background-color: #121318;
            color: {C_TEXT_SECONDARY};
            font-size: 11px;
            font-weight: 600;
            padding: 5px 12px;
            min-width: 68px;
            margin-left: 2px;
            border-top-left-radius: 5px;
            border-top-right-radius: 5px;
            border: 1px solid transparent;
            border-bottom: 2px solid transparent;
        }}
        QTabBar::tab:hover:!selected {{
            color: {C_TEXT_PRIMARY};
            background-color: #1b1d26;
        }}
        QTabBar::tab:selected {{
            background-color: {C_BG_CARD};
            color: #ffffff;
            font-weight: 600;
            border-color: {C_BORDER_CARD};
            border-bottom: 2px solid {C_ACCENT_BLUE_HOVER};
        }}

        /* Scroll areas */
        QScrollArea {{
            background-color: transparent;
            border: none;
        }}
        QScrollArea > QWidget > QWidget {{
            background-color: transparent;
        }}

        /* Cards & subtle right-edge accents (RTL) */
        QFrame[card="true"] {{
            background-color: {C_BG_CARD};
            border: 1px solid {C_BORDER_CARD};
            border-radius: 7px;
        }}
        QFrame[cardAccent="blue"] {{
            border-right: 2px solid #3b82f6;
        }}
        QFrame[cardAccent="teal"] {{
            border-right: 2px solid #14b8a6;
        }}
        QFrame[cardAccent="amber"] {{
            border-right: 2px solid #ea580c;
        }}
        QFrame[cardAccent="purple"] {{
            border-right: 2px solid #8b5cf6;
        }}
        QGroupBox {{
            background-color: {C_BG_CARD};
            border: 1px solid {C_BORDER_CARD};
            border-radius: 7px;
            margin-top: 10px;
            padding-top: 12px;
            font-size: 11px;
            font-weight: 600;
            color: #cbd5e1;
        }}
        QGroupBox::title {{
            subcontrol-origin: margin;
            subcontrol-position: top left;
            left: 12px;
            padding: 0 6px;
        }}

        /* Semantic labels */
        QLabel {{
            background: transparent;
            border: none;
        }}
        QLabel[role="section-title"] {{
            font-size: 11px;
            font-weight: 600;
            color: #cbd5e1;
        }}
        QLabel[role="muted"] {{
            font-size: 10px;
            font-weight: 500;
            color: {C_TEXT_SECONDARY};
        }}
        QLabel[role="queue-preview"] {{
            background-color: {C_BG_INPUT};
            color: #f1f5f9;
            border: 1px solid {C_BORDER_CARD};
            border-radius: 5px;
            padding: 4px 7px;
            font-size: 12px;
            font-weight: 600;
        }}
        QLabel[role="progress"] {{
            font-size: 10px;
            font-weight: 600;
            color: #93c5fd;
            padding: 2px 2px;
        }}
        QLabel[role="counter"] {{
            background-color: {C_BG_INPUT};
            color: {C_TEXT_SECONDARY};
            border: 1px solid {C_BORDER_CARD};
            border-radius: 5px;
            padding: 5px 8px;
            font-size: 11px;
            font-weight: 600;
        }}
        QLabel[role="counter"][active="true"] {{
            background-color: #2e1065;
            color: #e9d5ff;
            border: 1px solid #7c3aed;
        }}

        /* Base button */
        QPushButton {{
            background-color: {C_BG_CONTROL};
            color: #e2e8f0;
            border: 1px solid {C_BORDER_CONTROL};
            border-radius: 5px;
            padding: 2px 5px;
            font-size: 11px;
            font-weight: 600;
        }}
        QPushButton:hover {{
            background-color: {C_BG_CONTROL_HOVER};
            border-color: #4b526d;
            color: #ffffff;
        }}
        QPushButton:pressed {{
            background-color: #1f2230;
        }}
        QPushButton:disabled {{
            background-color: #191b24;
            color: #52596f;
            border-color: #252836;
        }}

        /* Button semantic variants */
        QPushButton[variant="primary"] {{
            background-color: {C_ACCENT_BLUE};
            color: #ffffff;
            border: 1px solid #3b82f6;
        }}
        QPushButton[variant="primary"]:hover {{
            background-color: {C_ACCENT_BLUE_HOVER};
            border-color: #60a5fa;
        }}
        QPushButton[variant="primary"]:pressed {{
            background-color: {C_ACCENT_BLUE_PRESSED};
        }}

        QPushButton[variant="secondary"] {{
            background-color: {C_BG_CONTROL};
            color: #e2e8f0;
            border: 1px solid {C_BORDER_CONTROL};
        }}
        QPushButton[variant="secondary"]:hover {{
            background-color: {C_BG_CONTROL_HOVER};
            border-color: #525a75;
            color: #ffffff;
        }}

        QPushButton[variant="teal"] {{
            background-color: {C_ACCENT_TEAL};
            color: #ffffff;
            border: 1px solid #14b8a6;
        }}
        QPushButton[variant="teal"]:hover {{
            background-color: {C_ACCENT_TEAL_HOVER};
            border-color: #2dd4bf;
        }}
        QPushButton[variant="teal"]:pressed {{
            background-color: {C_ACCENT_TEAL_PRESSED};
        }}

        QPushButton[variant="amber"] {{
            background-color: {C_ACCENT_AMBER};
            color: #ffffff;
            border: 1px solid #ea580c;
        }}
        QPushButton[variant="amber"]:hover {{
            background-color: {C_ACCENT_AMBER_HOVER};
            border-color: #fb923c;
        }}
        QPushButton[variant="amber"]:pressed {{
            background-color: {C_ACCENT_AMBER_PRESSED};
        }}

        QPushButton[variant="amber-dark"] {{
            background-color: {C_ACCENT_AMBER_DARK};
            color: #ffffff;
            border: 1px solid #c2410c;
        }}
        QPushButton[variant="amber-dark"]:hover {{
            background-color: {C_ACCENT_AMBER_DARK_HOVER};
            border-color: #ea580c;
        }}
        QPushButton[variant="amber-dark"]:pressed {{
            background-color: {C_ACCENT_AMBER_DARK_PRESSED};
        }}

        QPushButton[variant="purple"] {{
            background-color: {C_ACCENT_PURPLE};
            color: #ffffff;
            border: 1px solid #8b5cf6;
        }}
        QPushButton[variant="purple"]:hover {{
            background-color: {C_ACCENT_PURPLE_HOVER};
            border-color: #a78bfa;
        }}
        QPushButton[variant="purple"]:pressed {{
            background-color: {C_ACCENT_PURPLE_PRESSED};
        }}

        QPushButton[variant="purple-dark"] {{
            background-color: {C_ACCENT_PURPLE_DARK};
            color: #ffffff;
            border: 1px solid #7c3aed;
        }}
        QPushButton[variant="purple-dark"]:hover {{
            background-color: {C_ACCENT_PURPLE_DARK_HOVER};
            border-color: #8b5cf6;
        }}
        QPushButton[variant="purple-dark"]:pressed {{
            background-color: {C_ACCENT_PURPLE_DARK_PRESSED};
        }}

        QPushButton[variant="success"] {{
            background-color: {C_ACCENT_GREEN};
            color: #ffffff;
            border: 1px solid #22c55e;
        }}
        QPushButton[variant="success"]:hover {{
            background-color: {C_ACCENT_GREEN_HOVER};
            border-color: #4ade80;
        }}
        QPushButton[variant="success"]:pressed {{
            background-color: {C_ACCENT_GREEN_PRESSED};
        }}

        QPushButton[variant="danger"] {{
            background-color: {C_ACCENT_RED};
            color: #ffffff;
            border: 1px solid #ef4444;
        }}
        QPushButton[variant="danger"]:hover {{
            background-color: {C_ACCENT_RED_HOVER};
            border-color: #f87171;
        }}
        QPushButton[variant="danger"]:pressed {{
            background-color: {C_ACCENT_RED_PRESSED};
        }}

        QPushButton[variant="danger-ghost"] {{
            background-color: #251b20;
            color: #fca5a5;
            border: 1px solid #4c2930;
        }}
        QPushButton[variant="danger-ghost"]:hover {{
            background-color: {C_ACCENT_RED};
            color: #ffffff;
            border-color: #ef4444;
        }}

        QPushButton[variant="ghost"] {{
            background-color: transparent;
            color: {C_TEXT_SECONDARY};
            border: 1px solid {C_BORDER_CARD};
        }}
        QPushButton[variant="ghost"]:hover {{
            background-color: {C_BG_CONTROL};
            color: #ffffff;
            border-color: {C_BORDER_CONTROL};
        }}

        QPushButton[variant="icon"] {{
            background-color: {C_BG_CONTROL};
            color: #cbd5e1;
            border: 1px solid {C_BORDER_CONTROL};
            border-radius: 5px;
            padding: 0;
        }}
        QPushButton[variant="icon"]:hover {{
            background-color: {C_BG_CONTROL_HOVER};
            border-color: #5b6480;
            color: #ffffff;
        }}

        QPushButton[variant="icon-success"] {{
            background-color: {C_ACCENT_GREEN};
            color: #ffffff;
            border: 1px solid #22c55e;
            border-radius: 5px;
            padding: 0;
        }}
        QPushButton[variant="icon-success"]:hover {{
            background-color: {C_ACCENT_GREEN_HOVER};
            border-color: #4ade80;
        }}
        QPushButton[variant="icon-success"]:disabled {{
            background-color: #1b1d26;
            color: #4f566b;
            border-color: #2c3142;
        }}

        QPushButton[variant="icon-danger"] {{
            background-color: #2b2026;
            color: #fca5a5;
            border: 1px solid #593239;
            border-radius: 5px;
            padding: 0;
        }}
        QPushButton[variant="icon-danger"]:hover {{
            background-color: {C_ACCENT_RED};
            color: #ffffff;
            border-color: #ef4444;
        }}
        QPushButton[variant="icon-danger"]:disabled {{
            background-color: #1b1d26;
            color: #4f566b;
            border-color: #2c3142;
        }}

        QPushButton[variant="toggle"] {{
            background-color: {C_BG_INPUT};
            color: #cbd5e1;
            border: 1px solid {C_BORDER_INPUT};
            border-radius: 5px;
            padding: 0;
            font-size: 11px;
            font-weight: 700;
        }}
        QPushButton[variant="toggle"]:hover {{
            background-color: {C_BG_CONTROL};
            border-color: #4f5a78;
            color: #ffffff;
        }}
        QPushButton[variant="toggle"]:checked {{
            background-color: {C_ACCENT_BLUE};
            border-color: #60a5fa;
            color: #ffffff;
        }}

        QPushButton[variant="chip"] {{
            background-color: #242736;
            color: #e2e8f0;
            border: 1px solid #353950;
            border-radius: 4px;
            padding: 1px 4px;
            font-size: 11px;
            font-weight: 600;
        }}
        QPushButton[variant="chip"]:hover {{
            background-color: #342952;
            border-color: #8b5cf6;
            color: #ffffff;
        }}
        QPushButton[variant="chip"]:pressed {{
            background-color: {C_ACCENT_PURPLE};
            border-color: #a78bfa;
            color: #ffffff;
        }}

        QPushButton[variant="save-main"] {{
            background-color: {C_ACCENT_BLUE};
            color: #ffffff;
            border: 1px solid #3b82f6;
            border-radius: 5px;
            font-size: 11px;
            font-weight: 600;
            padding: 2px 5px;
        }}
        QPushButton[variant="save-main"]:hover {{
            background-color: {C_ACCENT_BLUE_HOVER};
            border-color: #60a5fa;
        }}
        QPushButton[variant="save-main"]:pressed {{
            background-color: {C_ACCENT_BLUE_PRESSED};
        }}

        QPushButton[variant="export-img"] {{
            background-color: #162b22;
            color: #86efac;
            border: 1px solid #1f5c3a;
            border-radius: 5px;
            font-size: 11px;
            font-weight: 600;
            padding: 2px 5px;
        }}
        QPushButton[variant="export-img"]:hover {{
            background-color: {C_ACCENT_GREEN};
            color: #ffffff;
            border-color: #22c55e;
        }}

        QPushButton[variant="export-psd"] {{
            background-color: #251b3d;
            color: #d8b4fe;
            border: 1px solid #553294;
            border-radius: 5px;
            font-size: 11px;
            font-weight: 600;
            padding: 2px 5px;
        }}
        QPushButton[variant="export-psd"]:hover {{
            background-color: {C_ACCENT_PURPLE};
            color: #ffffff;
            border-color: #8b5cf6;
        }}

        /* Spinboxes with crisp SVG up/down arrows anchored cleanly on the right side */
        QSpinBox, QDoubleSpinBox {{
            background-color: {C_BG_INPUT};
            color: #f8fafc;
            border: 1px solid {C_BORDER_INPUT};
            border-radius: 5px;
            padding: 0px 2px 0px 3px;
            font-size: 11px;
            font-weight: 600;
        }}
        QSpinBox:focus, QDoubleSpinBox:focus {{
            border: 1px solid {C_ACCENT_BLUE_HOVER};
        }}
        QSpinBox::up-button, QDoubleSpinBox::up-button {{
            subcontrol-origin: border;
            subcontrol-position: top right;
            width: 13px;
            border: none;
            border-left: 1px solid #262a38;
            border-top-right-radius: 4px;
            background-color: #1c1f29;
        }}
        QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover {{
            background-color: #292d3d;
        }}
        QSpinBox::down-button, QDoubleSpinBox::down-button {{
            subcontrol-origin: border;
            subcontrol-position: bottom right;
            width: 13px;
            border: none;
            border-left: 1px solid #262a38;
            border-bottom-right-radius: 4px;
            background-color: #1c1f29;
        }}
        QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {{
            background-color: #292d3d;
        }}
        QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{
            image: url("{up_url}");
            width: 9px;
            height: 6px;
        }}
        QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{
            image: url("{down_url}");
            width: 9px;
            height: 6px;
        }}
        QSpinBox::up-arrow:disabled, QDoubleSpinBox::up-arrow:disabled {{
            image: url("{up_dis_url}");
        }}
        QSpinBox::down-arrow:disabled, QDoubleSpinBox::down-arrow:disabled {{
            image: url("{down_dis_url}");
        }}

        /* Combo boxes */
        QComboBox {{
            background-color: {C_BG_INPUT};
            color: #f8fafc;
            border: 1px solid {C_BORDER_INPUT};
            border-radius: 5px;
            padding: 2px 6px 2px 18px;
            font-size: 11px;
            font-weight: 500;
        }}
        QComboBox:hover {{
            border-color: #4b5470;
        }}
        QComboBox:focus {{
            border: 1px solid {C_ACCENT_BLUE_HOVER};
        }}
        QComboBox::drop-down {{
            subcontrol-origin: border;
            subcontrol-position: center left;
            width: 17px;
            border: none;
            border-top-left-radius: 4px;
            border-bottom-left-radius: 4px;
            background-color: transparent;
        }}
        QComboBox::down-arrow {{
            image: url("{combo_down_url}");
            width: 10px;
            height: 7px;
        }}
        QComboBox QAbstractItemView {{
            background-color: {C_BG_CARD};
            color: {C_TEXT_PRIMARY};
            border: 1px solid {C_BORDER_CONTROL};
            selection-background-color: {C_ACCENT_BLUE};
            selection-color: #ffffff;
            outline: 0;
            padding: 3px;
        }}

        /* Checkboxes */
        QCheckBox {{
            spacing: 4px;
            color: #cbd5e1;
            font-size: 11px;
            font-weight: 500;
        }}
        QCheckBox::indicator {{
            width: 14px;
            height: 14px;
            border: 1px solid #4a526b;
            border-radius: 4px;
            background-color: {C_BG_INPUT};
        }}
        QCheckBox::indicator:hover {{
            border-color: {C_ACCENT_BLUE_HOVER};
        }}
        QCheckBox::indicator:checked {{
            background-color: {C_ACCENT_BLUE};
            border-color: {C_ACCENT_BLUE_HOVER};
            image: url("{check_url}");
        }}

        /* Text inputs & list widget */
        QLineEdit, QTextEdit, QPlainTextEdit {{
            background-color: {C_BG_INPUT};
            color: #f8fafc;
            border: 1px solid {C_BORDER_INPUT};
            border-radius: 5px;
            padding: 5px 7px;
            font-size: 12px;
            selection-background-color: {C_ACCENT_BLUE};
            selection-color: #ffffff;
        }}
        QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {{
            border: 1px solid {C_ACCENT_BLUE_HOVER};
        }}
        QListWidget {{
            background-color: {C_BG_INPUT};
            border: 1px solid {C_BORDER_CARD};
            border-radius: 6px;
            padding: 4px;
            color: {C_TEXT_PRIMARY};
            font-size: 11px;
            outline: 0;
        }}
        QListWidget::item {{
            padding: 6px 8px;
            border-radius: 4px;
            margin-bottom: 2px;
        }}
        QListWidget::item:hover:!selected {{
            background-color: #1f222e;
        }}
        QListWidget::item:selected {{
            background-color: {C_ACCENT_BLUE};
            color: #ffffff;
        }}

        /* Canvas & splitters */
        QGraphicsView {{
            background-color: {C_BG_CANVAS};
            border: 1px solid {C_BORDER_CARD};
            border-radius: 6px;
        }}
        QSplitter::handle {{
            background-color: #222532;
        }}
        QSplitter::handle:horizontal {{
            width: 3px;
        }}
        QSplitter::handle:hover {{
            background-color: #3b82f6;
        }}

        /* Status bar */
        QStatusBar {{
            background-color: #121319;
            color: {C_TEXT_SECONDARY};
            font-size: 11px;
            border-top: 1px solid {C_BORDER_CARD};
            padding: 2px 6px;
        }}

        /* Sleek scrollbars */
        QScrollBar:vertical {{
            border: none;
            background: transparent;
            width: 7px;
            margin: 2px 1px 2px 1px;
        }}
        QScrollBar::handle:vertical {{
            background: #363c50;
            min-height: 24px;
            border-radius: 3px;
        }}
        QScrollBar::handle:vertical:hover {{
            background: #525b78;
        }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
            height: 0px;
        }}
        QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
            background: none;
        }}
        QScrollBar:horizontal {{
            border: none;
            background: transparent;
            height: 7px;
            margin: 1px 2px 1px 2px;
        }}
        QScrollBar::handle:horizontal {{
            background: #363c50;
            min-width: 24px;
            border-radius: 3px;
        }}
        QScrollBar::handle:horizontal:hover {{
            background: #525b78;
        }}
        QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
            width: 0px;
        }}

        /* Menus, tooltips, message boxes */
        QToolTip {{
            background-color: #1e2029;
            color: {C_TEXT_PRIMARY};
            border: 1px solid #3d4359;
            padding: 5px 8px;
            font-size: 11px;
        }}
        QMenu {{
            background-color: #1e2029;
            color: {C_TEXT_PRIMARY};
            border: 1px solid #3a4054;
            padding: 4px;
        }}
        QMenu::item {{
            padding: 5px 14px;
            border-radius: 4px;
        }}
        QMenu::item:selected {{
            background-color: {C_ACCENT_BLUE};
            color: #ffffff;
        }}
        QMessageBox {{
            background-color: {C_BG_WINDOW};
            color: {C_TEXT_PRIMARY};
        }}
        QMessageBox QLabel {{
            color: {C_TEXT_PRIMARY};
        }}
    """


def apply_app_theme(app: QApplication):
    """Apply the unified Studio Dark theme, font, palette, and Western digit locale to QApplication."""
    if app is None:
        return
    QLocale.setDefault(QLocale(QLocale.English, QLocale.UnitedStates))
    avail_fams = set(QFontDatabase().families())
    if PRIMARY_FONT_FAMILY in avail_fams:
        chosen_fam = PRIMARY_FONT_FAMILY
    elif sys.platform == "win32":
        chosen_fam = "Segoe UI" if "Segoe UI" in avail_fams else ("Tahoma" if "Tahoma" in avail_fams else PRIMARY_FONT_FAMILY)
    else:
        chosen_fam = "DejaVu Sans" if "DejaVu Sans" in avail_fams else PRIMARY_FONT_FAMILY
    ui_font = QFont(chosen_fam)
    ui_font.setPixelSize(11)
    app.setFont(ui_font)
    app.setStyle("Fusion")

    pal = QPalette()
    pal.setColor(QPalette.Window, QColor(C_BG_WINDOW))
    pal.setColor(QPalette.WindowText, QColor(C_TEXT_PRIMARY))
    pal.setColor(QPalette.Base, QColor(C_BG_INPUT))
    pal.setColor(QPalette.AlternateBase, QColor(C_BG_CARD))
    pal.setColor(QPalette.ToolTipBase, QColor(C_BG_CARD))
    pal.setColor(QPalette.ToolTipText, QColor(C_TEXT_PRIMARY))
    pal.setColor(QPalette.Text, QColor(C_TEXT_PRIMARY))
    pal.setColor(QPalette.Button, QColor(C_BG_CONTROL))
    pal.setColor(QPalette.ButtonText, QColor(C_TEXT_PRIMARY))
    pal.setColor(QPalette.BrightText, QColor("#ffffff"))
    pal.setColor(QPalette.Link, QColor(C_ACCENT_BLUE_HOVER))
    pal.setColor(QPalette.Highlight, QColor(C_ACCENT_BLUE))
    pal.setColor(QPalette.HighlightedText, QColor("#ffffff"))
    pal.setColor(QPalette.Disabled, QPalette.Text, QColor(C_TEXT_MUTED))
    pal.setColor(QPalette.Disabled, QPalette.ButtonText, QColor(C_TEXT_MUTED))
    pal.setColor(QPalette.Disabled, QPalette.WindowText, QColor(C_TEXT_MUTED))
    app.setPalette(pal)

    app.setStyleSheet(build_master_qss())
    if not app.property("_rtl_btn_filter_installed"):
        app._rtl_btn_filter = _GlobalRTLFixFilter(app)
        app.installEventFilter(app._rtl_btn_filter)
        app.setProperty("_rtl_btn_filter_installed", True)
    app.setProperty("_cleanmanga_theme_applied", True)
    sync_recent_colors_to_qcolordialog()


# ---------------------------------------------------------------------------
# Persistent Recent Colors & Fast Quick Color Picker (synced to QColorDialog)
# ---------------------------------------------------------------------------
RECENT_COLORS_PATH = os.path.expanduser("~/.config/CleanManga/recent_colors.json")
MAX_RECENT_COLORS = 16
DEFAULT_RECENT_COLORS = [
    "#000000", "#ffffff", "#dc2626", "#2563eb",
    "#16a34a", "#f59e0b", "#7c3aed", "#6b7280",
]
QUICK_PALETTE_COLORS = [
    ("#000000", "أسود"), ("#1f2937", "فحمي"), ("#4b5563", "رمادي غامق"), ("#9ca3af", "رمادي"),
    ("#d1d5db", "رمادي فاتح"), ("#f3f4f6", "أبيض مائل"), ("#ffffff", "أبيض"), ("#dc2626", "أحمر"),
    ("#ef4444", "أحمر فاتح"), ("#ea580c", "برتقالي"), ("#f59e0b", "ذهبي"), ("#fef08a", "أصفر فاتح"),
    ("#16a34a", "أخضر"), ("#0284c7", "سماوي"), ("#2563eb", "أزرق"), ("#7c3aed", "بنفسجي"),
]

_RECENT_COLORS_CACHE = None
_RECENT_COLORS_LISTENERS = []


def _normalize_hex_color(color):
    if isinstance(color, QColor):
        return color.name().lower() if color.isValid() else None
    if isinstance(color, str):
        qc = QColor(color.strip())
        return qc.name().lower() if qc.isValid() else None
    return None


def register_recent_colors_listener(callback):
    """Register a callable to be notified whenever recent colors change."""
    if callable(callback) and callback not in _RECENT_COLORS_LISTENERS:
        _RECENT_COLORS_LISTENERS.append(callback)


def load_recent_colors(max_count: int = MAX_RECENT_COLORS):
    """Load persisted recent colors (most-recent-first), falling back to defaults."""
    global _RECENT_COLORS_CACHE
    if _RECENT_COLORS_CACHE is None:
        loaded = []
        if os.path.exists(RECENT_COLORS_PATH):
            try:
                with open(RECENT_COLORS_PATH, "r", encoding="utf-8") as f:
                    raw = json.load(f)
                if isinstance(raw, list):
                    for item in raw:
                        hx = _normalize_hex_color(item)
                        if hx and hx not in loaded:
                            loaded.append(hx)
            except Exception:
                pass
        if not loaded:
            loaded = list(DEFAULT_RECENT_COLORS)
        _RECENT_COLORS_CACHE = loaded[:MAX_RECENT_COLORS]
    return list(_RECENT_COLORS_CACHE[:max_count])


def sync_recent_colors_to_qcolordialog():
    """Populate Qt's QColorDialog custom color slots with the user's recent colors."""
    try:
        recents = load_recent_colors(MAX_RECENT_COLORS)
        slot_count = QColorDialog.customCount()
        for idx, hx in enumerate(recents):
            if idx >= slot_count:
                break
            qc = QColor(hx)
            if qc.isValid():
                QColorDialog.setCustomColor(idx, qc)
    except Exception:
        pass


def record_recent_color(color, max_count: int = MAX_RECENT_COLORS):
    """Add/move a color to the front of recent colors, persist, sync QColorDialog, and notify listeners."""
    global _RECENT_COLORS_CACHE
    hx = _normalize_hex_color(color)
    if not hx:
        return load_recent_colors(max_count)
    cur = load_recent_colors(MAX_RECENT_COLORS)
    cur = [c for c in cur if c != hx]
    cur.insert(0, hx)
    cur = cur[:MAX_RECENT_COLORS]
    _RECENT_COLORS_CACHE = cur
    try:
        os.makedirs(os.path.dirname(RECENT_COLORS_PATH), exist_ok=True)
        tmp_p = RECENT_COLORS_PATH + ".tmp"
        with open(tmp_p, "w", encoding="utf-8") as f:
            json.dump(cur, f, ensure_ascii=False, indent=2)
        os.replace(tmp_p, RECENT_COLORS_PATH)
    except Exception:
        pass
    sync_recent_colors_to_qcolordialog()
    for cb in list(_RECENT_COLORS_LISTENERS):
        try:
            cb()
        except RuntimeError:
            try:
                _RECENT_COLORS_LISTENERS.remove(cb)
            except ValueError:
                pass
        except Exception:
            pass
    return list(cur[:max_count])


def open_color_dialog_with_recents(initial_color, parent=None, title: str = "اختر لونًا") -> QColor:
    """Open Qt's full color dialog pre-populated with recent colors in its Custom Colors slots."""
    sync_recent_colors_to_qcolordialog()
    init_qc = initial_color if isinstance(initial_color, QColor) and initial_color.isValid() else QColor("#000000")
    col = QColorDialog.getColor(init_qc, parent, title, QColorDialog.DontUseNativeDialog)
    if col.isValid():
        record_recent_color(col)
    return col


QUICK_GRADIENT_PRESETS = [
    ("#ef4444", "#facc15", 90, "ناري"),
    ("#2563eb", "#67e8f9", 90, "جليدي"),
    ("#f59e0b", "#fef08a", 90, "ذهبي"),
    ("#111827", "#6b7280", 90, "داكن"),
    ("#ec4899", "#a855f7", 45, "وردي"),
    ("#059669", "#6ee7b7", 90, "زمردي"),
]


class _GradientPreviewBar(QWidget):
    """شريط معاينة حيّة يرسم التدرّج الخطي أو الدائري بالزاوية الدقيقة."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(26)
        self._grad = {
            "type": "linear",
            "color1": "#ef4444",
            "color2": "#facc15",
            "angle": 90.0,
        }

    def set_gradient(self, grad_dict):
        norm = normalize_fill_gradient(grad_dict)
        if norm is not None:
            self._grad = norm
            self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        r = QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -1.0)
        c1 = QColor(self._grad["color1"])
        c2 = QColor(self._grad["color2"])
        if self._grad["type"] == "radial":
            center = r.center()
            rad = max(r.width(), r.height()) * 0.55
            brush = QRadialGradient(center, rad)
        else:
            ang = math.radians(float(self._grad.get("angle", 90.0)))
            cx, cy = r.center().x(), r.center().y()
            dx = math.cos(ang) * (r.width() * 0.5)
            dy = math.sin(ang) * (r.height() * 0.5)
            brush = QLinearGradient(QPointF(cx - dx, cy - dy), QPointF(cx + dx, cy + dy))
        brush.setColorAt(0.0, c1)
        brush.setColorAt(1.0, c2)
        p.setBrush(brush)
        p.setPen(QColor("#58607a"))
        p.drawRoundedRect(r, 5.0, 5.0)
        p.end()


class QuickColorPopup(QFrame):
    """
    نافذة اختيار اللون السريعة:
    - آخر الألوان المستخدمة
    - ألوان سريعة جاهزة
    - إدخال مباشر لكود اللون
    - زر لفتح نافذة الألوان الكاملة
    - وعند allow_gradient=True: وضع «لون واحد» / «تدرّج خطي» / «تدرّج دائري» داخل نفس النافذة.
    """

    def __init__(
        self,
        current_color,
        on_select,
        parent=None,
        title: str = "اختيار لون",
        dialog_title: str = "اختر لونًا",
        allow_gradient: bool = False,
        current_gradient=None,
        on_select_gradient=None,
        _initial_mode: str = None,
        _initial_active_stop: int = 1,
    ):
        super().__init__(parent, Qt.Popup | Qt.FramelessWindowHint)
        self.setObjectName("quickColorPopup")
        self.setLayoutDirection(Qt.RightToLeft)
        self.setAttribute(Qt.WA_DeleteOnClose, True)
        self._current_color = (
            QColor(current_color)
            if isinstance(current_color, QColor) and current_color.isValid()
            else QColor("#000000")
        )
        self._on_select = on_select
        self._on_select_gradient = on_select_gradient
        self._allow_gradient = bool(allow_gradient and callable(on_select_gradient))
        self._dialog_parent = parent
        self._dialog_title = dialog_title or title
        self._title_text = title
        self._anchor_widget = None

        norm_g = normalize_fill_gradient(current_gradient)
        if norm_g is not None:
            self._grad_state = dict(norm_g)
        else:
            c1_def = self._current_color.name().lower() if self._current_color.lightness() > 30 else "#ef4444"
            c2_def = "#facc15" if c1_def != "#facc15" else "#ef4444"
            self._grad_state = {
                "type": "linear",
                "color1": c1_def,
                "color2": c2_def,
                "angle": 90.0,
            }
        self._active_stop = 2 if _initial_active_stop == 2 else 1
        if _initial_mode in ("solid", "linear", "radial"):
            self._mode = _initial_mode
        elif self._allow_gradient and norm_g is not None:
            self._mode = norm_g["type"]
        else:
            self._mode = "solid"

        self.setStyleSheet(f"""
            #quickColorPopup {{
                background-color: #1a1c26;
                border: 1px solid #3c4257;
                border-radius: 8px;
            }}
            #quickColorPopup QLabel {{
                color: #9aa4b8;
                font-size: 10px;
                font-weight: 600;
            }}
            #quickColorPopup QLineEdit {{
                background-color: {C_BG_INPUT};
                color: #f8fafc;
                border: 1px solid {C_BORDER_INPUT};
                border-radius: 4px;
                padding: 2px 5px;
                font-family: monospace;
                font-size: 11px;
                font-weight: 600;
            }}
            #quickColorPopup QLineEdit:focus {{
                border-color: {C_ACCENT_BLUE_HOVER};
            }}
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 7, 8, 8)
        root.setSpacing(5)

        hdr = QHBoxLayout()
        hdr.setContentsMargins(0, 0, 0, 0)
        hdr.setSpacing(4)
        lbl_t = QLabel(title)
        lbl_t.setStyleSheet("color: #e2e8f0; font-size: 11px; font-weight: 700;")
        hdr.addWidget(lbl_t)
        hdr.addStretch()
        lbl_hex_cur = QLabel(self._current_color.name().upper())
        lbl_hex_cur.setStyleSheet("color: #7c879e; font-family: monospace; font-size: 10px;")
        hdr.addWidget(lbl_hex_cur)
        root.addLayout(hdr)

        self._mode_btns = {}
        if self._allow_gradient:
            mode_row = QHBoxLayout()
            mode_row.setContentsMargins(0, 0, 0, 2)
            mode_row.setSpacing(3)
            for m_key, m_label in [("solid", "لون واحد"), ("linear", "تدرّج خطي"), ("radial", "تدرّج دائري")]:
                mb = QPushButton(m_label)
                mb.setCheckable(True)
                mb.setFixedHeight(24)
                mb.setCursor(Qt.PointingHandCursor)
                mb.setStyleSheet("""
                    QPushButton {
                        background-color: #232736; color: #cbd5e1;
                        border: 1px solid #3a4158; border-radius: 5px;
                        padding: 0 6px; font-size: 10px; font-weight: 700;
                    }
                    QPushButton:hover { background-color: #2e3448; border-color: #60a5fa; }
                    QPushButton:checked { background-color: #1d4ed8; color: #ffffff; border-color: #93c5fd; }
                """)
                mb.clicked.connect(lambda _=False, k=m_key: self._set_mode(k))
                mode_row.addWidget(mb, 1)
                self._mode_btns[m_key] = mb
            root.addLayout(mode_row)

        self._stack = QStackedWidget()
        root.addWidget(self._stack)

        # الصفحة 0: لون واحد
        solid_page = QWidget()
        solid_l = QVBoxLayout(solid_page)
        solid_l.setContentsMargins(0, 0, 0, 0)
        solid_l.setSpacing(5)

        recents = load_recent_colors(16)
        solid_l.addWidget(QLabel("آخر الألوان المستخدمة"))
        rec_grid = QGridLayout()
        rec_grid.setContentsMargins(0, 0, 0, 0)
        rec_grid.setSpacing(4)
        cur_hx = self._current_color.name().lower()
        for idx, hx in enumerate(recents[:16]):
            btn = self._make_swatch_btn(hx, hx.upper(), is_active=(hx == cur_hx))
            rec_grid.addWidget(btn, idx // 8, idx % 8)
        solid_l.addLayout(rec_grid)

        div = QFrame()
        div.setFrameShape(QFrame.HLine)
        div.setFixedHeight(1)
        div.setStyleSheet("background-color: #2b3042; border: none;")
        solid_l.addWidget(div)

        solid_l.addWidget(QLabel("ألوان سريعة"))
        pal_grid = QGridLayout()
        pal_grid.setContentsMargins(0, 0, 0, 0)
        pal_grid.setSpacing(4)
        for idx, (hx, name_ar) in enumerate(QUICK_PALETTE_COLORS):
            btn = self._make_swatch_btn(hx, f"{name_ar} ({hx.upper()})", is_active=(hx.lower() == cur_hx))
            pal_grid.addWidget(btn, idx // 8, idx % 8)
        solid_l.addLayout(pal_grid)

        bot = QHBoxLayout()
        bot.setContentsMargins(0, 2, 0, 0)
        bot.setSpacing(4)
        self._hex_edit = QLineEdit(self._current_color.name().upper())
        self._hex_edit.setFixedHeight(24)
        self._hex_edit.setFixedWidth(74)
        self._hex_edit.setLayoutDirection(Qt.LeftToRight)
        self._hex_edit.setAlignment(Qt.AlignCenter)
        self._hex_edit.setToolTip("اكتب كود اللون بصيغة #RRGGBB ثم اضغط Enter")
        self._hex_edit.returnPressed.connect(self._apply_hex_input)

        btn_more = QPushButton("ألوان أخرى...")
        btn_more.setIcon(svg_icon("palette", "#e2e8f0", 12))
        btn_more.setIconSize(QSize(12, 12))
        btn_more.setFixedHeight(24)
        btn_more.setToolTip("فتح نافذة الألوان الكاملة مع آخر الألوان المستخدمة والقطّارة")
        set_widget_variant(btn_more, "secondary")
        btn_more.clicked.connect(self._open_full_dialog)

        bot.addWidget(self._hex_edit)
        bot.addWidget(btn_more, 1)
        solid_l.addLayout(bot)
        self._stack.addWidget(solid_page)

        # الصفحة 1: التدرّج اللوني (خطي أو دائري)
        if self._allow_gradient:
            grad_page = QWidget()
            grad_l = QVBoxLayout(grad_page)
            grad_l.setContentsMargins(0, 0, 0, 0)
            grad_l.setSpacing(5)

            self._grad_preview = _GradientPreviewBar()
            grad_l.addWidget(self._grad_preview)

            stops_row = QHBoxLayout()
            stops_row.setSpacing(4)
            self._btn_stop1 = QPushButton("اللون الأول")
            self._btn_stop1.setFixedHeight(26)
            self._btn_stop1.setCursor(Qt.PointingHandCursor)
            self._btn_stop1.clicked.connect(lambda: self._select_active_stop(1))

            btn_swap = QPushButton("عكس")
            btn_swap.setFixedHeight(26)
            btn_swap.setFixedWidth(44)
            btn_swap.setToolTip("تبديل اللون الأول والثاني")
            set_widget_variant(btn_swap, "secondary")
            btn_swap.clicked.connect(self._swap_grad_stops)

            self._btn_stop2 = QPushButton("اللون الثاني")
            self._btn_stop2.setFixedHeight(26)
            self._btn_stop2.setCursor(Qt.PointingHandCursor)
            self._btn_stop2.clicked.connect(lambda: self._select_active_stop(2))

            stops_row.addWidget(self._btn_stop1, 1)
            stops_row.addWidget(btn_swap)
            stops_row.addWidget(self._btn_stop2, 1)
            grad_l.addLayout(stops_row)

            self._lbl_active_stop_hint = QLabel("")
            self._lbl_active_stop_hint.setStyleSheet("color: #7dd3fc; font-size: 10px;")
            grad_l.addWidget(self._lbl_active_stop_hint)

            g_pal_grid = QGridLayout()
            g_pal_grid.setContentsMargins(0, 0, 0, 0)
            g_pal_grid.setSpacing(4)
            for idx, (hx, name_ar) in enumerate(QUICK_PALETTE_COLORS):
                btn_gp = self._make_grad_swatch_btn(hx, f"{name_ar} ({hx.upper()})")
                g_pal_grid.addWidget(btn_gp, idx // 8, idx % 8)
            grad_l.addLayout(g_pal_grid)

            btn_stop_full = QPushButton("مختار ألوان كامل للون النشط...")
            btn_stop_full.setIcon(svg_icon("palette", "#e2e8f0", 12))
            btn_stop_full.setIconSize(QSize(12, 12))
            btn_stop_full.setFixedHeight(24)
            set_widget_variant(btn_stop_full, "secondary")
            btn_stop_full.clicked.connect(self._open_full_dialog_for_stop)
            grad_l.addWidget(btn_stop_full)

            # صف الزاوية (يظهر فقط في التدرّج الخطي)
            self._angle_container = QWidget()
            ang_l = QVBoxLayout(self._angle_container)
            ang_l.setContentsMargins(0, 2, 0, 0)
            ang_l.setSpacing(3)
            ang_top = QHBoxLayout()
            ang_top.setSpacing(4)
            ang_top.addWidget(QLabel("الزاوية:"))
            self._angle_slider = QSlider(Qt.Horizontal)
            self._angle_slider.setRange(0, 360)
            self._angle_slider.setValue(int(round(self._grad_state["angle"])))
            self._angle_spin = QSpinBox()
            self._angle_spin.setRange(0, 360)
            self._angle_spin.setSuffix("°")
            self._angle_spin.setValue(int(round(self._grad_state["angle"])))
            configure_spinbox(self._angle_spin, min_w=54, height=22)
            self._angle_slider.valueChanged.connect(self._on_angle_changed)
            self._angle_spin.valueChanged.connect(self._on_angle_changed)
            ang_top.addWidget(self._angle_slider, 1)
            ang_top.addWidget(self._angle_spin)
            ang_l.addLayout(ang_top)

            ang_presets = QHBoxLayout()
            ang_presets.setSpacing(3)
            for lbl_a, val_a in [("عمودي 90°", 90), ("أفقي 0°", 0), ("مائل 45°", 45), ("مائل 135°", 135)]:
                ba = QPushButton(lbl_a)
                ba.setFixedHeight(21)
                ba.setStyleSheet(
                    "QPushButton { background:#232736; color:#cbd5e1; border:1px solid #3a4158; "
                    "border-radius:4px; padding:0 4px; font-size:9px; }"
                    "QPushButton:hover { border-color:#93c5fd; color:#fff; }"
                )
                ba.clicked.connect(lambda _=False, v=val_a: self._on_angle_changed(v))
                ang_presets.addWidget(ba, 1)
            ang_l.addLayout(ang_presets)
            grad_l.addWidget(self._angle_container)

            grad_l.addWidget(QLabel("تدرّجات سريعة:"))
            pre_row = QHBoxLayout()
            pre_row.setSpacing(4)
            for c1_p, c2_p, ang_p, tip_p in QUICK_GRADIENT_PRESETS:
                bp = QPushButton()
                bp.setFixedSize(30, 20)
                bp.setCursor(Qt.PointingHandCursor)
                bp.setToolTip(tip_p)
                bp.setStyleSheet(
                    f"QPushButton {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1, "
                    f"stop:0 {c1_p}, stop:1 {c2_p}); border: 1px solid #464d66; border-radius: 4px; padding: 0; }}"
                    f"QPushButton:hover {{ border: 2px solid #fde047; }}"
                )
                bp.clicked.connect(
                    lambda _=False, a=c1_p, b=c2_p, g=ang_p: self._apply_gradient_preset(a, b, g)
                )
                pre_row.addWidget(bp)
            pre_row.addStretch()
            grad_l.addLayout(pre_row)

            btn_apply_grad = QPushButton("تطبيق التدرّج")
            btn_apply_grad.setFixedHeight(27)
            set_widget_variant(btn_apply_grad, "primary")
            btn_apply_grad.clicked.connect(self._commit_gradient)
            grad_l.addWidget(btn_apply_grad)

            self._stack.addWidget(grad_page)
            self._set_mode(self._mode)
            self._refresh_gradient_ui()

    def _set_mode(self, mode_key: str):
        if not self._allow_gradient:
            self._mode = "solid"
            return
        if mode_key not in ("solid", "linear", "radial"):
            mode_key = "solid"
        self._mode = mode_key
        for k, b in self._mode_btns.items():
            b.blockSignals(True)
            b.setChecked(k == mode_key)
            b.blockSignals(False)
        if mode_key == "solid":
            self._stack.setCurrentIndex(0)
        else:
            self._grad_state["type"] = mode_key
            self._stack.setCurrentIndex(1)
            self._angle_container.setVisible(mode_key == "linear")
            self._refresh_gradient_ui()
        self.adjustSize()

    def _select_active_stop(self, stop_num: int):
        self._active_stop = 2 if stop_num == 2 else 1
        self._refresh_gradient_ui()

    def _swap_grad_stops(self):
        self._grad_state["color1"], self._grad_state["color2"] = (
            self._grad_state["color2"],
            self._grad_state["color1"],
        )
        self._refresh_gradient_ui()

    def _on_angle_changed(self, val: int):
        v = max(0, min(360, int(val)))
        self._grad_state["angle"] = float(v)
        self._angle_slider.blockSignals(True)
        self._angle_spin.blockSignals(True)
        self._angle_slider.setValue(v)
        self._angle_spin.setValue(v)
        self._angle_slider.blockSignals(False)
        self._angle_spin.blockSignals(False)
        self._grad_preview.set_gradient(self._grad_state)

    def _apply_gradient_preset(self, c1: str, c2: str, angle: float):
        self._grad_state["color1"] = c1
        self._grad_state["color2"] = c2
        if self._mode == "linear":
            self._on_angle_changed(int(angle))
        self._refresh_gradient_ui()

    def _set_active_stop_color(self, qc: QColor):
        if not qc or not qc.isValid():
            return
        record_recent_color(qc)
        key = "color1" if self._active_stop == 1 else "color2"
        self._grad_state[key] = qc.name().lower()
        self._refresh_gradient_ui()

    def _refresh_gradient_ui(self):
        if not self._allow_gradient:
            return
        self._grad_preview.set_gradient(self._grad_state)
        c1 = QColor(self._grad_state["color1"])
        c2 = QColor(self._grad_state["color2"])
        fg1 = "#ffffff" if c1.lightness() < 140 else "#111217"
        fg2 = "#ffffff" if c2.lightness() < 140 else "#111217"
        brd1 = "2px solid #fde047" if self._active_stop == 1 else "1px solid #58607a"
        brd2 = "2px solid #fde047" if self._active_stop == 2 else "1px solid #58607a"
        self._btn_stop1.setStyleSheet(
            f"QPushButton {{ background-color: {c1.name()}; color: {fg1}; border: {brd1}; "
            f"border-radius: 5px; font-size: 10px; font-weight: 700; }}"
        )
        self._btn_stop2.setStyleSheet(
            f"QPushButton {{ background-color: {c2.name()}; color: {fg2}; border: {brd2}; "
            f"border-radius: 5px; font-size: 10px; font-weight: 700; }}"
        )
        stop_name = "الأول" if self._active_stop == 1 else "الثاني"
        self._lbl_active_stop_hint.setText(f"اختر لونًا للطرف {stop_name} من الشبكة بالأسفل:")

    def _make_grad_swatch_btn(self, hex_code: str, tip: str) -> QPushButton:
        btn = QPushButton()
        btn.setFixedSize(22, 22)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setToolTip(tip)
        btn.setStyleSheet(
            f"QPushButton {{ background-color: {hex_code}; border: 1px solid #464d66; "
            f"border-radius: 4px; padding: 0; }}"
            f"QPushButton:hover {{ border: 2px solid #93c5fd; }}"
        )
        btn.clicked.connect(lambda _=False, hx=hex_code: self._set_active_stop_color(QColor(hx)))
        return btn

    def _open_full_dialog_for_stop(self):
        key = "color1" if self._active_stop == 1 else "color2"
        init_c = QColor(self._grad_state[key])
        parent_w = self._dialog_parent
        title_t = self._title_text
        dlg_t = self._dialog_title
        cb_col = self._on_select
        cb_grad = self._on_select_gradient
        cur_col = QColor(self._current_color)
        grad_copy = dict(self._grad_state)
        active_stop = self._active_stop
        mode_cur = self._mode
        anchor = self._anchor_widget
        self.close()
        picked = open_color_dialog_with_recents(init_c, parent_w, "اختر لون طرف التدرّج")
        if picked.isValid():
            grad_copy[key] = picked.name().lower()
        reopened = QuickColorPopup(
            cur_col, cb_col, parent=parent_w, title=title_t, dialog_title=dlg_t,
            allow_gradient=True, current_gradient=grad_copy, on_select_gradient=cb_grad,
            _initial_mode=mode_cur, _initial_active_stop=active_stop,
        )
        reopened.popup_at(anchor)

    def _commit_gradient(self):
        if not self._allow_gradient or not callable(self._on_select_gradient):
            return
        g_out = dict(self._grad_state)
        g_out["type"] = "radial" if self._mode == "radial" else "linear"
        record_recent_color(g_out["color1"])
        record_recent_color(g_out["color2"])
        cb = self._on_select_gradient
        self.close()
        cb(g_out)

    def _make_swatch_btn(self, hex_code: str, tip: str, is_active: bool = False) -> QPushButton:
        btn = QPushButton()
        btn.setFixedSize(22, 22)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setToolTip(tip)
        border_col = "#60a5fa" if is_active else "#464d66"
        border_w = "2px" if is_active else "1px"
        btn.setStyleSheet(
            f"QPushButton {{ background-color: {hex_code}; border: {border_w} solid {border_col}; "
            f"border-radius: 4px; padding: 0; }}"
            f"QPushButton:hover {{ border: 2px solid #93c5fd; }}"
        )
        btn.clicked.connect(lambda _=False, hx=hex_code: self._choose_and_close(QColor(hx)))
        return btn

    def _choose_and_close(self, qc: QColor):
        if not qc or not qc.isValid():
            return
        record_recent_color(qc)
        cb = self._on_select
        self.close()
        if callable(cb):
            cb(qc)

    def _apply_hex_input(self):
        raw = self._hex_edit.text().strip()
        if raw and not raw.startswith("#"):
            raw = "#" + raw
        qc = QColor(raw)
        if qc.isValid():
            self._choose_and_close(qc)

    def _open_full_dialog(self):
        cb = self._on_select
        parent_w = self._dialog_parent
        title = self._dialog_title
        init_c = QColor(self._current_color)
        self.close()
        col = open_color_dialog_with_recents(init_c, parent_w, title)
        if col.isValid() and callable(cb):
            cb(col)

    def popup_at(self, anchor_widget):
        self._anchor_widget = anchor_widget
        self.adjustSize()
        sz = self.sizeHint()
        if anchor_widget is not None:
            g_pos = anchor_widget.mapToGlobal(QPoint(0, anchor_widget.height() + 3))
        else:
            from PyQt5.QtGui import QCursor
            g_pos = QCursor.pos()
        screen = QApplication.screenAt(g_pos) or QApplication.primaryScreen()
        if screen is not None:
            avail = screen.availableGeometry()
            x = max(avail.left() + 4, min(g_pos.x(), avail.right() - sz.width() - 4))
            y = g_pos.y()
            if y + sz.height() > avail.bottom() - 4:
                if anchor_widget is not None:
                    y = anchor_widget.mapToGlobal(QPoint(0, -sz.height() - 3)).y()
                else:
                    y = avail.bottom() - sz.height() - 4
            y = max(avail.top() + 4, y)
            g_pos = QPoint(x, y)
        self.move(g_pos)
        self.show()


# ---------------------------------------------------------------------------
# First-Use AI Tool Notices (Arabic RTL, concise, clear, per-tool persistence)
# ---------------------------------------------------------------------------
AI_NOTICES_CONFIG_PATH = os.path.expanduser("~/.config/CleanManga/ai_notices_seen.json")

AI_TOOL_NOTICES = {
    "ai_translation": (
        "تنبيه — اقتراح الترجمة",
        "تقترح هذه الأداة ترجمةً أولية للمساعدة فقط؛ اعتمد الترجمة البشرية وراجع الصياغة والمعنى قبل التثبيت.",
    ),
    "ai_region_typeset": (
        "تنبيه — أداة المنطقة الذكية",
        "أداة تجريبية لترتيب النصوص فوق القصاصات وتقدير مواضعها؛ راجع بعدها الأحجام والمحاذاة والترجمة.",
    ),
    "ai_fullpage_typeset": (
        "تنبيه — الضبط الآلي للصفحة",
        "أداة تجريبية لتنسيق الصفحة كاملةً؛ قد تغفل تفاصيل أو تخطئ في المقاس، فراجع الصفحة بعدها دائمًا.",
    ),
    "ai_clean_region": (
        "تنبيه — تنظيف القصاصة آليًّا",
        "تنظّف الخلفية وتزيل النص الأصلي داخل القصاصة فقط؛ راجع الرسم بعد التطبيق.",
    ),
    "ai_bubble_detect": (
        "تنبيه — كشف الفقاعات التلقائي",
        "يكشف حدود الفقاعات البيضاء فقط، وقد يغفل حدودًا رقيقة أو يضيف زوائد؛ راجع الغشاء الأحمر قبل الاعتماد.",
    ),
    "ai_typeset_auto": (
        "تنبيه — الترقيم والتنسيق الآلي",
        "أداة لترقيم الفقاعات واقتراح الخطوط والمقاسات؛ راجع الترتيب والخطوط وتوزيع الأسطر قبل التصدير.",
    ),
    "ai_inpaint": (
        "تنبيه — الترميم الذكي",
        "يمسح النصوص فوق الخلفيات ويرمّمها فقط؛ راجع جودة الرسم بعد التطبيق.",
    ),
    "ai_ocr_align": (
        "تنبيه — قراءة الياباني والمطابقة",
        "القراءة دون إنترنت للنص الياباني فقط، والمطابقة مع ملف الحلقة تجريبية؛ راجع تطابق كل سطر مع فقاعته، لا سيما في المؤثرات والنصوص الصغيرة.",
    ),
}


def _load_seen_ai_notices():
    try:
        if os.path.exists(AI_NOTICES_CONFIG_PATH):
            with open(AI_NOTICES_CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                return {str(k): bool(v) for k, v in data.items()}
    except Exception:
        pass
    return {}


def _save_seen_ai_notices(seen_map):
    try:
        os.makedirs(os.path.dirname(AI_NOTICES_CONFIG_PATH), exist_ok=True)
        tmp_path = AI_NOTICES_CONFIG_PATH + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(seen_map, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, AI_NOTICES_CONFIG_PATH)
    except Exception:
        pass


def confirm_ai_first_use(tool_key, parent=None, title=None, message=None) -> bool:
    """
    Display a clear Arabic RTL notice before the first use of an AI tool.
    Returns True if the user chooses to proceed (or has already dismissed it).
    """
    seen = _load_seen_ai_notices()
    if seen.get(tool_key):
        return True

    def_title, def_msg = AI_TOOL_NOTICES.get(
        tool_key,
        ("تنبيه — أداة مساعدة", "هذه أداة مساعدة قيد الاختبار، والأفضل أن تراجع نتائجها خلفها."),
    )
    dlg_title = title or def_title
    dlg_msg = message or def_msg

    from PyQt5.QtWidgets import QCheckBox, QDialog

    dlg = QDialog(parent)
    dlg.setLayoutDirection(Qt.RightToLeft)
    dlg.setWindowTitle(dlg_title)
    dlg.setMinimumWidth(420)
    dlg.setStyleSheet(
        f"QDialog {{ background-color: {C_BG_WINDOW}; color: {C_TEXT_PRIMARY}; }}"
    )

    root = QVBoxLayout(dlg)
    root.setContentsMargins(16, 14, 16, 14)
    root.setSpacing(12)

    card = QFrame(dlg)
    card.setStyleSheet(
        "QFrame { background-color: #1f2433; border: 1px solid #3b445c; "
        "border-right: 3px solid #f59e0b; border-radius: 7px; }"
    )
    card_l = QHBoxLayout(card)
    card_l.setContentsMargins(12, 12, 12, 12)
    card_l.setSpacing(10)

    ico_lbl = QLabel(card)
    ico_lbl.setStyleSheet("border: none; background: transparent;")
    ico_lbl.setPixmap(svg_icon("info", "#fbbf24", 24).pixmap(24, 24))
    ico_lbl.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
    card_l.addWidget(ico_lbl)

    txt_lbl = QLabel(dlg_msg, card)
    txt_lbl.setWordWrap(True)
    txt_lbl.setAlignment(Qt.AlignRight | Qt.AlignAbsolute | Qt.AlignVCenter)
    txt_lbl.setStyleSheet(
        "color: #f1f5f9; font-size: 13px; line-height: 1.6; border: none; background: transparent;"
    )
    card_l.addWidget(txt_lbl, 1)
    root.addWidget(card)

    chk_hide = QCheckBox("لا تُظهر هذا التنبيه لهذه الأداة مجددًا", dlg)
    chk_hide.setChecked(True)
    chk_hide.setStyleSheet("color: #cbd5e1; font-size: 12px;")
    root.addWidget(chk_hide)

    btns = QHBoxLayout()
    btns.setSpacing(8)
    btns.addStretch()

    btn_ok = QPushButton("فهمت، متابعة", dlg)
    btn_ok.setFixedHeight(32)
    set_widget_variant(btn_ok, "primary")
    btn_ok.clicked.connect(dlg.accept)

    btn_cancel = QPushButton("إلغاء", dlg)
    btn_cancel.setFixedHeight(32)
    set_widget_variant(btn_cancel, "secondary")
    btn_cancel.clicked.connect(dlg.reject)

    btns.addWidget(btn_ok)
    btns.addWidget(btn_cancel)
    root.addLayout(btns)

    accepted = (dlg.exec_() == QDialog.Accepted)
    if accepted and chk_hide.isChecked():
        seen[tool_key] = True
        _save_seen_ai_notices(seen)
    return accepted

