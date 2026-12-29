import unittest
from types import SimpleNamespace
import numpy as np
from PIL import Image

from lingxi.preprocess import apply_preset, auto_deskew
from lingxi.ocr_engine import OCRLine, OfflineOCREngine, lines_to_text, extract_table


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.image = Image.new("RGB", (320, 120), "white")

    def test_preprocess_presets_keep_valid_images(self):
        presets = ["原图", "灰度", "黑白增强", "降噪", "锐化", "提高对比度", "顺时针旋转90°", "逆时针旋转90°"]
        for preset in presets:
            with self.subTest(preset=preset):
                result = apply_preset(self.image, preset)
                self.assertIsInstance(result, Image.Image)
                self.assertGreater(result.width, 0)
                self.assertGreater(result.height, 0)

    def test_auto_deskew_handles_blank_image(self):
        result = auto_deskew(self.image)
        self.assertEqual(result.size, self.image.size)

    def test_rapidocr_dataclass_output_adapter(self):
        engine = OfflineOCREngine()
        engine._engine = lambda image: SimpleNamespace(
            boxes=np.array([[[10, 10], [60, 10], [60, 30], [10, 30]]], dtype=float),
            txts=("灵犀 OCR",),
            scores=(0.98,),
        )
        lines = engine.recognize(self.image)
        self.assertEqual(len(lines), 1)
        self.assertEqual(lines[0].text, "灵犀 OCR")
        self.assertAlmostEqual(lines[0].score, 0.98)

    def test_reading_order_and_table_rows(self):
        lines = [
            OCRLine("姓名", [[10, 10], [60, 10], [60, 30], [10, 30]], .99),
            OCRLine("年龄", [[120, 10], [160, 10], [160, 30], [120, 30]], .99),
            OCRLine("小明", [[10, 45], [60, 45], [60, 65], [10, 65]], .99),
            OCRLine("18", [[120, 45], [140, 45], [140, 65], [120, 65]], .99),
        ]
        self.assertEqual(lines_to_text(lines), "姓名  年龄\n小明  18")
        self.assertEqual(extract_table(lines), [["姓名", "年龄"], ["小明", "18"]])


if __name__ == "__main__":
    unittest.main()
