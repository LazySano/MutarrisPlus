"""Qt Quick controls backed by the same actions as the editor and shortcuts."""
from pathlib import Path
import os
import PySide6

if os.name == "nt":
    _qt_dll_dir = os.add_dll_directory(str(Path(PySide6.__file__).parent))

from PySide6.QtCore import QUrl, Qt, QEvent, QObject
from PySide6.QtGui import QColor, QFontDatabase
from PySide6.QtQml import QQmlEngine
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6.QtWidgets import QPushButton, QComboBox, QSpinBox, QLabel, QSizePolicy

ROOT = Path(__file__).resolve().parent


class ActionWatcher(QObject):
    def __init__(self, parent, refresh):
        super().__init__(parent)
        self.refresh = refresh

    def eventFilter(self, obj, event):
        if event.type() in (QEvent.EnabledChange, QEvent.ToolTipChange):
            self.refresh()
        return False


def dialog_surface(dialog, name, properties, width, height):
    from PySide6.QtWidgets import QVBoxLayout
    owner = dialog.parentWidget()
    engine = getattr(owner, "quick_engine", None)
    view = QQuickWidget(engine, dialog) if engine else QQuickWidget(dialog)
    view.setResizeMode(QQuickWidget.SizeRootObjectToView)
    view.setProperty("editorInput", True)
    view.setInitialProperties(properties)
    view.setSource(QUrl.fromLocalFile(str(ROOT / "qml" / name)))
    if not view.rootObject():
        raise RuntimeError(str(view.errors()))
    layout = QVBoxLayout(dialog)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.addWidget(view)
    dialog.resize(width, height)
    dialog.quick_view = view
    return view.rootObject()


