"""Bundeshaushalt-CSV: eine Zeile je Titel."""

from __future__ import annotations

import csv
import re
from pathlib import Path

from haushalte.money import detect_scale, parse_amount
from haushalte.rows import clean, entity_level, line_from_amount, normalize_io, read_text


def _header_key(value: str) -> str:
    text = value.replace("\ufeff", "").strip().lower().replace("einahmen", "einnahmen")
    return re.sub(r"\s+", " ", text)


def parse_bund_csv(
    path: Path,
    *,
    year: int,
    stage: str,
    source_url: str,
    source_sha256: str,
    license_name: str,
    scale: str | None = None,
) -> tuple[list[dict], str]:
    text = read_text(path)
    sample = text.splitlines()[0] if text else ""
    delimiter = ";" if sample.count(";") >= sample.count(",") else ","
    reader = csv.reader(text.splitlines(), delimiter=delimiter)
    try:
        header = [_header_key(cell) for cell in next(reader)]
    except StopIteration:
        return [], "leere Datei"
    index = {name: pos for pos, name in enumerate(header)}

    def col(*names: str) -> int | None:
        for name in names:
            if name in index:
                return index[name]
        return None

    i_epl = col("einzelplan")
    i_epl_name = col("einzelplan-text", "einzelplantext")
    i_io = col("einnahmen-ausgaben")
    i_kap = col("kapitel")
    i_kap_name = col("kapitel-text", "kapiteltext")
    i_titel = col("titel")
    i_funk = col("funktion")
    i_titel_name = col("titel-text", "titeltext", "zweckbestimmung")
    i_page = col("seite")
    i_group = col("titelgruppe")
    i_group_name = col("tgr-text", "titelgruppe-text")
    i_soll = col("soll")
    i_ist = col("ist")
    i_ansatz = col("ansatz")
    amount_index = {"ist": i_ist, "soll": i_soll}.get(stage) or i_soll or i_ist or i_ansatz
    if i_epl is None or i_kap is None or i_titel is None or amount_index is None:
        return [], f"erwartete Spalten fehlen: {header}"

    raw_rows: list[tuple[list[str], object]] = []
    amounts = []
    for cells in reader:
        if not cells or all(not clean(cell) for cell in cells):
            continue
        amount = parse_amount(cells[amount_index] if amount_index < len(cells) else "")
        if amount is None:
            continue
        raw_rows.append((cells, amount))
        amounts.append(amount)
    chosen = scale or detect_scale(amounts)
    notes = ""
    if chosen == "unbekannt":
        notes = "Einheit nicht erkennbar, amount_eur bleibt leer."
    lines = []
    for cells, amount in raw_rows:
        def take(pos: int | None) -> str:
            if pos is None or pos >= len(cells):
                return ""
            return clean(cells[pos])

        einzelplan = take(i_epl).zfill(2) if take(i_epl).isdigit() else take(i_epl)
        kapitel = take(i_kap)
        if kapitel.isdigit() and len(kapitel) == 2 and einzelplan.isdigit() and len(einzelplan) == 2:
            kapitel = einzelplan + kapitel
        elif kapitel.isdigit():
            kapitel = kapitel.zfill(4)
        einzelplan_name = take(i_epl_name)
        kapitel_name = take(i_kap_name)
        gruppe_name = take(i_group_name)
        entity, level = entity_level(einzelplan_name, kapitel_name, gruppe_name)
        page_raw = take(i_page)
        page = int(page_raw) if page_raw.isdigit() else None
        lines.append(
            line_from_amount(
                amount=amount,
                scale=chosen,
                jurisdiction="bund",
                year=year,
                stage=stage,
                entity=entity,
                parent_entity=einzelplan_name,
                entity_level_name=level,
                einzelplan=einzelplan,
                einzelplan_name=einzelplan_name,
                kapitel=kapitel,
                kapitel_name=kapitel_name,
                titelgruppe=take(i_group),
                titelgruppe_name=gruppe_name,
                titel=take(i_titel),
                titel_name=take(i_titel_name),
                funktion=take(i_funk),
                io=normalize_io(take(i_io)),
                page=page,
                extraction="csv",
                confidence="high" if chosen != "unbekannt" else "low",
                source_url=source_url,
                source_sha256=source_sha256,
                source_file=str(path),
                license_name=license_name,
                notes=notes,
            )
        )
    return lines, f"{len(lines)} Titel, Einheit {chosen}"
