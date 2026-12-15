import unittest
from unittest.mock import Mock, call, patch

import sys
from pathlib import Path

# Source checkout: the shared backend and sibling modules sit next to this repository.
sys.path[:0] = [str(p) for p in Path(__file__).resolve().parents[2:3]]

from com_port_mapper.com_port_mapper import probe


class SquidProbeTests(unittest.TestCase):
    def probe_replies(self, replies):
        transport = Mock(is_open=True)
        transport.close.side_effect = lambda: setattr(transport, "is_open", False)
        transport.write.side_effect = len
        data = iter(replies)
        transport.read.side_effect = lambda size: bytes([next(data)])
        with patch("serial.Serial", return_value=transport):
            match = probe._probe_squid("COM10")
        transport.close.assert_called_once()
        self.assertEqual(transport.write.call_args_list, [
            call(b"\rALC\r"), call(b"\rALD\r"), call(b"\rXSC\r"), call(b"\rXSD\r"),
        ])
        return match

    def test_mapper_reports_both_numeric_replies(self):
        result = self.probe_replies(b"\r-15\r+1.234e-2\r")
        self.assertEqual(result.device, "SQUID magnetometer")
        self.assertEqual(result.raw_response, "XSC -> -15 | XSD -> +1.234e-2")

    def test_mapper_rejects_non_finite_data(self):
        self.assertIsNone(self.probe_replies(b"1\r1e999\r"))
