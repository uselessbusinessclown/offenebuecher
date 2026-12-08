"""Pfade im Repository."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
RAW = DATA / "raw"
NORMALIZED = DATA / "normalized"
PARTIAL = NORMALIZED / "partial"
SOURCES = Path(__file__).resolve().parent / "sources"
DUCKDB = DATA / "haushalte.duckdb"
COVERAGE = ROOT / "COVERAGE.md"


def ensure_dirs() -> None:
    for path in (RAW, NORMALIZED, PARTIAL):
        path.mkdir(parents=True, exist_ok=True)