def mount(window, layout, header, destinations, focus, canvas, toolbar,
          inspector, footer, library, imports, groups):
    QQuickStyle.setStyle("Basic")
    engine = QQmlEngine(window)
    window.quick_engine = engine
    QFontDatabase.addApplicationFont(str(ROOT / "ui_fonts/Symbols.ttf"))
    window.quick_bars = {}

    def bar(kind, parent_layout, index, height, entries):
        view = QQuickWidget(engine, parent_layout.parentWidget())
        view.setObjectName(kind)
        view.setClearColor(QColor("#121018"))
        view.setResizeMode(QQuickWidget.SizeRootObjectToView)
        view.setFixedHeight(height)
        view.setFocusPolicy(Qt.StrongFocus)
        view.setInitialProperties({
            "kind": kind, "logo": QUrl.fromLocalFile(str(ROOT / "logo.svg")),
            "entries": [{"symbol": symbol, "label": name, "tip": btn.toolTip() or name}
                        for symbol, name, btn in entries]
        })
        operations = kind in ("cleanup", "dialogue")
        component = "Operations.qml" if operations else "Surface.qml"
        if operations:
            view.setClearColor(QColor("#25212f"))
        view.setSource(QUrl.fromLocalFile(str(ROOT / "qml" / component)))
        root = view.rootObject()
        if not root:
            raise RuntimeError(str(view.errors()))
        window.quick_bars[kind] = view
        parent_layout.insertWidget(index, view)

        def trigger(i):
            if 0 <= i < len(entries):
                entries[i][2].click()

        def update(*args):
            if operations:
                from ui_theme import svg_icon
                stop_key = svg_icon("stop", "#ffffff", 14).cacheKey()
                root.setProperty("stopping", [
                    b.text() == "إيقاف" or b.icon().cacheKey() == stop_key
                    for _, _, b in entries])
                root.setProperty("tips", [b.toolTip() for _, _, b in entries])
            root.setProperty("selection", [btn.isChecked() for _, _, btn in entries])
            root.setProperty("available", [btn.isEnabled() for _, _, btn in entries])

        root.trigger.connect(trigger)
        view.watcher = ActionWatcher(view, update)
        for _, _, button in entries:
            button.installEventFilter(view.watcher)
            button.toggled.connect(update)
            if hasattr(button, "presentationChanged"):
                button.presentationChanged.connect(update)
        update()
        return root

    def operation(symbol, label, preview, accept, clear):
        return [(symbol, label, preview), ("checklist", "تطبيق", accept),
                ("close", "إلغاء", clear)]

    w = window
    cleanup = (
        operation("brush", "تبييض", w.btn_auto_detect, w.btn_confirm_batch, w.btn_clear_preview)
        + operation("brush", "تبييض", w.btn_detect_all_pages, w.btn_confirm_all, w.btn_clear_all_previews)
        + operation("auto_fix_high", "ترميم", w.btn_detect_inpaint_page,
                    w.btn_confirm_inpaint_page, w.btn_clear_inpaint_preview)
        + operation("auto_fix_high", "ترميم", w.btn_detect_inpaint_all,
                    w.btn_confirm_inpaint_all, w.btn_clear_all_inpaint_previews)
    )
    dialogue = (
        operation("edit_note", "ترقيم", w.btn_preview_typeset, w.btn_confirm_typeset,
                  w.btn_clear_typeset_preview)
        + operation("edit_note", "ترقيم", w.btn_detect_all_pages_typeset,
                    w.btn_confirm_all_pages_typeset, w.btn_clear_all_typeset_preview)
        + operation("gesture", "مؤثرات", w.btn_preview_free_texts,
                    w.btn_confirm_free_texts, w.btn_clear_free_texts)
        + operation("gesture", "مؤثرات", w.btn_detect_all_free_texts_typeset,
                    w.btn_confirm_all_free_texts_typeset, w.btn_clear_all_free_texts_preview)
        + [("folder_open", "استيراد", w.btn_import_script),
           ("edit_note", "لصق", w.btn_paste_script),
           ("translate", "جدول الترجمة", w.btn_subtitle_align),
           ("format_paint", "تنسيق فوري", w.btn_typeset_current_page)]
    )
    bleach, queue = groups[0][0], groups[1][0]
    presets, editor, watermark = groups[2]
    adv_tools, api_cfg, font_prof = groups[3][0], groups[4][0], groups[5][0]
    for kind, card, entries, index, height in (
        ("cleanup", bleach, cleanup, 1, 110),
        ("dialogue", queue, dialogue, 2, 204),
    ):
        for _, _, button in entries:
            button.hide()
        bar(kind, card.layout(), index, height, entries)
    for card, title in ((bleach, "التبييض والترميم"), (queue, "النصوص والترجمة"),
                        (presets, "أنماط النص"), (editor, "خصائص الكتابة")):
        box = card.layout()
        box.setContentsMargins(10, 9, 10, 10)
        box.setSpacing(7)
        caption = QLabel(title)
        caption.setObjectName("inspectorHeading")
        box.insertWidget(0, caption)
        card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Maximum)
        for control in card.findChildren(QPushButton):
            if control.isHidden() or card is presets or control in w._recent_color_btns:
                continue
            if control.minimumWidth() == control.maximumWidth() and control.width() <= 28:
                control.setFixedWidth(28 if card is editor else 32)
            control.setFixedHeight(32)
        for control in card.findChildren(QComboBox) + card.findChildren(QSpinBox):
            control.setFixedHeight(32)
    for index, title in ((8, "تحرير النص"), (6, "الحدود والألوان"),
                         (3, "المقاسات والتحويل")):
        heading = QLabel(title)
        heading.setObjectName("propertyHeading")
        editor.layout().insertWidget(index, heading)
    mount_metrics(w, editor)
    window.quick_strokes = editor_rows(w, editor, 10, [
        [(w.stroke_cb, "حد أول", 70, ""), (w.stroke_spin, "السماكة", 76, ""),
         (w.stroke_pos_combo, "موضع الحد", 112, ""), (w.btn_stroke_color, "لون الحد", 48, "format_paint")],
        [(w.stroke2_cb, "حد ثانٍ", 70, ""), (w.stroke2_spin, "السماكة", 76, ""),
         (w.btn_stroke2_color, "لون الحد الثاني", 48, "format_paint")],
    ])
    window.quick_warp = editor_rows(w, editor, 8, [
        [(w.warp_style_combo, "نمط التقويس", 124, ""), (w.warp_bend_spin, "الانحناء", 75, ""),
         (w.warp_h_spin, "التشويه الأفقي", 75, ""), (w.warp_v_spin, "التشويه الرأسي", 75, "")],
    ])
    window.quick_typography = editor_rows(w, editor, 1, [
        [(w.font_combo, "الخط", 180, ""), (w.font_size_spin, "حجم الخط", 79, ""),
         (w.btn_manage_fonts, "إدارة الخطوط", 46, "settings")],
        [(w.align_btn_right, "", 43, "align"), (w.align_btn_center, "", 43, "align"),
         (w.align_btn_justify, "", 43, "align"), (w.align_btn_justify_all, "", 43, "align"),
         (w.align_btn_left, "", 43, "align"), (w.btn_bold, "B", 43, ""), (w.btn_italic, "I", 43, "")],
        [(w.auto_fit_cb, "حجم تلقائي", 115, ""), (w.barrel_fit_cb, "بيضاوي", 102, ""),
         (w.btn_text_color, "لون النص", 90, "")],
    ])
    window.quick_text_actions = editor_rows(w, editor, editor.layout().count(), [
        [(w.btn_oval_shape, "بديل", 58, ""), (w.btn_kashida_balance, "كشيدة", 69, ""),
         (w.btn_reset_rich, "موحد", 61, ""),
         (w.btn_split_bubble, "فصل", 66, ""), (w.btn_copy_format, "نسخ", 42, "content_copy"),
         (w.btn_apply_format, "لصق", 42, "auto_fix_high"), (w.btn_delete_text, "حذف", 42, "delete")],
    ])
    w.wm_title_lbl.hide()
    window.quick_watermark = editor_rows(w, watermark, 0, [
        [(w.btn_apply_wm_page, "الشعار بالصفحة", 120, ""), (w.btn_apply_wm_all, "بالكل", 80, ""),
         (w.btn_clear_wm_page, "حذف", 44, "close"), (w.btn_wm_settings, "إعدادات", 44, "settings")],
    ])
    window.quick_adv_tools = editor_rows(w, adv_tools, adv_tools.layout().count(), [
        [(w.btn_adv_proofread, "التدقيق السريع", 160, "checklist", True),
         (w.btn_adv_glossary, "القاموس", 140, "menu_book", True)],
        [(w.btn_adv_raw_clean, "تنظيف الصور", 150, "auto_fix_high", True),
         (w.btn_adv_find_replace, "بحث واستبدال", 150, "search", True)],
        [(w.btn_adv_snap_guides, "محاذاة مغناطيسية", 160, "center_focus_strong", True),
         (w.btn_adv_chapter_handoff, "تسليم الفصل", 140, "share", True)],
        [(w.btn_adv_team_pack, "حزمة الفريق", 110, ""),
         (w.btn_adv_check_updates, "التحديثات", 100, "download", True),
         (w.btn_adv_tour, "جولة سريعة", 90, "")],
    ])
    window.quick_api_cfg = editor_rows(w, api_cfg, api_cfg.layout().count(), [
        [(w.btn_open_api_cfg_tab3, "إعدادات API الترجمة", 280, "translate", True)],
    ])
    window.quick_font_prof = editor_rows(w, font_prof, font_prof.layout().count(), [
        [(w.btn_save_font_profile, "اعتماد تعديلات الخطوط الدائمة", 280, "save", True)],
        [(w.btn_learn_current_page, "تعلّم الصفحة الآن", 150, ""),
         (w.btn_undo_style_batch, "تراجع عن آخر دفعة", 150, "")],
        [(w.btn_save_style_checkpoint, "حفظ نقطة أمان", 150, ""),
         (w.btn_restore_style_baseline, "استعادة نقطة الأمان", 150, "")],
    ])
    editor.layout().setSpacing(8)
    w.selected_text_edit.setMinimumHeight(76)
    w.tool_tabs.setDocumentMode(True)
    w.tool_tabs.tabBar().setExpanding(True)
    for color in (w.btn_stroke_color, w.btn_stroke2_color):
        color.setFixedWidth(22)
    w.tool_tabs.setStyleSheet("""
        QLabel#propertyHeading { color: #bda7eb; padding-top: 6px;
                                 font-size: 14px; font-weight: 700; }
        #ed_box QLabel[role="muted"] { color: #d4cde1; font-size: 13px; }
        #preset_box QPushButton[variant="chip"] {
            background: #3b314d; color: #e8d6ff;
            border: none; border-radius: 15px; font-size: 14px;
        }
        #preset_box QPushButton[variant="chip"]:hover { background: #58416e; }
        #preset_box QPushButton[variant="chip"]:pressed { background: #715095; border-radius: 7px; }
        #ed_box QPlainTextEdit, #ed_box QTextEdit {
            padding: 8px; background: #18141f; border-radius: 14px;
            border: 1px solid #514662;
        }
        #ed_box QPlainTextEdit:focus, #ed_box QTextEdit:focus { border-color: #d9baff; }
        QTabWidget::pane { background: #191620; border: none; }
        QTabBar::tab { padding: 8px 10px; min-width: 110px; font-size: 14px;
                        border: none; border-radius: 16px; background: #332e40; }
        QTabBar::tab:selected { background: #d7befa; color: #302042; }
        QFrame[card="true"] { background: #25212f; border: none; border-radius: 18px; }
        QLabel#inspectorHeading { color: #e3ceff; font-size: 17px; font-weight: 700; }
        QSpinBox, QComboBox { background: #17141f; border: 1px solid #544b66;
                              border-radius: 10px; font-size: 13px; }
        QSpinBox:focus, QComboBox:focus { border-color: #d9c2ff; }
        QPushButton[variant="toggle"] { border-radius: 10px; background: #393249; }
        QPushButton[variant="toggle"]:checked { background: #7251ad; border-color: #d6bcff; }
        QLabel[role="queue-preview"] { background: #191621; border: none; border-radius: 11px;
                                      padding: 8px; font-size: 14px; }
    """)
    header.hide()
    footer.hide()
    for widget in imports:
        widget.hide()
    nav = list(zip(("format_paint", "edit_note", "text_fields", "checklist",
                    "translate", "stylus"), (b.text() for b in destinations), destinations))
    nav.append(("center_focus_strong", "التركيز", focus))
    navigation = bar("navigation", layout, 0, 68, nav)
    show_all = QPushButton(window)
    show_all.hide()
    show_all.setCheckable(True)
    show_all.setChecked(True)
    show_all.setToolTip("عرض جميع مجموعات الأدوات أو التركيز على القسم المحدد")
    bar("context", inspector, 0, 48, [
        ("grid_view", "عرض الكل", show_all),
        ("search", "بحث", window.btn_find_replace_canvas),
        ("menu_book", "الدليل", window.btn_help_guide),
    ])

    def select_group(index):
        navigation.setProperty("current", index)
        show_all.setChecked(False)
        refresh_groups()

    def refresh_groups():
        full = show_all.isChecked()
        active = navigation.property("current")
        window.tool_tabs.tabBar().setVisible(full)
        for i, group in enumerate(groups):
            for card in group:
                card.setVisible(full or active == i)
        window.tool_tabs.currentWidget().verticalScrollBar().setValue(0)

    def change_tab(index):
        if navigation.property("current") // 3 != index:
            navigation.setProperty("current", index * 3)
            refresh_groups()

    window.tool_tabs.currentChanged.connect(change_tab)
    show_all.toggled.connect(refresh_groups)
    for i, button in enumerate(destinations):
        button.clicked.connect(lambda checked=False, i=i: select_group(i))

    bar("library", library, 0, 118, [
        ("add_photo_alternate", "صور", imports[1]),
        ("folder_open", "فصل", imports[2]),
        ("menu_book", "مجلد مانغا", imports[3]),
    ])
    bar("publish", inspector, inspector.count(), 62, [
        ("save", "حفظ", window.btn_save_project),
        ("download", "الصور", window.btn_save),
        ("layers", "PSD", window.btn_export_psd),
    ])
    more = QPushButton(window)
    more.hide()
    more.setCheckable(True)
    more.setToolTip("إظهار شريط الأدوات الكامل وتخصيصه")
    toolbar.hide()
    more.toggled.connect(toolbar.setVisible)
    bar("tools", canvas, 0, 54, [
        ("undo", "تراجع", window.btn_undo_canvas),
        ("redo", "إعادة", window.btn_redo_canvas),
        ("open_with", "تحديد", window.btn_select_canvas),
        ("pan_tool", "تحريك", window.btn_pan_canvas),
        ("brush", "تبييض", window.btn_brush_canvas),
        ("ink_eraser", "ممحاة", window.btn_eraser_canvas),
        ("auto_fix_high", "ترميم", window.btn_inpaint_canvas),
        ("text_fields", "نص", window.btn_free_text_canvas),
        ("compare", "مقارنة", window.btn_compare_canvas),
        ("fit_screen", "ملاءمة", window.btn_fit_canvas),
        ("more_horiz", "كل الأدوات", more),
    ])


