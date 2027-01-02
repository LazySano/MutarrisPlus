"""Exercise the editor using a temporary project with updates disabled."""
import os
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
import cleaner as ui


class WorkspaceTest(unittest.TestCase):
    def test_navigation(self):
        app = ui.QApplication.instance() or ui.QApplication([])
        app.setLayoutDirection(ui.Qt.RightToLeft)
        ui.apply_app_theme(app)
        with patch.object(ui.MutarrisApp, "_load_startup_defaults", lambda self: None), patch.object(
            ui, "updater", None
        ), patch.object(ui, "onboarding_tour", None), patch.object(
            ui.MutarrisApp, "on_clipboard_changed", lambda self: None
        ):
            window = ui.MutarrisApp()
            window.show()
            font = ui.QFont("Tajawal")
            font.setPixelSize(28)
            text = "كلمات كثيرة\nكلمات"
            balanced = ui.balance_oval_lines_with_kashida(text, font)
            self.assertEqual(balanced.replace("ـ", ""), text)
            self.assertIn("ـ", balanced)
            self.assertEqual(ui.balance_oval_lines_with_kashida(balanced, font), balanced)
            self.assertEqual(ui.balance_oval_lines_with_kashida("كلمة", font), "كلمة")
            import updater
            with patch.object(ui, "updater", updater), patch.object(
                updater, "fetch_latest_release", return_value={"version":"9.0.0", "tag":"v9.0.0"}
            ), patch.object(updater, "load_skipped_version", return_value="v9.0.0"), patch.object(
                updater, "UpdateDialog"
            ) as prompt:
                window.check_for_updates(manual=False)
                self.assertTrue(window._update_check_worker.wait(3000))
                app.processEvents()
                prompt.assert_not_called()
                self.assertIsNone(window._update_check_worker)
                window.check_for_updates(manual=True)
                self.assertTrue(window._update_check_worker.wait(3000))
                app.processEvents()
                prompt.assert_called_once()

            from style_engine.arabic_style_brain import render_qt_ink_mask
            ink = render_qt_ink_mask("اللغة العربية", "Tajawal", 26, 100)
            self.assertGreater(ink[1], 0)
            self.assertIn("Tajawal", ui.QFontDatabase().families())
            header = window.findChild(ui.QFrame, "workspaceHeader")
            if ui.USE_QT6:
                header = window.quick_bars["navigation"]
            focus = window.findChild(ui.QPushButton, "focusMode")
            links = [b for b in window.findChildren(ui.QPushButton) if b.property("navigation")]
            self.assertEqual(len(links), 6)
            for width in (1024, 1440):
                window.resize(width, 800)
                app.processEvents()
                self.assertLess(header.height(), 72)
                self.assertGreater(window.view.height(), 350)
                for index, link in enumerate(links):
                    self.assertFalse(link.icon().isNull())
                    if ui.USE_QT6:
                        header.rootObject().trigger.emit(6)
                    else:
                        focus.click()
                    app.processEvents()
                    self.assertFalse(window.tool_tabs.isVisible())
                    if ui.USE_QT6:
                        header.rootObject().trigger.emit(index)
                    else:
                        link.click()
                    app.processEvents()
                    self.assertTrue(window.tool_tabs.isVisible())
                    self.assertEqual(window.tool_tabs.currentIndex(), index // 3)
                window.tool_tabs.setCurrentIndex(0)
                links[0].click()
                if ui.USE_QT6:
                    self.assertFalse(window.tool_tabs.tabBar().isVisible())
                    window.quick_bars["context"].rootObject().trigger.emit(0)
                    self.assertTrue(window.tool_tabs.tabBar().isVisible())
                app.processEvents()
                if os.getenv("MUTARRIS_PREVIEW"):
                    if ui.USE_QT6:
                        from PySide6.QtTest import QTest
                        QTest.qWait(220)
                        window.tool_tabs.currentWidget().widget().grab().save("inspector.png")
                    window.grab().save(f"preview-{width}.png")
            if ui.USE_QT6:
                self.assertEqual(len(window.quick_bars), 7)
                for key, count in (("cleanup", 12), ("dialogue", 16)):
                    grid = window.quick_bars[key].rootObject()
                    tiles = [t for t in grid.childItems() if t.objectName().startswith(key)]
                    self.assertEqual(len(tiles), count)
                    for tile in tiles:
                        self.assertGreaterEqual(tile.x(), -0.1)
                        self.assertLessEqual(tile.x() + tile.width(), grid.width()+0.1)
                cleanup = window.quick_bars["cleanup"].rootObject()
                batch = window.btn_detect_all_pages
                original = batch.text()
                batch.setText("إيقاف")
                self.assertTrue(cleanup.property("stopping")[3])
                batch.setText(original)
                self.assertFalse(cleanup.property("stopping")[3])
                header.rootObject().trigger.emit(2)
                typography = window.quick_typography.rootObject()
                typography.change.emit(0, 1, 39)
                self.assertEqual(window.font_size_spin.value(), 39)
                window.quick_strokes.rootObject().change.emit(0, 1, 4)
                self.assertEqual(window.stroke_spin.value(), 4)
                for attr in ("quick_text_actions", "quick_watermark", "quick_adv_tools",
                             "quick_api_cfg", "quick_font_prof"):
                    self.assertTrue(getattr(window, attr).rootObject(), attr)
                window.quick_adv_tools.rootObject().change.emit(2, 0, 1)
                self.assertTrue(window.btn_adv_snap_guides.isChecked())
                window.quick_adv_tools.rootObject().change.emit(2, 0, 1)
                self.assertFalse(window.btn_adv_snap_guides.isChecked())
                ui.style_color_swatch(window.btn_stroke_color, ui.QColor("#ff5500"))
                app.processEvents()
                self.assertEqual(window.btn_stroke_color.property("swatchColor"), "#ff5500")
                window.quick_text_actions.rootObject().change.emit(0, 1, 1)
                self.assertIn("بالكشيدة", window.status_bar.currentMessage())
                metrics = window.quick_metrics.rootObject()
                metrics.adjust.emit(3, 12)
                self.assertEqual(window.rotation_spin.value(), 12)
                window.rotation_spin.blockSignals(True)
                window.rotation_spin.setValue(0)
                window.rotation_spin.blockSignals(False)
                self.assertEqual(metrics.property("numbers")[3], 0)
                app.processEvents()
                if os.getenv("MUTARRIS_PREVIEW"):
                    QTest.qWait(180)
                    window.tool_tabs.grab().save("typography.png")
                    window.tool_tabs.currentWidget().widget().grab().save("format-panel.png")
                tools = window.quick_bars["tools"].rootObject()
                from PySide6.QtTest import QTest
                more = next(tile for tile in tools.childItems() if tile.objectName() == "tools10")
                pos = more.mapToScene(more.boundingRect().center()).toPoint()
                QTest.mouseClick(window.quick_bars["tools"], ui.Qt.LeftButton, pos=pos)
                app.processEvents()
                self.assertTrue(window._canvas_toolbar_widget.isVisible())
                tools.trigger.emit(10)
                self.assertFalse(window._canvas_toolbar_widget.isVisible())
            with tempfile.TemporaryDirectory() as folder:
                page = str(Path(folder) / "001.png")
                source = ui.QImage(480, 640, ui.QImage.Format_ARGB32)
                source.fill(ui.QColor("white"))
                self.assertTrue(source.save(page))
                window.load_image_paths([page])
                app.processEvents()
                self.assertEqual(window.current_index, 0)
                self.assertIsNotNone(window.current_cv_img)
                if ui.USE_QT6:
                    import psd_exporter
                    for dialog in (ui.FindReplaceDialog(window), ui.ImageExportDialog(window, [page]),
                                   psd_exporter.PSDExportDialog(window),
                                   ui.advanced_tools.TeamPackDialog(window),
                                   ui.advanced_tools.ChapterHandoffDialog(window),
                                   ui.EditPresetDialog(parent=window),
                                   ui.WatermarkSettingsDialog({}, window.manga_fonts, window),
                                   ui.ManageFontsDialog(["Tajawal", "Bahij Nassim"], window),
                                   ui.ManagePresetsDialog(window.manga_presets, window.manga_fonts, parent=window),
                                   ui.advanced_tools.ToolbarCustomizerDialog(window._toolbar_config, parent=window),
                                   ui.ApiTranslationSettingsDialog(window),
                                   ui.MangaFolderExportDialog(window, folder, [])):
                        dialog.show()
                        app.processEvents()
                        self.assertTrue(dialog.quick_view.isVisible())
                        if isinstance(dialog, psd_exporter.PSDExportDialog):
                            form = dialog.quick_form
                            self.assertTrue(dialog.chk_editable_text.isChecked())
                            form.root.change.emit(3, False)
                            form.sync()
                            self.assertFalse(dialog.chk_editable_text.isChecked())
                            self.assertFalse(form.snapshot[4]["shown"])
                        if isinstance(dialog, ui.WatermarkSettingsDialog):
                            form = dialog.quick_form
                            form.root.change.emit(1, True)
                            form.sync()
                            self.assertFalse(form.snapshot[2]["shown"])
                            self.assertTrue(form.snapshot[15]["shown"])
                        if isinstance(dialog, ui.ImageExportDialog):
                            dialog.quick_form.root.change.emit(5, 2)
                            dialog.quick_form.sync()
                            self.assertTrue(dialog.quick_form.snapshot[6]["shown"])
                        if isinstance(dialog, ui.ManageFontsDialog):
                            dialog.quick_form.root.reorder.emit(1, 0, 1)
                            self.assertEqual(dialog.list_widget.item(1).data(ui.Qt.UserRole), "Tajawal")
                        if isinstance(dialog, ui.FindReplaceDialog):
                            dialog.quick_form.root.change.emit(0, "كتاب")
                            self.assertEqual(dialog.txt_find.text(), "كتاب")
                            self.assertTrue(dialog._create_search_regex("كتاب").search("كِتاب"))
                        if os.getenv("MUTARRIS_PREVIEW"):
                            if not isinstance(dialog, ui.ApiTranslationSettingsDialog):
                                dialog.grab().save(type(dialog).__name__+".png")
                        dialog.reject()
                    import ai_region_tools, help_guide, ui_theme
                    for dialog in (ui.advanced_tools.RawImageCleanDialog(window),
                                   ui.advanced_tools.SeriesGlossaryDialog(window),
                                   ui.advanced_tools.QuickProofreadDialog(window),
                                   help_guide.MutarrisHelpDialog(window),
                                   ui_theme.MutarrisFileDialog(window, start_dir=folder),
                                   ai_region_tools.AIRegionToolDialog(window, page, (0, 0, 480, 640), window.current_cv_img.copy())):
                        dialog.show()
                        app.processEvents()
                        self.assertTrue(dialog.quick_commands[0].rootObject())
                        dialog.reject()
                source.fill(ui.QColor("red"))
                window.bleach_masks[page] = source
                self.assertTrue(window.save_current_project(show_msg=False))
                saved, msg = ui.project_manager.load_chapter_project(folder, [page])
                self.assertTrue(saved, msg)
                self.assertIn(page, saved["bleach_masks"])
                import psd_exporter
                from pytoshop import core
                dialogue = {"text": "أهلاً بالعالم", "font_family": "Tajawal",
                            "center_x": 240, "center_y": 200, "width": 220}
                self.assertIsNotNone(psd_exporter.render_single_text_to_rgba(dialogue, 480, 640))
                ok, path = psd_exporter.export_page_to_psd(
                    page, texts_list=[dialogue], bleach_qimg=source,
                    output_psd_path=str(Path(folder) / "test.psd"))
                self.assertTrue(ok, path)
                with open(path, "rb") as stream:
                    doc = core.PsdFile.read(stream)
                    self.assertGreaterEqual(len(doc.layer_and_mask_info.layer_info.layer_records), 3)
                self.assertIn(b"TySh", Path(path).read_bytes())
                dialogue.update(stroke_width=2, stroke_color=ui.QColor("#123456"))
                for editable in (True, False):
                    dst = Path(folder) / f"layer-{editable}.psd"
                    ok, result = psd_exporter.export_page_to_psd(
                        page, texts_list=[dialogue], editable_text=editable, export_jsx=editable,
                        output_psd_path=str(dst))
                    self.assertTrue(ok, result)
                    data = dst.read_bytes()
                    self.assertEqual(b"8BIMTySh" in data, editable)
                    self.assertEqual(b"8BIMlfx2" in data, editable)
                    self.assertEqual(dst.with_name(dst.stem + "_texts.jsx").exists(), editable)
                    if editable:
                        self.assertIn(dialogue["text"].encode("utf-16-be"), data)
                window._session_timer.stop()
            window.hide()
