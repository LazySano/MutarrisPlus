import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
import onnxruntime  # Load the Windows runtime before importing Qt, as in cleaner.py.
import updater as updates
from qt_runtime import USE_QT6


class ReleaseTests(unittest.TestCase):
    def test_stable_release_and_notes(self):
        notes = Path("RELEASE.md").read_text(encoding="utf-8")
        channel = "Windows" if os.name == "nt" else "macOS" if sys.platform == "darwin" else "Linux"
        assets = [{"name": f"Mutarris-{channel}{suffix}.zip", "browser_download_url":
                   "https://github.com/LazySano/MutarrisPlus/releases/download/v1.2.0/test.zip",
                   "size": 1048576} for suffix in ("", "-update")]
        releases = [{"tag_name": "v9.1.0", "draft": True},
                    {"tag_name": "v8.0.0", "prerelease": True},
                    {"tag_name": "models-v1"}, {"tag_name": "v2.0.0-rc1"},
                    {"tag_name": "v1.2.0", "assets": assets, "body": notes}]
        with patch("urllib.request.urlopen", return_value=io.BytesIO(json.dumps(releases).encode())) as request:
            info = updates.fetch_latest_release()
            self.assertIn("/repos/LazySano/MutarrisPlus/", request.call_args.args[0].full_url)
        self.assertEqual(info["notes"], notes.strip())
        self.assertEqual(info["version"], "1.2.0")
        self.assertTrue(info["is_patch"])
        self.assertTrue(updates.is_newer_version("v1.10.0", "1.9.9"))
        self.assertFalse(updates.is_newer_version("v1.2.0", "1.2"))
        self.assertEqual(updates.parse_version("v2.0.0-rc1"), (0,))
        if USE_QT6:
            app = updates.QApplication.instance() or updates.QApplication([])
            from ui_theme import apply_app_theme
            apply_app_theme(app)
            from PySide6.QtGui import QFontDatabase
            QFontDatabase.addApplicationFont("ui_fonts/Symbols.ttf")
            dlg = updates.UpdateDialog(info)
            dlg.show()
            app.processEvents()
            self.assertEqual(dlg.surface.property("notes"), notes.strip())
            if os.getenv("MUTARRIS_PREVIEW"):
                dlg.grab().save("release-preview.png")
            dlg._on_download_progress(4, 10, "جاري التنزيل")
            self.assertAlmostEqual(dlg.surface.property("fraction"), 0.4)
            dlg._on_update_failed("تعذر الاتصال")
            self.assertTrue(dlg.surface.property("failure"))
            with patch.object(updates, "save_skipped_version") as skip:
                dlg.surface.skip.emit()
                skip.assert_called_once_with("v1.2.0")

    def test_package_integrity(self):
        buf = io.BytesIO()
        exe = "Mutarris.exe" if os.name == "nt" else "Mutarris"
        with zipfile.ZipFile(buf, "w") as archive:
            archive.writestr("Mutarris/" + exe, b"test fixture")
            archive.writestr("Mutarris/version.txt", "1.2.0")
        raw = buf.getvalue()
        for valid in (True, False):
            worker = updates.UpdateDownloadWorker("https://example.org/test.zip", len(raw))
            worker.version = "1.2.0"
            worker.digest = "sha256:" + hashlib.sha256(raw if valid else b"broken").hexdigest()
            ready, failures = [], []
            worker.download_ready.connect(lambda stage, root: ready.append((stage, root)))
            worker.download_failed.connect(failures.append)
            response = io.BytesIO(raw)
            response.headers = {"Content-Length": str(len(raw))}
            with patch("urllib.request.urlopen", return_value=response):
                worker.run()
            if valid:
                self.assertTrue(ready, failures)
                self.assertTrue(Path(ready[0][0], exe).is_file())
                shutil.rmtree(ready[0][1])
            else:
                self.assertFalse(ready)
                self.assertIn("بصمة", failures[0])

    def test_mac_bundle(self):
        assets = [{"name": f"Mutarris-macOS{suffix}.zip", "browser_download_url": "https://example.org/package"}
                  for suffix in ("", "-update")]
        self.assertTrue(updates.select_platform_asset(assets, False, True)[3])
        self.assertFalse(updates.select_platform_asset(assets[:1], False, True)[3])
        self.assertFalse(updates.select_platform_asset(assets, False, False)[0])
        with tempfile.TemporaryDirectory() as temp, patch.object(sys, "platform", "darwin"):
            app = Path(temp) / "Mutarris.app"
            mac = app / "Contents" / "MacOS"
            mac.mkdir(parents=True)
            (mac/"Mutarris").touch()
            with patch.object(os, "name", "posix"):
                self.assertEqual(updates._locate_stage_root(temp), str(app))
            self.assertEqual(updates.stage_version_file(str(app)), str(mac / "version.txt"))

    @unittest.skipUnless(os.name == "nt", "Windows installer")
    def test_background_copy(self):
        import subprocess
        with tempfile.TemporaryDirectory() as tmp:
            app = Path(tmp) / "old"
            stage = Path(tmp) / "download" / "Mutarris"
            for folder in (app, stage):
                (folder / "models").mkdir(parents=True)
            (app / "models" / "existing").write_bytes(b"keep")
            (stage / "models" / "new").write_bytes(b"add")
            (stage / "version.txt").write_text("1.2.0")
            with patch.object(sys, "frozen", True, create=True), patch.object(
                sys, "executable", str(app / "Mutarris.exe")
            ), patch.object(tempfile, "gettempdir", return_value=tmp), patch.object(
                updates, "QApplication"
            ), patch.object(subprocess, "Popen") as launch:
                ok, msg = updates.apply_update_and_restart(str(stage), str(stage.parent))
                self.assertTrue(ok, msg)
                args = launch.call_args.args[0]
            script = Path(args[-1])
            body = script.read_text(encoding="utf-8-sig").split("Start-Process -FilePath")[0]
            body = body.replace(f"$ParentPid = {os.getpid()}", "$ParentPid = 2147483647")
            script.write_text(body, encoding="utf-8-sig")
            subprocess.run(args, **launch.call_args.kwargs, timeout=20, check=True)
            self.assertEqual((app / "version.txt").read_text(), "1.2.0")
            self.assertEqual((app / "models" / "existing").read_bytes(), b"keep")
            self.assertEqual((app / "models" / "new").read_bytes(), b"add")

    def test_workflow(self):
        import yaml
        flow = yaml.safe_load(Path(".github/workflows/release.yml").read_text(encoding="utf-8"))
        self.assertCountEqual(flow["jobs"]["publish-macos"]["needs"], ["publish-release", "build-macos"])
        for platform in ("windows", "linux"):
            self.assertIn("build-" + platform, flow["jobs"]["publish-release"]["needs"])
        self.assertEqual(flow["jobs"]["publish-release"]["steps"][-1]["with"]["body_path"], "RELEASE.md")
