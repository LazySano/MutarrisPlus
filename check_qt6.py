"""Run the workspace tests in a dedicated PySide6 process."""
import sys
import unittest
import qt_runtime

if __name__ == "__main__":
    qt_runtime.USE_QT6 = True
    suite = unittest.defaultTestLoader.discover("tests")
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
