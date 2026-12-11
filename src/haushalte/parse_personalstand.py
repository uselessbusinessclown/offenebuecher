"""Besetzte Stellen aus der Personalstandstatistik des Statistischen Bundesamtes.

Die Dateien nennen Personen am 30. Juni, auf 5 gerundet. Das sind keine genehmigten
Planstellen. Ab dem statistischen Bericht 2022 steht die Anzahl in 1.000 Personen.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pandas as pd

from haushalte.schema import _stable_id

LAND = {
    "baden-württemberg": "bw",
    "bayern": "by",
    "berlin": "be",
    "brandenburg": "bb",
    "bremen": "hb",
    "hamburg": "hh",
    "hessen": "he",
    "mecklenburg-vorpommern": "mv",
    "niedersachsen": "ni",
    "nordrhein-westfalen": "nw",
    "rheinland-pfalz": "rp",
    "saarland": "sl",
    "sachsen": "sn",
    "sachsen-anhalt": "st",
    "schleswig-holstein": "sh",
    "thüringen": "th",
}

DIENST = ("Beamte und Richter", "Arbeitnehmer")

NOTE_PERSONS = (
    "Personalstandstatistik, Beschäftigte am 30. Juni, auf 5 Personen gerundet. "
    "Ist-Besetzung, keine genehmigten Planstellen. "
    "Berufs- und Zeitsoldaten stehen in der Spalte der Beamten und Richter. "
    "Die Summe der beiden Spalten kann wegen der Rundung von der ausgewiesenen Beschäftigtenzahl abweichen."
)
NOTE_THOUSANDS = (
    "Personalstandstatistik, Stichtag 30. Juni. Die Quelle nennt die Anzahl in 1.000 Personen "
    "und rundet auf 5. Der gespeicherte Wert ist diese Zahl mal 1.000. "
    "Ist-Besetzung, keine genehmigten Planstellen. "
    "Berufs- und Zeitsoldaten stehen bei Beamten und Richtern."
)


def parse_personalstand(
    path: Path,
    *,
    year: int,
    source_url: str,
    source_sha256: str,
    license_name: str,
) -> list[dict[str, Any]]:
    workbook = pd.ExcelFile(path)
    names = set(workbook.sheet_names)
    if any(name.startswith("3.2") for name in names):
        return _einzelplaene(
            workbook,
            year=year,
            source_url=source_url,
            source_sha256=source_sha256,
            path=path,
            license_name=license_name,
        )
    rows: list[dict[str, Any]] = []
    if "csv-74111-15" in names:
        rows.extend(
            _bereich(
                workbook,
                "csv-74111-15",
                "Bundesbereich",
                "bund",
                source_url=source_url,
                source_sha256=source_sha256,
                path=path,
                license_name=license_name,
                note=NOTE_THOUSANDS,
            )
        )
    elif "csv-74111-03" in names:
        rows.extend(
            _bereich(
                workbook,
                "csv-74111-03",
                "Bundesbereich",
                "bund",
                source_url=source_url,
                source_sha256=source_sha256,
                path=path,
                license_name=license_name,
                note=NOTE_THOUSANDS,
            )
        )
    if "csv-74111-18" in names or "csv-74111-19" in names:
        rows.extend(
            _laender(
                workbook,
                source_url=source_url,
                source_sha256=source_sha256,
                path=path,
                license_name=license_name,
            )
        )
    elif "csv-74111-03" in names:
        rows.extend(
            _bereich(
                workbook,
                "csv-74111-03",
                "Landesbereich",
                "laender",
                source_url=source_url,
                source_sha256=source_sha256,
                path=path,
                license_name=license_name,
                note=NOTE_THOUSANDS + " Summe der Länder, in dieser Datei nicht nach Ländern getrennt.",
            )
        )
    if "csv-74111-03" in names:
        rows.extend(
            _bereich(
                workbook,
                "csv-74111-03",
                "kommunaler Bereich",
                "kommunal",
                source_url=source_url,
                source_sha256=source_sha256,
                path=path,
                license_name=license_name,
                note=NOTE_THOUSANDS + " Summe des kommunalen Bereichs. Kein kommunaler Haushaltsplan.",
            )
        )
    return rows


def _einzelplaene(
    workbook: pd.ExcelFile,
    *,
    year: int,
    source_url: str,
    source_sha256: str,
    path: Path,
    license_name: str,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for sheet in workbook.sheet_names:
        if not sheet.startswith("3.2"):
            continue
        frame = pd.read_excel(workbook, sheet_name=sheet, header=None, dtype=str)
        sheet_year = _year_in_text(" ".join(frame.iloc[:4, 0].fillna("").astype(str))) or year
        header = None
        for index, value in enumerate(frame.iloc[:, 0].astype(str)):
            if value.strip().lower().startswith("epl"):
                header = index
                break
        if header is None:
            continue
        for _, record in frame.iloc[header + 1 :].iterrows():
            code = str(record.iloc[0]).strip()
            if re.fullmatch(r"\d+\.0", code):
                code = code[:-2]
            if not re.fullmatch(r"\d{1,2}", code):
                continue
            code = code.zfill(2)
            name = str(record.iloc[1] or "").replace("\n", " ").strip()
            if name.lower() in {"nan", "none"}:
                name = ""
            beamte = _persons(record.iloc[4] if len(record) > 4 else None)
            tarif = _persons(record.iloc[5] if len(record) > 5 else None)
            _add(
                rows,
                jurisdiction="bund",
                year=sheet_year,
                einzelplan=code,
                entity=name or f"Einzelplan {code}",
                besoldung="Beamte und Richter",
                anzahl=beamte,
                source_url=source_url,
                source_sha256=source_sha256,
                path=path,
                license_name=license_name,
                notes=NOTE_PERSONS,
            )
            _add(
                rows,
                jurisdiction="bund",
                year=sheet_year,
                einzelplan=code,
                entity=name or f"Einzelplan {code}",
                besoldung="Arbeitnehmer",
                anzahl=tarif,
                source_url=source_url,
                source_sha256=source_sha256,
                path=path,
                license_name=license_name,
                notes=NOTE_PERSONS,
            )
    return rows


def _laender(
    workbook: pd.ExcelFile,
    *,
    source_url: str,
    source_sha256: str,
    path: Path,
    license_name: str,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for sheet, fallback in (("csv-74111-18", "Beamte und Richter"), ("csv-74111-19", "Arbeitnehmer")):
        if sheet not in workbook.sheet_names:
            continue
        frame = pd.read_excel(workbook, sheet_name=sheet, dtype=str)
        if "Land" not in frame.columns:
            continue
        for _, record in frame.iterrows():
            if str(record.get("Aufgabenbereich") or "").strip() != "Insgesamt":
                continue
            land = str(record.get("Land") or "").strip()
            jurisdiction = LAND.get(land.lower())
            if not jurisdiction:
                continue
            dienst = str(record.get("Dienst_Arbeitsverhaeltnis") or fallback).strip() or fallback
            if dienst not in DIENST:
                continue
            anzahl = _thousands(record.get("Anzahl_Beschaeftigte_in_1000"))
            stichtag = _year_in_text(str(record.get("Stichtag") or ""))
            if stichtag is None or anzahl is None:
                continue
            _add(
                rows,
                jurisdiction=jurisdiction,
                year=stichtag,
                einzelplan="",
                entity=land,
                besoldung=dienst,
                anzahl=anzahl,
                source_url=source_url,
                source_sha256=source_sha256,
                path=path,
                license_name=license_name,
                notes=NOTE_THOUSANDS + " Landesbereich, Aufgabenbereich insgesamt.",
            )
    return rows


def _bereich(
    workbook: pd.ExcelFile,
    sheet: str,
    bereich: str,
    jurisdiction: str,
    *,
    source_url: str,
    source_sha256: str,
    path: Path,
    license_name: str,
    note: str,
) -> list[dict[str, Any]]:
    if sheet not in workbook.sheet_names:
        return []
    frame = pd.read_excel(workbook, sheet_name=sheet, dtype=str)
    needed = {
        "Beschaeftigungsbereich",
        "Aufgabenbereich",
        "Dienst_Arbeitsverhaeltnis",
        "Geschlecht",
        "Anzahl_Beschaeftigte_in_1000",
    }
    if not needed.issubset(frame.columns):
        return []
    rows: list[dict[str, Any]] = []
    for _, record in frame.iterrows():
        if str(record.get("Beschaeftigungsbereich") or "").strip() != bereich:
            continue
        if str(record.get("Aufgabenbereich") or "").strip() != "Insgesamt":
            continue
        if str(record.get("Geschlecht") or "").strip() != "Insgesamt":
            continue
        dienst = str(record.get("Dienst_Arbeitsverhaeltnis") or "").strip()
        if dienst not in DIENST:
            continue
        anzahl = _thousands(record.get("Anzahl_Beschaeftigte_in_1000"))
        stichtag = _year_in_text(str(record.get("Stichtag") or ""))
        if stichtag is None or anzahl is None:
            continue
        _add(
            rows,
            jurisdiction=jurisdiction,
            year=stichtag,
            einzelplan="",
            entity=bereich,
            besoldung=dienst,
            anzahl=anzahl,
            source_url=source_url,
            source_sha256=source_sha256,
            path=path,
            license_name=license_name,
            notes=note,
        )
    return rows


def _add(
    rows: list[dict[str, Any]],
    *,
    jurisdiction: str,
    year: int,
    einzelplan: str,
    entity: str,
    besoldung: str,
    anzahl: float | None,
    source_url: str,
    source_sha256: str,
    path: Path,
    license_name: str,
    notes: str,
) -> None:
    if anzahl is None:
        return
    rows.append(
        {
            "stellen_id": _stable_id(
                "st_",
                [jurisdiction, year, einzelplan, entity, "besetzt", besoldung, anzahl],
            ),
            "jurisdiction": jurisdiction,
            "year": year,
            "stage": "ist",
            "entity": entity,
            "parent_entity": "",
            "einzelplan": einzelplan,
            "kapitel": "",
            "stellenart": "besetzt",
            "besoldung": besoldung,
            "anzahl": anzahl,
            "page": None,
            "extraction": "xlsx",
            "confidence": "medium",
            "source_url": source_url,
            "source_sha256": source_sha256,
            "source_file": str(path),
            "notes": notes,
            "license": license_name,
        }
    )


def _persons(value: object) -> float | None:
    number = _number(value)
    if number is None:
        return None
    return float(number)


def _thousands(value: object) -> float | None:
    number = _number(value)
    if number is None:
        return None
    return float(number) * 1000


def _number(value: object) -> float | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    text = str(value).strip().replace("\xa0", "").replace(" ", "")
    if text.lower() in {"", "-", ".", "nan", "none"}:
        return None
    if "," in text and "." in text:
        text = text.replace(".", "").replace(",", ".")
    elif "," in text:
        text = text.replace(",", ".")
    try:
        return float(text)
    except ValueError:
        return None


def _year_in_text(text: str) -> int | None:
    found = re.search(r"(?:30\.06\.)?(20\d{2})", text)
    if not found:
        return None
    return int(found.group(1))
