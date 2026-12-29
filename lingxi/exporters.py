from __future__ import annotations

import csv
from pathlib import Path


def export_text(path: str | Path, text: str) -> None:
    Path(path).write_text(text, encoding="utf-8-sig")


def export_table_csv(path: str | Path, rows: list[list[str]]) -> None:
    with Path(path).open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file)
        writer.writerows(rows)
