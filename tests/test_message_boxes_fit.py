"""The panels' message boxes always show their whole text. No port is opened."""
import os
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# Source checkout: the shared backend and sibling modules sit next to this repository.
sys.path[:0] = [str(p) for p in Path(__file__).resolve().parents[2:3]]

from PySide6 import QtCore, QtWidgets

from com_port_mapper.com_port_mapper import app as mapper
from rapidpy_common.glass import apply_glassmorphism_theme

LONG_DRIVER = Path(
    r"C:\Users\DOOMSDAY\AppData\Local\Programs\RapidPy\versions\20261221204007954-44326705\_internal\gm0.dll"
)


class MessageBoxesFitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        apply_glassmorphism_theme(cls.qt)

    def setUp(self):
        for patcher in (
            patch.object(mapper.MainWindow, "start_sweep", lambda self: None),
            patch.object(mapper, "find_gm0_dll", lambda: LONG_DRIVER),
            patch.object(mapper, "LAYOUT_PATH", Path(self.enterContext(TemporaryDirectory())) / "layout.json"),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.window = mapper.MainWindow()
        self.window._startup_sweep.stop()
        self.addCleanup(self.window.close)
        self.window.show()

    def settle(self):
        for _ in range(5):
            self.qt.processEvents()

    def assert_boxes_fit(self, where):
        self.settle()
        labels = [x for x in self.window.panels.findChildren(mapper.MessageLabel) if x.isVisible()]
        self.assertGreaterEqual(len(labels), 5)
        flags = int(QtCore.Qt.TextFlag.TextWordWrap.value)
        for label in labels:
            text = QtWidgets.QLabel.text(label)  # as drawn, with its wrap points
            area = label.contentsRect()
            needed = label.fontMetrics().boundingRect(
                QtCore.QRect(0, 0, area.width(), 100000), flags, text)
            with self.subTest(where=where, text=text[:40]):
                self.assertGreaterEqual(label.height(), label.heightForWidth(label.width()))
                self.assertLessEqual(needed.width(), area.width(), "text runs past the right edge")
                self.assertLessEqual(needed.height(), area.height(), "text runs past the bottom edge")

    def test_boxes_fit_at_every_window_size(self):
        for size in ((960, 620), (1280, 800), (1900, 1000), (960, 620)):
            self.window.resize(*size)
            self.assert_boxes_fit(size)

    def test_boxes_follow_text_that_grows_and_shrinks(self):
        self.window.resize(960, 620)
        self.settle()
        short = self.window.capability_label.height()
        self.window.enhanced_only.setChecked(True)
        self.window._update_probe_capabilities()
        self.assert_boxes_fit("PCI-only")
        self.assertGreater(self.window.capability_label.height(), short)
        self.assertNotIn("\u200b", self.window.capability_label.text())
        self.window.enhanced_only.setChecked(False)
        self.window._update_probe_capabilities()
        self.assert_boxes_fit("all adapters")
        self.assertEqual(self.window.capability_label.height(), short)


if __name__ == "__main__":
    unittest.main()
