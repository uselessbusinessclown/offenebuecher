"""Tabellarische Haushaltsdateien mit Spaltenzuordnung oder erkennbaren Überschriften."""

from __future__ import annotations

import re
from decimal import Decimal
from pathlib import Path
from typing import Any

import pandas as pd

from haushalte.money import detect_scale, parse_amount
from haushalte.rows import clean, entity_level, io_from_titel, line_from_amount, normalize_io

_NAME_HINTS = {
    "einzelplan": ("einzelplan", "einzel-plan", "epl"),
    "einzelplan_name": ("einzelplanbezeichnung", "epl-bezeichnung"),
    "kapitel": ("kapitel",),
    "kapitel_name": ("kapitelbezeichnung",),
    "titel": ("titel",),
    "titel_name": ("zweckbestimmung", "titelbezeichnung", "zweck"),
    "funktion": ("funktion",),
    "titelgruppe": ("titelgruppe", "titel-gruppe"),
    "io": ("einnahme/ausgabe", "einnahmen/ausgaben", "e/a"),
}


def _norm(name: object) -> str:
    text = clean(name).lower()
    text = text.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    return re.sub(r"\s+", " ", text)


def read_table(path: Path, delimiter: str | None = None, sheet: str | int | None = None) -> pd.DataFrame:
    suffix = path.suffix.lower()
    if suffix in {".xlsx", ".xls"}:
        return pd.read_excel(path, dtype=str, sheet_name=0 if sheet is None else sheet)
    if suffix == ".ods":
        return pd.read_excel(path, dtype=str, engine="odf", sheet_name=0 if sheet is None else sheet)
    if delimiter is None:
        sample = path.read_bytes()[:4000].decode("utf-8", errors="replace")
        delimiter = ";" if sample.count(";") >= sample.count(",") else ","
    last_error: Exception | None = None
    for encoding in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return pd.read_csv(path, sep=delimiter, dtype=str, encoding=encoding, keep_default_na=False)
        except Exception as exc:
            last_error = exc
    raise RuntimeError(f"{path} nicht lesbar: {last_error}")


def _resolve(columns: list[str], spec: object) -> str | None:
    if spec is None:
        return None
    if isinstance(spec, int):
        return columns[spec] if 0 <= spec < len(columns) else None
    text = str(spec)
    if text.isdigit():
        pos = int(text)
        return columns[pos] if 0 <= pos < len(columns) else None
    wanted = _norm(text)
    for column in columns:
        if _norm(column) == wanted:
            return column
    return None


def _guess_amount(columns: list[str]) -> str | None:
    for column in columns:
        folded = _norm(column)
        if folded in {"soll", "ist", "ansatz", "betrag"} or folded.startswith("betrag"):
            return column
    return None


def _amount_stage(column: str, default: str) -> str:
    """Ist-, Soll- oder Ansatzspalte, sonst das Stadium der Datei."""
    folded = _norm(column)
    if "ist" in folded:
        return "ist"
    if default == "entwurf" and "ansatz" in folded:
        return "entwurf"
    if "soll" in folded or "ansatz" in folded:
        return "soll"
    return default


def _guess(columns: list[str], field: str) -> str | None:
    hints = _NAME_HINTS.get(field, ())
    ranked = [(column, _norm(column)) for column in columns]
    for column, folded in ranked:
        if folded in hints:
            return column
    for column, folded in ranked:
        if any(hint in folded for hint in hints) and "bezeichnung" not in folded:
            return column
    return None