def commands(dialog, layout, buttons):
    """Use existing actions so keyboard shortcuts and validation remain shared."""
    parent = layout.parentWidget() or dialog
    owner = dialog
    while owner and not hasattr(owner, "quick_engine"):
        owner = owner.parentWidget()
    view = QQuickWidget(owner.quick_engine, parent) if owner else QQuickWidget(parent)
    view.setFixedHeight(50)
    view.setMinimumWidth(70 * len(buttons))
    view.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
    view.setClearColor(QColor("#191620"))
    view.setResizeMode(QQuickWidget.SizeRootObjectToView)
    entries = [{"label": name, "icon": icon, "tip": btn.toolTip() or btn.text() or name}
               for name, icon, btn in buttons]
    view.setInitialProperties({"commands": entries})
    view.setSource(QUrl.fromLocalFile(str(ROOT / "qml/Commands.qml")))
    root = view.rootObject()
    if not root:
        raise RuntimeError(str(view.errors()))
    def update():
        root.setProperty("available", [btn.isEnabled() for _, _, btn in buttons])
    view.watcher = ActionWatcher(view, update)
    root.trigger.connect(lambda i: buttons[i][2].click())
    for _, _, btn in buttons:
        btn.hide()
        btn.installEventFilter(view.watcher)
    layout.addWidget(view, 2)
    update()
    if not hasattr(dialog, "quick_commands"):
        dialog.quick_commands = []
    dialog.quick_commands.append(view)
    return view


