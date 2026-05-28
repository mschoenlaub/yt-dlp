#!/usr/bin/env python3

# Allow direct execution
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


from test.helper import FakeYDL, is_download_test
from yt_dlp.extractor import ZoomIE
from yt_dlp.utils import ExtractorError


@is_download_test
class TestZoom(unittest.TestCase):
    def test_play_forbidden_surfaces_zoom_message(self):
        dl = FakeYDL()
        ie = ZoomIE(dl)
        with self.assertRaisesRegex(ExtractorError, r'This recording has expired'):
            ie.extract(
                'https://ffgolf.zoom.us/rec/play/qhEhXbrxq1Zoucx8CMtHzq1Z_2YZRPVCqWK'
                '_K-2FkEGRsSLDeOX8Tu4P6jtjZcRry8QhIbvKZdtr4UNo.QcPn2debFskI9whJ')


if __name__ == '__main__':
    unittest.main()
