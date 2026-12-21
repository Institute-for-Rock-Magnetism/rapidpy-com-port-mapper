"""The USB-234 card reports the board and its wiring without opening it."""
import os
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# Source checkout: the shared backend and sibling modules sit next to this repository.
sys.path[:0] = [str(p) for p in Path(__file__).resolve().parents[2:3]]

from PySide6 import QtWidgets

from com_port_mapper.com_port_mapper import app as mapper
from rapidpy_common import mcc_daq


class ListUsb234Tests(unittest.TestCase):
    def test_lists_only_usb234_and_never_registers(self):
        ul = Mock(spec=["get_daq_device_inventory", "get_board_number", "create_daq_device", "ULError"])
        ul.ULError = type("ULError", (Exception,), {})
        ul.get_daq_device_inventory.return_value = [
            SimpleNamespace(product_name="USB-1208FS", unique_id="1"),
            SimpleNamespace(product_name="USB-234", unique_id="28BCBAA"),
        ]
        ul.get_board_number.return_value = -1
        self.assertEqual(mcc_daq.list_usb234(ul=ul, interface="usb"), [("28BCBAA", -1)])
        ul.create_daq_device.assert_not_called()
        ul.get_daq_device_inventory.side_effect = ul.ULError("bad")
        with self.assertRaises(mcc_daq.MccError):
            mcc_daq.list_usb234(ul=ul, interface="usb")


class Usb234CardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def setUp(self):
        path = Path(self.enterContext(TemporaryDirectory())) / "layout.json"
        self.enterContext(patch.object(mapper, "LAYOUT_PATH", path))
        self.window = mapper.MainWindow()
        self.window._startup_sweep.stop()
        self.addCleanup(self.window.close)

    def check(self, **result):
        with patch.object(mapper, "list_usb234", **result):
            self.window._check_usb234_btn.click()
        label = self.window.usb234_status_label
        return label.text(), label.property("status")

    def test_status_for_each_outcome(self):
        text, level = self.check(return_value=[("28BCBAA", -1)])
        self.assertIn("28BCBAA", text)
        self.assertIn("RAPID assigns one", text)
        self.assertEqual(level, "ready")
        self.assertIn("InstaCal board 0", self.check(return_value=[("28BCBAA", 0)])[0])
        self.assertEqual(self.check(return_value=[])[1], "error")
        self.assertEqual(self.check(return_value=[("A", 0), ("B", 1)])[1], "warning")
        text, level = self.check(side_effect=mcc_daq.MccError("Install MCC InstaCal."))
        self.assertEqual((text, level), ("Install MCC InstaCal.", "unavailable"))

    def test_map_shows_every_output_with_its_pin_and_role(self):
        shown = [label.text() for label in self.window.usb234_map.findChildren(QtWidgets.QLabel)]
        rows = [tuple(shown[i:i + 3]) for i in range(3, len(shown), 3)]
        self.assertEqual(rows, [
            *((f"DIO{c}", str(p), r) for c, p, r in mcc_daq.USB234_DIGITAL_OUTPUTS),
            *((f"AOUT{c}", str(p), r) for c, p, r in mcc_daq.USB234_ANALOG_OUTPUTS),
        ])

    def test_each_sweep_also_checks_the_board(self):
        with patch.object(mapper, "list_usb234", return_value=[("28BCBAA", -1)]), \
                patch.object(self.window, "_start_worker"), \
                patch.object(self.window, "_can_probe", return_value=True):
            self.window.start_sweep()
        self.assertIn("28BCBAA", self.window.usb234_status_label.text())


if __name__ == "__main__":
    unittest.main()