def mount_metrics(window, editor):
    controls = [
        ("تباعد الأسطر", window.line_spacing_spin), ("تباعد الحروف", window.letter_spacing_spin),
        ("عرض النص", window.text_width_spin), ("الدوران", window.rotation_spin),
        ("تمدد أفقي", window.stretch_spin), ("تمدد رأسي", window.v_stretch_spin),
        ("ميل أفقي", window.skew_x_spin), ("ميل رأسي", window.skew_y_spin),
    ]
    actions = (window.btn_perspective_mode, window.btn_clip_mask,
               window.btn_clip_mask_invert, window.btn_reset_transform_mask)
    view = QQuickWidget(window.quick_engine, editor)
    window.quick_metrics = view
    view.setFixedHeight(184)
    view.setProperty("editorInput", True)
    view.setResizeMode(QQuickWidget.SizeRootObjectToView)
    view.setInitialProperties({"schema": [
        {"name": label, "low": w.minimum(), "high": w.maximum(),
         "suffix": w.suffix(), "step": w.singleStep()} for label, w in controls
    ]})
    view.setSource(QUrl.fromLocalFile(str(ROOT / "qml/Metrics.qml")))
    root = view.rootObject()
    if not root:
        raise RuntimeError(str(view.errors()))

    def sync(*args):
        root.setProperty("numbers", [w.value() for _, w in controls])
        root.setProperty("selected", [w.isChecked() for w in actions])
        root.setProperty("available", [w.isEnabled() for w in actions])

    view.watcher = ActionWatcher(view, sync)
    root.adjust.connect(lambda index, value: controls[index][1].setValue(value))
    root.activate.connect(lambda index: actions[index].click())
    for _, spin in controls:
        spin.hide()
        spin.valueChanged.connect(sync)
        spin.quick_sync = sync
    for btn in actions:
        btn.hide()
        btn.installEventFilter(view.watcher)
        btn.toggled.connect(sync)
        btn.quick_sync = sync
    editor.layout().insertWidget(4, view)
    sync()


