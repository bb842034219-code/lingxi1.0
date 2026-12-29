from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

APP_NAME = "LingxiOCR"
APP_VERSION = "0.1.2"


def app_data_dir() -> Path:
    root = os.environ.get("APPDATA")
    base = Path(root) if root else Path.home() / ".config"
    path = base / APP_NAME
    path.mkdir(parents=True, exist_ok=True)
    (path / "images").mkdir(exist_ok=True)
    return path


def config_path() -> Path:
    return app_data_dir() / "config.json"


DEFAULT_CONFIG: dict[str, Any] = {
    "hotkey": "Ctrl+Shift+A",
    "online_ocr": {
        "enabled": False,
        "endpoint": "",
        "api_key": "",
        "model": "",
    },
    "translation": {
        "enabled": False,
        "endpoint": "",
        "api_key": "",
        "source": "auto",
        "target": "zh",
    },
}


def load_config() -> dict[str, Any]:
    path = config_path()
    if not path.exists():
        save_config(DEFAULT_CONFIG)
        return json.loads(json.dumps(DEFAULT_CONFIG))
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
        return _deep_merge(json.loads(json.dumps(DEFAULT_CONFIG)), loaded)
    except (OSError, json.JSONDecodeError, TypeError):
        return json.loads(json.dumps(DEFAULT_CONFIG))


def save_config(data: dict[str, Any]) -> None:
    config_path().write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _deep_merge(base: dict[str, Any], update: dict[str, Any]) -> dict[str, Any]:
    for key, value in update.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            base[key] = _deep_merge(base[key], value)
        else:
            base[key] = value
    return base
