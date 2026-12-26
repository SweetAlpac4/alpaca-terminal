"""Exercise the headless opacity check without opening a display."""
import unittest
from unittest.mock import Mock, patch

import native


def solid(rgb):
    return bytes.fromhex(rgb) * (1280 * 800)


class OpacityTest(unittest.TestCase):
    def setUp(self):
        self.proc = Mock()
        self.proc.poll.return_value = None

    def test_white_desktop_before_terminal(self):
        with patch.object(native, "frame", side_effect=[solid("ffffff"), solid("808080")]):
            self.assertEqual(native.opacity_sample(self.proc), "808080")

    def test_first_nonwhite_frame_must_pass(self):
        for rgb in ("777777", "888888", "80817f", "000000"):
            with self.subTest(rgb=rgb), patch.object(native, "frame", return_value=solid(rgb)) as capture:
                with self.assertRaisesRegex(RuntimeError, "opacity " + rgb):
                    native.opacity_sample(self.proc)
                capture.assert_called_once()

    def test_white_desktop_times_out(self):
        with patch.object(native, "frame", return_value=solid("ffffff")), \
                patch.object(native.time, "monotonic", side_effect=[0, 1, 11]):
            with self.assertRaisesRegex(RuntimeError, "waiting for non-white center"):
                native.opacity_sample(self.proc)

    def test_exit_stops_capture(self):
        self.proc.poll.return_value = 1
        with patch.object(native, "frame") as capture:
            with self.assertRaisesRegex(RuntimeError, "exit=1"):
                native.opacity_sample(self.proc)
            capture.assert_not_called()


if __name__ == "__main__":
    unittest.main()
