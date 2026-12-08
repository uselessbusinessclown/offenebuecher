"""Jahresübersichten, in denen die Jahre nebeneinander und die Posten untereinander stehen."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pandas as pd

from haushalte.money import parse_amount
from haushalte.rows import clean, line_from_amount, normalize_io

_SKIP = re.compile(r"^(?:\*|quelle:|\d+\))", re.IGNORECASE)


def _year_columns(frame: pd.DataFrame, year_row: int) -> dict[int, int]:
    found = {}
    for index, value in enumerate(frame.iloc[year_row].tolist()):
        text = clean(value)
        if re.fullmatch(r"20\d{2}(?:\.0+)?", text):
            found[int(float(text))] = index
    return found


def _section(label: str, current: str) -> str | None:
    folded = label.strip().lower()
    if folded == "einnahmen":
        return "E"
    if folded == "ausgaben":
        return "A"
    return None if folded in {"", "davon"} else current


def parse_matrix(
    path: Path,
    *,
    jurisdiction: str,
    year: int | None,
    stage: str,
    source_url: str,
    source_sha256: str,
    license_name: str,
    matrix: dict[str, Any] | None,
    scale: str | None,
) -> tuple[list[dict], str]:
    spec = matrix or {}
    sheet = spec.get("sheet")
    frame = pd.read_excel(path, sheet_name=0 if sheet is None else sheet, header=None)
    label_column = int(spec.get("label_column") or 0)
    groups = []
    if spec.get("year_row") is not None:
        columns = _year_columns(frame, int(spec["year_row"]))
        wanted = {int(value) for value in spec.get("years") or columns}
        columns = {key: value for key, value in columns.items() if key in wanted}
        groups.append({"entity": spec.get("entity") or jurisdiction, "io": spec.get("io") or "", "columns": columns})
    for group in spec.get("groups") or []:
        columns = {int(key): int(value) for key, value in (group.get("columns") or {}).items()}
        groups.append({"entity": group.get("entity") or jurisdiction, "io": group.get("io") or "", "columns": columns})
    if not groups or not any(group["columns"] for group in groups):
        return [], "keine Jahresspalten"
    chosen_scale = scale or "unbekannt"
    lines = []
    section = ""
    for _, series in frame.iterrows():
        label = clean(series.iloc[label_column] if label_column < len(series) else "")
        if not label or _SKIP.match(label) or re.search(r"monatsausgabe|in monaten", label, re.IGNORECASE):
            continue
        updated = _section(label, section)
        if updated != section and label.strip().lower() in {"einnahmen", "ausgaben"}:
            section = updated or section
            continue
        if label.strip().lower() == "davon":
            continue
        for group in groups:
            amounts = []
            for row_year, column in sorted(group["columns"].items()):
                if column >= len(series):
                    continue
                amount = parse_amount(series.iloc[column])
                if amount is not None:
                    amounts.append((row_year, amount))
            if not amounts:
                continue
            declared = normalize_io(str(group.get("io") or ""))
            named = normalize_io(label) or declared or section
            for row_year, amount in amounts:
                lines.append(
                    line_from_amount(
                        amount=amount,
                        scale=chosen_scale,
                        jurisdiction=jurisdiction,
                        year=row_year,
                        stage=stage,
                        entity=label,
                        parent_entity=str(group["entity"]),
                        entity_level_name="aggregat",
                        einzelplan="",
                        einzelplan_name=str(group["entity"]),
                        kapitel="",
                        kapitel_name="",
                        titel="",
                        titel_name=label,
                        io=named,
                        extraction=path.suffix.lower().lstrip(".") or "xlsx",
                        confidence="high" if chosen_scale != "unbekannt" else "medium",
                        source_url=source_url,
                        source_sha256=source_sha256,
                        source_file=str(path),
                        license_name=license_name,
                        notes="Übersichtszeile der amtlichen Statistik. Summen- und davon-Zeilen stehen neben ihren Teilzeilen und dürfen nicht noch einmal addiert werden.",
                    )
                )
    return lines, f"{len(lines)} Übersichtszeilen, Einheit {chosen_scale}"
