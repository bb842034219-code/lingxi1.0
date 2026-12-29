from __future__ import annotations

from PIL import Image, ImageEnhance, ImageFilter, ImageOps
import numpy as np
import cv2


def apply_preset(image: Image.Image, preset: str) -> Image.Image:
    """Apply a non-destructive single-step image enhancement preset."""
    rgb = image.convert("RGB")
    if preset == "原图":
        return rgb.copy()
    if preset == "灰度":
        return ImageOps.grayscale(rgb).convert("RGB")
    if preset == "黑白增强":
        gray = cv2.cvtColor(np.array(rgb), cv2.COLOR_RGB2GRAY)
        gray = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(gray)
        _, out = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        return Image.fromarray(out).convert("RGB")
    if preset == "降噪":
        arr = cv2.cvtColor(np.array(rgb), cv2.COLOR_RGB2BGR)
        out = cv2.fastNlMeansDenoisingColored(arr, None, 7, 7, 7, 21)
        return Image.fromarray(cv2.cvtColor(out, cv2.COLOR_BGR2RGB))
    if preset == "锐化":
        return ImageEnhance.Sharpness(rgb).enhance(2.0).filter(ImageFilter.UnsharpMask(radius=1.5, percent=150, threshold=3))
    if preset == "提高对比度":
        return ImageEnhance.Contrast(ImageEnhance.Brightness(rgb).enhance(1.08)).enhance(1.45)
    if preset == "顺时针旋转90°":
        return rgb.rotate(-90, expand=True)
    if preset == "逆时针旋转90°":
        return rgb.rotate(90, expand=True)
    raise ValueError(f"未知预处理方式：{preset}")


def auto_deskew(image: Image.Image) -> Image.Image:
    """Estimate and correct small document skew using foreground pixels."""
    gray = cv2.cvtColor(np.array(image.convert("RGB")), cv2.COLOR_RGB2GRAY)
    _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    coords = np.column_stack(np.where(binary > 0))
    if len(coords) < 30:
        return image.copy()
    angle = cv2.minAreaRect(coords)[-1]
    if angle < -45:
        angle = -(90 + angle)
    else:
        angle = -angle
    if abs(angle) > 12:
        return image.copy()
    h, w = gray.shape
    matrix = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    corrected = cv2.warpAffine(np.array(image.convert("RGB")), matrix, (w, h),
                               flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    return Image.fromarray(corrected)
