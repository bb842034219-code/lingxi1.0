from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import cv2
from PIL import Image


@dataclass
class OCRLine:
    text: str
    box: list[list[float]]
    score: float

    @property
    def x(self) -> float:
        return min(point[0] for point in self.box)

    @property
    def y(self) -> float:
        return min(point[1] for point in self.box)

    @property
    def height(self) -> float:
        return max(point[1] for point in self.box) - min(point[1] for point in self.box)


class OfflineOCREngine:
    """RapidOCR/ONNX Runtime based offline recognizer."""

    def __init__(self) -> None:
        self._engine: Any = None

    def _load(self) -> None:
        if self._engine is None:
            try:
                from rapidocr import RapidOCR
            except ImportError as exc:
                raise RuntimeError(
                    "未安装离线 OCR 引擎。请先运行项目目录中的 install.bat。"
                ) from exc
            self._engine = RapidOCR()

    def recognize(self, image: Image.Image) -> list[OCRLine]:
        self._load()
        pil_image = image.convert("RGB")
        try:
            result = self._engine(pil_image)
        except Exception as exc:
            raise RuntimeError(f"离线 OCR 识别失败：{exc}") from exc
        lines: list[OCRLine] = []
        if result is None:
            return lines
        # RapidOCR >= 3.10 returns a RapidOCROutput dataclass with boxes/txts/scores.
        boxes = getattr(result, "boxes", None)
        texts = getattr(result, "txts", None)
        scores = getattr(result, "scores", None)
        if boxes is not None and texts is not None and scores is not None:
            for box, text, score in zip(boxes, texts, scores):
                try:
                    points = [[float(p[0]), float(p[1])] for p in box]
                    if str(text).strip():
                        lines.append(OCRLine(text=str(text).strip(), box=points, score=float(score)))
                except (TypeError, ValueError, IndexError):
                    continue
        else:
            # Compatibility path for older RapidOCR return values.
            legacy_items = result[0] if isinstance(result, tuple) else result
            for item in legacy_items or []:
                try:
                    box, text, score = item[0], str(item[1]), float(item[2])
                    points = [[float(p[0]), float(p[1])] for p in box]
                    if text.strip():
                        lines.append(OCRLine(text=text.strip(), box=points, score=score))
                except (TypeError, ValueError, IndexError):
                    continue
        lines.sort(key=lambda line: (round(line.y / 8), line.x))
        return lines


def lines_to_text(lines: list[OCRLine]) -> str:
    """Reconstruct reading order using a conservative line grouping heuristic."""
    if not lines:
        return ""
    sorted_lines = sorted(lines, key=lambda line: (line.y, line.x))
    groups: list[list[OCRLine]] = []
    for line in sorted_lines:
        center = line.y + max(line.height, 1) / 2
        placed = False
        for group in groups:
            group_center = sum(item.y + max(item.height, 1) / 2 for item in group) / len(group)
            typical_height = max(8.0, sum(max(item.height, 1) for item in group) / len(group))
            if abs(center - group_center) <= typical_height * 0.65:
                group.append(line)
                placed = True
                break
        if not placed:
            groups.append([line])
    groups.sort(key=lambda group: min(line.y for line in group))
    return "\n".join("  ".join(item.text for item in sorted(group, key=lambda item: item.x)) for group in groups)


def extract_table(lines: list[OCRLine]) -> list[list[str]]:
    """Approximate table rows/columns from OCR bounding boxes; best-effort, not structural AI."""
    if not lines:
        return []
    sorted_lines = sorted(lines, key=lambda line: (line.y, line.x))
    median_h = sorted(max(line.height, 1) for line in sorted_lines)[len(sorted_lines) // 2]
    rows: list[list[OCRLine]] = []
    for line in sorted_lines:
        cy = line.y + line.height / 2
        if rows:
            last_y = sum(item.y + item.height / 2 for item in rows[-1]) / len(rows[-1])
            if abs(cy - last_y) <= max(9, median_h * 0.75):
                rows[-1].append(line)
                continue
        rows.append([line])
    return [[line.text for line in sorted(row, key=lambda item: item.x)] for row in rows]