def editor_rows(window, parent, position, rows):
    from PySide6.QtCore import QTimer
    view = QQuickWidget(window.quick_engine, parent)
    view.setProperty("editorInput", True)
    view.setFixedHeight(len(rows) * 44 - 6)
    view.setResizeMode(QQuickWidget.SizeRootObjectToView)

    def describe(data):
        control, label, weight, icon = data[:4]
        show_label = bool(data[4]) if len(data) > 4 else False
        entry = dict(label=label, weight=weight, icon=icon, active=control.isEnabled(),
                     help=control.toolTip(), showLabel=show_label,
                     swatch=str(control.property("swatchColor") or ""))
        if isinstance(control, QComboBox):
            entry.update(type="combo", value=control.currentIndex(),
                         options=[control.itemText(i) for i in range(control.count())])
        elif isinstance(control, QSpinBox):
            entry.update(type="spin", value=control.value(), minimum=control.minimum(),
                         maximum=control.maximum(), step=control.singleStep(), suffix=control.suffix())
        else:
            entry.update(type="align" if icon == "align" else "button", value=control.isChecked())
            if icon == "align":
                entry["icon"] = ""
        return entry

    states = [[describe(d) for d in row] for row in rows]
    view.setInitialProperties({"rows": states})
    view.setSource(QUrl.fromLocalFile(str(ROOT / "qml/Editor.qml")))
    root = view.rootObject()
    if not root:
        raise RuntimeError(str(view.errors()))

    def change(r, c, value):
        control = rows[r][c][0]
        if not control.isEnabled():
            return
        if isinstance(control, QComboBox):
            control.setCurrentIndex(value)
        elif isinstance(control, QSpinBox):
            control.setValue(value)
        else:
            control.click()
        schedule()

    def sync():
        for r, row in enumerate(rows):
            for c, info in enumerate(row):
                new = describe(info)
                if new != states[r][c]:
                    states[r][c] = new
                    root.updated.emit(r, c, new)

    timer = QTimer(view)
    timer.setSingleShot(True)
    timer.timeout.connect(sync)

    def schedule(*args):
        if not timer.isActive():
            timer.start(0)

    root.change.connect(change)
    view.watcher = ActionWatcher(view, schedule)
    for row in rows:
        for control, *_ in row:
            control.hide()
            control.installEventFilter(view.watcher)
            control.quick_sync = schedule
            if isinstance(control, QComboBox):
                control.currentIndexChanged.connect(schedule)
                control.model().rowsInserted.connect(schedule)
                control.model().rowsRemoved.connect(schedule)
            elif isinstance(control, QSpinBox):
                control.valueChanged.connect(schedule)
            else:
                control.toggled.connect(schedule)
    parent.layout().insertWidget(position, view)
    return view
