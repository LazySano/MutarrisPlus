"""Launch the Qt Quick edition with the existing editing engine."""
import os
import sys
import qt_runtime


def smoke_test():
    """Exercise the packaged Qt plugins without opening or saving a user session."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from cleaner import QApplication, MutarrisApp, Qt, apply_app_theme
    import wordninja
    import updater
    import psd_exporter
    from quick_forms import Form
    app = QApplication([])
    app.setProperty("packagingTest", True)
    app.setLayoutDirection(Qt.RightToLeft)
    apply_app_theme(app)
    window = MutarrisApp()
    window.show()
    app.processEvents()
    dialog = updater.UpdateDialog({"tag": "v0.0.0", "version": "0.0.0"}, window)
    dialog.show()
    app.processEvents()
    if len(window.quick_bars) < 7 or dialog.quick_view.grabFramebuffer().isNull():
        raise RuntimeError("Qt Quick components failed to render")
    dialog.hide()
    window.hide()


if __name__ == "__main__":
    qt_runtime.USE_QT6 = True
    if "--smoke-test" in sys.argv:
        smoke_test()
    else:
        from cleaner import main
        main()
