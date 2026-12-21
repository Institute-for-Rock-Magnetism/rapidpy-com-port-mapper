"""Panels can be moved and resized, and the arrangement is remembered."""
import json
import os
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# Source checkout: the shared backend and sibling modules sit next to this repository.
sys.path[:0] = [str(p) for p in Path(__file__).resolve().parents[2:3]]

from PySide6 import QtWidgets

from com_port_mapper.com_port_mapper import app as mapper
from rapidpy_common.tiling import leaves

KEYS = ["adwin", "console", "inspector", "ports", "sweep", "usb234"]


class MovablePanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory())) / "layout.json"
        self.enterContext(patch.object(mapper, "LAYOUT_PATH", self.path))
        self.enterContext(patch.object(mapper.MainWindow, "start_sweep", lambda self: None))

    def open(self):
        window = mapper.MainWindow()
        window._startup_sweep.stop()
        self.addCleanup(window.close)
        window.resize(1280, 800)
        window.show()
        self.settle()
        return window

    def settle(self):
        for _ in range(5):
            self.qt.processEvents()

    def order(self, window):
        return leaves(window.panels.tree())

    def test_starts_with_every_panel_visible_and_none_closable(self):
        window = self.open()
        self.assertEqual(sorted(self.order(window)), KEYS)
        for key in KEYS:
            frame = window.panels.frame(key)
            self.assertTrue(frame.isVisible(), key)
            self.assertFalse(frame.close_button.isVisible(), key)

    def test_moved_and_resized_panels_come_back_after_reopening(self):
        window = self.open()
        window.panels.dock("usb234", "ports", "right")
        self.settle()
        splitter = window.panels.frame("sweep").parentWidget()
        while splitter.orientation() != mapper.QtCore.Qt.Orientation.Horizontal:
            splitter = splitter.parentWidget()
        splitter.setSizes([500, 700])
        splitter.splitterMoved.emit(500, 1)
        moved, width = self.order(window), window.panels.frame("sweep").width()
        window.close()

        again = self.open()
        self.assertEqual(self.order(again), moved)
        self.assertAlmostEqual(again.panels.frame("sweep").width(), width, delta=4)

        again.reset_layout_btn.click()
        self.settle()
        self.assertNotEqual(self.order(again), moved)
        again.close()
        self.assertEqual(self.order(self.open()), ["sweep", "usb234", "ports", "inspector", "adwin", "console"])

    def test_damaged_or_incomplete_layout_falls_back_to_the_default(self):
        for saved in ("not json", "[]", '{"layout": 3}', json.dumps({"layout": {"panels": {"leaf": "ports"}}}),
                      json.dumps({"layout": {"panels": {"split": "h", "children": 5}}}),
                      json.dumps({"layout": {"panels": {"split": "h", "children": [{"leaf": k} for k in KEYS + ["ports"]]}}})):
            with self.subTest(saved=saved[:40]):
                self.path.write_text(saved, encoding="utf-8")
                window = self.open()
                self.assertEqual(sorted(self.order(window)), KEYS)
                window.close()


if __name__ == "__main__":
    unittest.main()
