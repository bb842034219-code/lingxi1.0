from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from PIL import Image

from .config import app_data_dir


class HistoryStore:
    def __init__(self) -> None:
        self.root = app_data_dir()
        self.db_path = self.root / "history.sqlite3"
        self.images_dir = self.root / "images"
        with self._connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS history (
                id TEXT PRIMARY KEY, created_at TEXT NOT NULL, image_path TEXT NOT NULL,
                text TEXT NOT NULL, engine TEXT NOT NULL
            )""")

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path)

    def add(self, image: Image.Image, text: str, engine: str) -> str:
        key = uuid4().hex
        image_path = self.images_dir / f"{key}.png"
        image.save(image_path, format="PNG")
        created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as db:
            db.execute("INSERT INTO history VALUES (?, ?, ?, ?, ?)",
                       (key, created_at, str(image_path), text, engine))
        return key

    def recent(self, limit: int = 100) -> list[tuple[str, str, str, str, str]]:
        with self._connect() as db:
            return db.execute(
                "SELECT id, created_at, image_path, text, engine FROM history ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()

    def get(self, key: str):
        with self._connect() as db:
            return db.execute("SELECT id, created_at, image_path, text, engine FROM history WHERE id=?", (key,)).fetchone()
