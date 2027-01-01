"""Bind declarative forms to the same editor actions and validated values."""
from PySide6.QtCore import QObject, QEvent, QTimer, Qt, QModelIndex, QBuffer, QIODevice
from PySide6.QtWidgets import (QWidget, QLineEdit, QComboBox, QSpinBox, QPushButton,
                               QCheckBox, QRadioButton, QProgressBar, QListWidget, QPlainTextEdit, QDoubleSpinBox, QSlider)
from quick_workspace import dialog_surface


class Form(QObject):
    def __init__(self, dialog, rows, actions, size=(560, 610)):
        super().__init__(dialog)
        self.dialog = dialog
        self.rows = rows
        self.actions = actions
        self.host = QWidget(dialog)
        self.host.setLayout(dialog.layout())
        self.host.hide()
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.sync)
        self.items = []
        self.host.installEventFilter(self)
        for label, field in rows:
            if isinstance(field, str):
                field = getattr(dialog, field)
            self.items.append(field)
            if not field:
                continue
            field.installEventFilter(self)
            if isinstance(field, QListWidget):
                field.currentRowChanged.connect(self.schedule)
                model = field.model()
                for signal in (model.rowsMoved, model.rowsInserted, model.rowsRemoved, model.modelReset):
                    signal.connect(self.schedule)
            for name in ("textChanged", "currentIndexChanged", "toggled", "valueChanged", "itemChanged"):
                signal = getattr(field, name, None)
                if signal is not None:
                    signal.connect(self.schedule)
        for _, _, button in actions:
            button.installEventFilter(self)
        data = [self.describe(i) for i in range(len(rows))]
        self.snapshot = data.copy()
        self.root = dialog_surface(dialog, "Form.qml", {
            "title": dialog.windowTitle(), "fields": data,
            "commands": [{"label": label, "icon": icon} for label, icon, _ in actions],
        }, *size)
        self.root.change.connect(self.change)
        self.root.reorder.connect(self.reorder)
        self.root.run.connect(self.run)
        self.sync()

    def schedule(self, *args):
        if not self.timer.isActive():
            self.timer.start(0)

    def eventFilter(self, obj, event):
        if event.type() in (QEvent.EnabledChange, QEvent.ShowToParent, QEvent.HideToParent,
                            QEvent.LayoutRequest, QEvent.ToolTipChange):
            self.schedule()
        return False

    def describe(self, index):
        label = self.rows[index][0]
        w = self.items[index]
        if w is None:
            return dict(kind="heading", label=label, active=True, shown=True)
        result = dict(label=label, active=w.isEnabled(), shown=not w.isHidden())
        if hasattr(self.dialog, "text_group"):
            for group in (self.dialog.text_group, self.dialog.image_group):
                if group.isAncestorOf(w):
                    result["shown"] = not group.isHidden() and not w.isHidden()
        if w is getattr(self.dialog, "preview_label", None):
            buffer = QBuffer()
            buffer.open(QIODevice.WriteOnly)
            pix = w.pixmap()
            if pix and not pix.isNull():
                pix.save(buffer, "PNG")
            result.update(kind="preview", value="data:image/png;base64," + bytes(buffer.data().toBase64()).decode())
        elif isinstance(w, QLineEdit):
            result.update(kind="text", value=w.text(), hint=w.placeholderText(),
                          password=w.echoMode() == QLineEdit.Password, readonly=w.isReadOnly())
        elif isinstance(w, QPlainTextEdit):
            result.update(kind="memo", value=w.toPlainText())
        elif isinstance(w, (QRadioButton, QCheckBox)):
            result.update(kind="radio" if isinstance(w, QRadioButton) else "check",
                          label=label or w.text(), value=w.isChecked())
        elif isinstance(w, QComboBox):
            result.update(kind="combo", value=w.currentIndex(), editable=w.isEditable(), text=w.currentText(),
                          choices=[w.itemText(i) for i in range(w.count())])
        elif isinstance(w, (QSpinBox, QDoubleSpinBox, QSlider)):
            factor = 10**w.decimals() if isinstance(w, QDoubleSpinBox) else 1
            result.update(kind="number", value=round(w.value()*factor),
                          minimum=round(w.minimum()*factor), maximum=round(w.maximum()*factor),
                          scale=factor, step=max(1, round(w.singleStep()*factor)))
        elif isinstance(w, QPushButton):
            color = ""
            if hasattr(self.dialog, "current_text_color"):
                if w is self.dialog.btn_color:
                    color = self.dialog.current_text_color.name()
                elif w is self.dialog.btn_stroke_col:
                    color = self.dialog.current_stroke_color.name()
            if hasattr(self.dialog, "_text_color"):
                if w is self.dialog.btn_text_col:
                    color = self.dialog._text_color.name()
                elif w is self.dialog.btn_stroke_col:
                    color = self.dialog._stroke_color.name()
            result.update(kind="button", label=label or w.text(), color=color)
        elif isinstance(w, QProgressBar):
            result.update(kind="progress", value=w.value(), maximum=w.maximum())
        elif isinstance(w, QListWidget):
            result.update(kind="list", current=w.currentRow(),
                          reorder=w.dragDropMode()==QListWidget.InternalMove,
                          checkbox=bool(w.count() and w.item(0).data(Qt.CheckStateRole) is not None),
                          fonts=[w.item(i).font().family() for i in range(w.count())],
                          choices=[w.item(i).text() for i in range(w.count())],
                          value=[w.item(i).checkState() == Qt.Checked for i in range(w.count())])
        else:
            result.update(kind="note", label=w.text(), shown=bool(w.text()) and not w.isHidden(),
                          link=w.openExternalLinks(), family=w.font().family(),
                          bold=w.font().bold(), italic=w.font().italic())
        return result

    def sync(self):
        for i, old in enumerate(self.snapshot):
            current = self.describe(i)
            if current != old:
                self.snapshot[i] = current
                self.root.fieldChanged.emit(i, current, current.get("choices") != old.get("choices"))
        self.root.setProperty("available", [b.isEnabled() for _, _, b in self.actions])
        self.root.setProperty("working", bool(getattr(self.dialog, "_exporting", False)))

    def reorder(self, index, source, target):
        w = self.items[index]
        if source == target or not (0 <= target < w.count() and 0 <= source < w.count()):
            return
        if w.model().moveRow(QModelIndex(), source, QModelIndex(), target + int(source < target)):
            w.setCurrentRow(target)
            self.schedule()

    def change(self, index, value):
        w = self.items[index]
        if not w.isEnabled():
            return
        if isinstance(w, QLineEdit):
            w.setText(value)
        elif isinstance(w, QPlainTextEdit):
            w.setPlainText(value)
        elif isinstance(w, QComboBox):
            if isinstance(value, str) and w.isEditable():
                w.setEditText(value)
            else:
                w.setCurrentIndex(int(value))
        elif isinstance(w, (QSpinBox, QDoubleSpinBox, QSlider)):
            w.setValue(float(value) / 10**w.decimals() if isinstance(w, QDoubleSpinBox) else int(value))
        elif isinstance(w, QListWidget):
            w.setCurrentRow(int(value))
            item = w.item(int(value))
            if item.data(Qt.CheckStateRole) is not None:
                item.setCheckState(Qt.Unchecked if item.checkState() == Qt.Checked else Qt.Checked)
        else:
            w.click()
        self.schedule()

    def run(self, index):
        self.actions[index][2].click()
        self.schedule()
