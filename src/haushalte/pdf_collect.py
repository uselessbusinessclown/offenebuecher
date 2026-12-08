"""Strukturierte PDF-Zeilen neben den Tabellenbeständen ablegen.

Subagenten schreiben hierhin. Die Datei ``{gebiet}.budget_lines.parquet`` bleibt
unberührt, damit CSV- und Excel-Zeilen nicht ersetzt werden.
"""

from __future__ import annotations

import re

import pandas as pd

from haushalte.paths import PARTIAL, ensure_dirs
from haushalte.schema import BUDGET_COLUMNS, budget_frame

_SCALES = {"euro", "tausend", "million", "milliarden"}
_CONFIDENCE = {"high", "medium", "low"}


def usable_lines(lines: list[dict]) -> tuple[list[dict], int]:
    """Zeilen ohne Titelnummer, Bezeichnung oder Betrag verwerfen."""
    kept = []
    rejected = 0
    for line in lines:
        titel = re.sub(r"\D", "", str(line.get("titel") or ""))
        name = str(line.get("titel_name") or "")
        scale = str(line.get("amount_scale") or "")
        if not re.fullmatch(r"\d{3,6}", titel):
            rejected += 1
            continue
        if not re.search(r"[A-Za-zÄÖÜäöüß]{4,}", name):
            rejected += 1
            continue
        if line.get("amount_eur") is None or scale not in _SCALES:
            rejected += 1
            continue
        if str(line.get("confidence") or "") not in _CONFIDENCE:
            rejected += 1
            continue
        item = dict(line)
        item["titel"] = titel
        item["extraction"] = "pdf"
        kept.append(item)
    return kept, rejected


def append_lines(jurisdiction: str, lines: list[dict]) -> dict[str, int]:
    """Gültige PDF-Zeilen an ``data/normalized/partial/{gebiet}.pdf_lines.parquet`` anhängen."""
    ensure_dirs()
    kept, rejected = usable_lines(lines)
    path = PARTIAL / f"{jurisdiction}.pdf_lines.parquet"
    if not kept:
        return {"written": 0, "rejected": rejected, "stored": int(path.exists() and len(pd.read_parquet(path)))}
    frame = budget_frame(kept)
    if path.exists():
        previous = pd.read_parquet(path)
        frame = pd.concat([previous, frame], ignore_index=True)
        frame = frame.drop_duplicates("line_id", keep="last")
    frame = frame[BUDGET_COLUMNS]
    frame.to_parquet(path, index=False)
    return {"written": len(kept), "rejected": rejected, "stored": len(frame)}
