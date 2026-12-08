"""Behördenverzeichnisse des Bundes und Zuordnung zu Kapitelnamen."""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

import pandas as pd

from haushalte.parse_table import read_table
from haushalte.rows import clean
from haushalte.schema import AUTHORITY_COLUMNS, MATCH_COLUMNS


def _id(*parts: str) -> str:
    blob = "|".join(parts)
    return re.sub(r"[^a-z0-9]+", "-", blob.lower()).strip("-")[:80]


def _level_from_name(name: str, part: str) -> str:
    folded = name.lower()
    if part == "teil1":
        if any(word in folded for word in ("gericht", "rechnungshof", "bundestag", "bundesrat", "präsident", "kontrollrat")):
            return "organ"
        return "oberste"
    if any(word in folded for word in ("anstalt", "kasse", "versicherung", "agentur")):
        return "anstalt"
    return "nachgeordnet"


def parse_abbreviations(path: Path, source_url: str) -> pd.DataFrame:
    sheets = pd.read_excel(path, sheet_name=None, header=None, engine="odf")
    rows = []
    ressort_names: dict[str, str] = {}
    for sheet_name, frame in sheets.items():
        part = "teil1" if "Teil1" in sheet_name or "teil1" in sheet_name.lower() else "teil2"
        header_row = None
        for pos in range(min(len(frame), 30)):
            values = [clean(value) for value in frame.iloc[pos].tolist()]
            if "Abkürzung" in values and "Bezeichnung" in values:
                header_row = pos
                break
        if header_row is None:
            continue
        headers = [clean(value) for value in frame.iloc[header_row].tolist()]
        for _, series in frame.iloc[header_row + 1 :].iterrows():
            record = {headers[i]: clean(series.iloc[i]) if i < len(series) else "" for i in range(len(headers))}
            name = record.get("Bezeichnung", "")
            abbr = record.get("Abkürzung", "")
            if not name:
                continue
            ressort = record.get("Ressort", "")
            rows.append(
                {
                    "authority_id": _id("bund", abbr or name),
                    "name": name,
                    "abbreviation": abbr,
                    "jurisdiction": "bund",
                    "level": _level_from_name(name, part),
                    "parent_name": "",
                    "ressort": ressort,
                    "address": "",
                    "source_url": source_url,
                    "match_method": "abkuerzungsverzeichnis",
                }
            )
            if part == "teil1" and abbr:
                ressort_names[abbr.upper()] = name
    for row in rows:
        code = row["ressort"].upper()
        if code and code in ressort_names:
            row["parent_name"] = ressort_names[code]
    return pd.DataFrame(rows, columns=AUTHORITY_COLUMNS)


def parse_addresses(path: Path, source_url: str) -> pd.DataFrame:
    frame = read_table(path)
    rows = []
    name_col = next((col for col in frame.columns if _fold(col) in {"organisation", "bezeichnung", "name"}), frame.columns[0])
    address_cols = [col for col in frame.columns if _fold(col) in {"adresse", "plz", "ort"}]
    for _, series in frame.iterrows():
        name = clean(series.get(name_col))
        if not name:
            continue
        address = ", ".join(clean(series.get(col)) for col in address_cols if clean(series.get(col)))
        rows.append(
            {
                "authority_id": _id("bund-anschrift", name),
                "name": name,
                "abbreviation": "",
                "jurisdiction": "bund",
                "level": "dienststelle",
                "parent_name": "",
                "ressort": "",
                "address": address,
                "source_url": source_url,
                "match_method": "anschriftenverzeichnis",
            }
        )
    return pd.DataFrame(rows, columns=AUTHORITY_COLUMNS)


def _fold(value: str) -> str:
    text = clean(value).lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    return re.sub(r"[^a-z0-9]+", "", text)


def _tokens(value: str) -> set[str]:
    text = unicodedata.normalize("NFKD", clean(value).lower())
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    stop = {"fuer", "und", "der", "die", "das", "des", "von", "beim", "zur", "zum", "mit"}
    return {tok for tok in re.findall(r"[a-z]{4,}", text) if tok not in stop}


def match_authorities(budget: pd.DataFrame, authorities: pd.DataFrame) -> pd.DataFrame:
    """Vorschlag Kapitelname zu Behörde. Kein stilles Überschreiben der Haushaltszeile."""
    if budget.empty or authorities.empty:
        return pd.DataFrame(columns=MATCH_COLUMNS)
    names = authorities[authorities["jurisdiction"].eq("bund") & authorities["abbreviation"].ne("")]
    prepared = [(row["name"], row["abbreviation"], _tokens(row["name"])) for _, row in names.iterrows()]
    seen: set[tuple[str, str]] = set()
    matches = []
    kapitel = budget[budget["jurisdiction"].eq("bund")][["kapitel_name"]].drop_duplicates()
    for kapitel_name in kapitel["kapitel_name"].dropna():
        tokens = _tokens(str(kapitel_name))
        if len(tokens) < 2:
            continue
        best: tuple[float, str, str] | None = None
        for name, abbr, name_tokens in prepared:
            if not name_tokens:
                continue
            score = len(tokens & name_tokens) / len(name_tokens)
            if best is None or score > best[0]:
                best = (score, name, abbr)
        if best and best[0] >= 0.6:
            key = (str(kapitel_name), best[1])
            if key in seen:
                continue
            seen.add(key)
            matches.append(
                {
                    "jurisdiction": "bund",
                    "kapitel_name": kapitel_name,
                    "authority_name": best[1],
                    "abbreviation": best[2],
                    "score": round(best[0], 3),
                    "method": "token_overlap",
                }
            )
    return pd.DataFrame(matches, columns=MATCH_COLUMNS)
