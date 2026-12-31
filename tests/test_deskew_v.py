from pathlib import Path
import unittest

from PIL import Image, ImageDraw

from deskew_v import correct


class DeskewTests(unittest.TestCase):
    def test_public_exam_crops(self):
        fixtures = Path(__file__).resolve().parents[4] / "outputs" / "DragonU"
        for filename in ("math-source.png", "photo-check.jpg"):
            path = fixtures / filename
            with self.subTest(filename=filename):
                if not path.is_file():
                    self.skipTest("Local public exam fixture is unavailable")
                with Image.open(path) as original:
                    page = original.convert("RGB")
                self.assertEqual(correct(page), (page, 0.0))
                for roll in (2.5, -4, 8, -9):
                    tilted = page.rotate(roll, Image.Resampling.BICUBIC,
                                         expand=True, fillcolor="white")
                    result, angle = correct(tilted)
                    self.assertAlmostEqual(angle, -roll, delta=.45)
                    self.assertGreaterEqual(result.width, tilted.width)
                    self.assertGreaterEqual(result.height, tilted.height)

    def test_uncertain_diagram_does_not_rotate(self):
        page = Image.new("RGB", (360, 170), "white")
        draw = ImageDraw.Draw(page)
        draw.line([(20, 130), (160, 40), (310, 129)], fill="black", width=4)
        draw.ellipse((110, 55, 170, 115), outline="black", width=3)
        result, angle = correct(page)
        self.assertIs(result, page)
        self.assertEqual(angle, 0.0)