def parse_table(
    path: Path,
    *,
    jurisdiction: str,
    year: int | None,
    stage: str,
    source_url: str,
    source_sha256: str,
    license_name: str,
    mapping: dict[str, Any] | None = None,
    scale: str | None = None,
    delimiter: str | None = None,
) -> tuple[list[dict], str]:
    frame = read_table(path, delimiter, sheet=mapping.get("sheet") if mapping else None)
    columns = [str(column) for column in frame.columns]
    mapping = mapping or {}
    spec = mapping.get("columns") or {}
    fields = {}
    for field in ("einzelplan", "einzelplan_name", "kapitel", "kapitel_name", "titel", "titel_name", "funktion", "titelgruppe", "titelgruppe_name", "io"):
        fields[field] = _resolve(columns, spec.get(field)) or _guess(columns, field)

    year_column = _resolve(columns, mapping.get("year_column"))
    amount_column = _resolve(columns, mapping.get("amount_column"))
    bereich_column = _resolve(columns, spec.get("bereich_name"))
    if bereich_column is None:
        for wanted in ("bereichsbezeichnung", "bereich"):
            for column in columns:
                if _norm(column) == wanted:
                    bereich_column = column
                    break
            if bereich_column:
                break
    amount_map: dict[int, str] = {}
    declared = mapping.get("amounts") or {}
    if declared:
        for year_key, column_spec in declared.items():
            column = _resolve(columns, column_spec)
            if column:
                amount_map[int(year_key)] = column
    else:
        for column in columns:
            match = re.search(r"(20\d{2})", column)
            folded = _norm(column)
            if match and any(word in folded for word in ("ansatz", "soll", "ist", "betrag")):
                amount_map[int(match.group(1))] = column
        if not amount_map:
            for column in columns:
                folded = _norm(column)
                if folded in {"soll", "ist", "ansatz", "betrag"} or folded.startswith("soll ") or folded.startswith("ansatz"):
                    if year is None:
                        return [], "Betragsspalte ohne Jahr"
                    amount_map[year] = column
                    break
    if year_column and amount_column is None:
        amount_column = _guess_amount(columns)
    if not amount_map and not (year_column and amount_column):
        return [], f"keine Betragsspalte in {columns}"
    if fields["titel"] is None and fields["kapitel"] is None and fields["titel_name"] is None:
        return [], f"keine Titelspalte in {columns}"

    header_blob = " ".join(columns)
    chosen_scale = scale or ("tausend" if re.search(r"t€|1[\s.]?000|tsd", header_blob, re.I) else None)
    pending: list[tuple[int, str, str, pd.Series, Decimal]] = []
    values: list[Decimal] = []
    for _, series in frame.iterrows():
        if year_column and amount_column:
            raw_year = clean(series.get(year_column))
            if not re.fullmatch(r"20\d{2}", raw_year):
                continue
            amount = parse_amount(series.get(amount_column))
            if amount is None:
                continue
            pending.append((int(raw_year), stage, amount_column, series, amount))
            values.append(amount)
            continue
        for row_year, column in amount_map.items():
            amount = parse_amount(series.get(column))
            if amount is None:
                continue
            pending.append((row_year, _amount_stage(column, stage), column, series, amount))
            values.append(amount)
    if chosen_scale is None:
        chosen_scale = detect_scale(values)
    extraction = path.suffix.lower().lstrip(".") or "csv"
    lines = []
    for row_year, row_stage, _column, series, amount in pending:
        def take(field: str) -> str:
            column = fields.get(field)
            return clean(series.get(column)) if column else ""

        einzelplan_name = take("einzelplan_name")
        kapitel_name = take("kapitel_name")
        gruppe_name = take("titelgruppe_name")
        entity, level = entity_level(einzelplan_name, kapitel_name, gruppe_name)
        bereich = clean(series.get(bereich_column)) if bereich_column else ""
        parent = bereich or einzelplan_name
        if bereich:
            entity = f"{bereich}: {kapitel_name}" if kapitel_name else bereich
        titel = take("titel")
        io = normalize_io(take("io")) or io_from_titel(titel)
        if not titel and not kapitel_name and not take("titel_name"):
            continue
        lines.append(
            line_from_amount(
                amount=amount,
                scale=chosen_scale,
                jurisdiction=jurisdiction,
                year=row_year,
                stage=row_stage,
                entity=entity,
                parent_entity=parent,
                entity_level_name=level,
                einzelplan=take("einzelplan"),
                einzelplan_name=einzelplan_name,
                kapitel=take("kapitel"),
                kapitel_name=kapitel_name,
                titelgruppe=take("titelgruppe"),
                titelgruppe_name=gruppe_name,
                titel=titel,
                titel_name=take("titel_name"),
                funktion=take("funktion"),
                io=io,
                extraction=extraction if extraction != "txt" else "csv",
                confidence="high" if chosen_scale != "unbekannt" and titel else "medium",
                source_url=source_url,
                source_sha256=source_sha256,
                source_file=str(path),
                license_name=license_name,
                notes=(
                    "Ist-Spalte im Haushaltsplan, nicht die Haushaltsrechnung."
                    if row_stage == "ist" and stage != "ist"
                    else ""
                ),
            )
        )
    return lines, f"{len(lines)} Zeilen, Einheit {chosen_scale}"
