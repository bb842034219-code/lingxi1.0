from __future__ import annotations

from PIL import Image
from PySide6.QtCore import Qt, QRect, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QWidget, QApplication


def grab_virtual_desktop() -> tuple[Image.Image, tuple[int, int, int, int]]:
    try:
        import mss
    except ImportError as exc:
        raise RuntimeError("缺少截图组件 mss，请先运行 install.bat。") from exc
    with mss.mss() as sct:
        monitor = sct.monitors[0]  # virtual desktop: all attached displays
        shot = sct.grab(monitor)
        image = Image.frombytes("RGB", shot.size, shot.rgb)
        geometry = (monitor["left"], monitor["top"], monitor["width"], monitor["height"])
        return image, geometry


class SelectionOverlay(QWidget):
    captured = Signal(object)
    cancelled = Signal()

    def __init__(self, image: Image.Image, geometry: tuple[int, int, int, int]):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setMouseTracking(True)
        self._image = image
        self._pixmap = QPixmap.fromImage(QImage(image.tobytes("raw", "RGB"), image.width, image.height,
                                                image.width * 3, QImage.Format.Format_RGB888).copy())
        self._origin = None
        self._current = None
        self._geometry = geometry
        self.setGeometry(*geometry)
        self.show()
        self.raise_()
        self.activateWindow()
        self.setFocus()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.drawPixmap(self.rect(), self._pixmap)
        painter.fillRect(self.rect(), QColor(5, 12, 24, 95))
        if self._origin is not None and self._current is not None:
            rect = QRect(self._origin, self._current).normalized()
            painter.drawPixmap(rect, self._pixmap, rect)
            painter.setPen(QPen(QColor("#37C6A4"), 2))
            painter.drawRect(rect)
            painter.setPen(QColor("#FFFFFF"))
            painter.fillRect(rect.left(), max(0, rect.top() - 26), 170, 22, QColor(18, 32, 49, 225))
            painter.drawText(rect.left() + 8, max(15, rect.top() - 10),
                             f"{rect.width()} × {rect.height()}   松开鼠标识别")
        painter.setPen(QColor("#FFFFFF"))
        painter.drawText(24, 38, "拖动鼠标框选识别区域  ·  Esc 取消")

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._origin = event.position().toPoint()
            self._current = self._origin
            self.update()

    def mouseMoveEvent(self, event):
        if self._origin is not None:
            self._current = event.position().toPoint()
            self.update()

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton or self._origin is None:
            return
        self._current = event.position().toPoint()
        rect = QRect(self._origin, self._current).normalized().intersected(self.rect())
        if rect.width() < 8 or rect.height() < 8:
            self.close()
            self.cancelled.emit()
            return
        cropped = self._image.crop((rect.left(), rect.top(), rect.right() + 1, rect.bottom() + 1))
        self.close()
        self.captured.emit(cropped)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.close()
            self.cancelled.emit()
        else:
            super().keyPressEvent(event)
