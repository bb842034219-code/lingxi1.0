from __future__ import annotations

from PySide6.QtCore import QThread, Signal
from PIL import Image

from .ocr_engine import OfflineOCREngine, lines_to_text
from .providers import OpenAICompatibleVisionProvider, LibreTranslateProvider


class OfflineOCRWorker(QThread):
    completed = Signal(object, str)
    failed = Signal(str)

    def __init__(self, image: Image.Image):
        super().__init__()
        self.image = image.copy()

    def run(self):
        try:
            engine = OfflineOCREngine()
            lines = engine.recognize(self.image)
            self.completed.emit(lines, lines_to_text(lines))
        except Exception as exc:
            self.failed.emit(str(exc))


class OnlineOCRWorker(QThread):
    completed = Signal(str)
    failed = Signal(str)

    def __init__(self, image: Image.Image, config: dict):
        super().__init__()
        self.image = image.copy()
        self.config = config

    def run(self):
        try:
            cfg = self.config.get("online_ocr", {})
            provider = OpenAICompatibleVisionProvider(cfg.get("endpoint", ""), cfg.get("api_key", ""), cfg.get("model", ""))
            self.completed.emit(provider.recognize(self.image))
        except Exception as exc:
            self.failed.emit(str(exc))


class FormulaWorker(QThread):
    completed = Signal(str)
    failed = Signal(str)

    def __init__(self, image: Image.Image, config: dict):
        super().__init__()
        self.image = image.copy()
        self.config = config

    def run(self):
        try:
            cfg = self.config.get("online_ocr", {})
            provider = OpenAICompatibleVisionProvider(cfg.get("endpoint", ""), cfg.get("api_key", ""), cfg.get("model", ""))
            self.completed.emit(provider.recognize_formula(self.image))
        except Exception as exc:
            self.failed.emit(str(exc))


class TranslationWorker(QThread):
    completed = Signal(str)
    failed = Signal(str)

    def __init__(self, text: str, config: dict):
        super().__init__()
        self.text = text
        self.config = config

    def run(self):
        try:
            cfg = self.config.get("translation", {})
            provider = LibreTranslateProvider(cfg.get("endpoint", ""), cfg.get("api_key", ""))
            result = provider.translate(self.text, cfg.get("source", "auto"), cfg.get("target", "zh"))
            self.completed.emit(result)
        except Exception as exc:
            self.failed.emit(str(exc))
