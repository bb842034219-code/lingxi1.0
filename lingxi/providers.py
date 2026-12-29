from __future__ import annotations

import base64
import json
import urllib.error
import urllib.request
from io import BytesIO
from typing import Any

from PIL import Image


def _post_json(url: str, payload: dict[str, Any], headers: dict[str, str] | None = None, timeout: int = 45) -> dict[str, Any]:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", **(headers or {})}, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:800]
        raise RuntimeError(f"在线服务返回 HTTP {exc.code}：{detail}") from exc
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"在线服务连接失败：{exc}") from exc


def _image_data_url(image: Image.Image) -> str:
    buffer = BytesIO()
    image.convert("RGB").save(buffer, format="JPEG", quality=90)
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f"data:image/jpeg;base64,{encoded}"


class OpenAICompatibleVisionProvider:
    """Works with OpenAI-compatible chat-completions vision endpoints."""

    def __init__(self, endpoint: str, api_key: str, model: str) -> None:
        self.endpoint = endpoint.strip().rstrip("/")
        self.api_key = api_key.strip()
        self.model = model.strip()

    def _request(self, image: Image.Image, prompt: str) -> str:
        if not self.endpoint or not self.model:
            raise RuntimeError("请先在设置中填写在线 OCR 接口地址和模型名称。")
        url = self.endpoint if self.endpoint.endswith("/chat/completions") else self.endpoint + "/chat/completions"
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        payload = {
            "model": self.model,
            "temperature": 0,
            "messages": [{"role": "user", "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": _image_data_url(image)}}
            ]}]
        }
        result = _post_json(url, payload, headers)
        try:
            content = result["choices"][0]["message"]["content"]
            if isinstance(content, list):
                text_parts = [str(part.get("text", "")) for part in content
                              if isinstance(part, dict) and part.get("type") in ("text", "output_text")]
                return "\n".join(part for part in text_parts if part).strip()
            return str(content).strip()
        except (KeyError, IndexError, TypeError) as exc:
            raise RuntimeError("在线接口返回格式不符合 OpenAI Chat Completions 规范。") from exc

    def recognize(self, image: Image.Image) -> str:
        return self._request(image, "请准确识别图片中的全部文字。保留原有段落、换行和表格顺序，只输出识别结果，不要解释。")

    def recognize_formula(self, image: Image.Image) -> str:
        return self._request(image, "请识别图片中的数学/科学公式，输出可编译的 LaTeX 源码。只输出公式，不要 Markdown 代码围栏或解释。")


class LibreTranslateProvider:
    def __init__(self, endpoint: str, api_key: str = "") -> None:
        self.endpoint = endpoint.strip().rstrip("/")
        self.api_key = api_key.strip()

    def translate(self, text: str, source: str = "auto", target: str = "zh") -> str:
        if not self.endpoint:
            raise RuntimeError("请先在设置中填写翻译服务地址。")
        payload: dict[str, Any] = {"q": text, "source": source, "target": target, "format": "text"}
        if self.api_key:
            payload["api_key"] = self.api_key
        result = _post_json(self.endpoint + "/translate", payload)
        translated = result.get("translatedText")
        if not translated:
            raise RuntimeError("翻译服务没有返回 translatedText 字段。")
        return str(translated)
