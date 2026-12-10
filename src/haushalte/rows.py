"""Gemeinsame Hilfen für Haushaltszeilen."""

from __future__ import annotations

import hashlib
import re
from decimal import Decimal
from pathlib import Path

from haushalte.money import parse_amount, scale_from_text, to_eur

EXTRACTION_RANK = {"csv": 3, "xlsx": 2, "xls": 2, "ods": 2, "pdf": 1, "txt": 1}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def clean(value: object) -> str:
    if value is None:
        return ""
    text = str(value).replace("\u00a0", " ").replace("\u202f", " ").strip()
    if text.lower() in {"nan", "none", "<na>"}:
        return ""
    return re.sub(r"\s+", " ", text)


def io_from_titel(titel: object) -> str:
    """Einnahme oder Ausgabe nach dem Gruppierungsplan, wenn die Datei keine Richtung nennt.

    Hauptgruppe 0 und die Hauptgruppen 1 bis 3 sind Einnahmen, 4 bis 9 Ausgaben.
    Eine ein- oder zweistellige Gruppe ist eine Hauptgruppe 0, der die führende Null fehlt.
    Eine Gruppe aus lauter Nullen bleibt offen.
    """
    digits = re.sub(r"\D", "", clean(titel))
    if not digits or set(digits) == {"0"}:
        return ""
    if len(digits) <= 2 or digits[0] == "0":
        return "E"
    if digits[0] in "123":
        return "E"
    if digits[0] in "456789":
        return "A"
    return ""


def normalize_io(value: str) -> str:
    text = clean(value).lower()
    if not text:
        return ""
    if text in {"e", "einnahme", "einnahmen"} or text.startswith("einnahm"):
        return "E"
    if text in {"a", "ausgabe", "ausgaben"} or text.startswith("ausgab"):
        return "A"
    return ""


def entity_level(einzelplan_name: str, kapitel_name: str, titelgruppe_name: str) -> tuple[str, str]:
    blob = " ".join([einzelplan_name, kapitel_name, titelgruppe_name])
    if re.search(r"sondervermögen", blob, re.IGNORECASE):
        name = kapitel_name or titelgruppe_name or einzelplan_name
        return name, "sondervermoegen"
    return kapitel_name or einzelplan_name, "kapitel"


def line_from_amount(
    *,
    amount: Decimal,
    scale: str,
    jurisdiction: str,
    year: int,
    stage: str,
    entity: str,
    parent_entity: str,
    entity_level_name: str,
    einzelplan: str,
    einzelplan_name: str,
    kapitel: str,
    kapitel_name: str,
    titelgruppe: str = "",
    titelgruppe_name: str = "",
    titel: str,
    titel_name: str,
    funktion: str = "",
    io: str = "",
    page: int | None = None,
    extraction: str,
    confidence: str,
    source_url: str,
    source_sha256: str,
    source_file: str,
    license_name: str,
    notes: str = "",
) -> dict:
    return {
        "jurisdiction": jurisdiction,
        "year": year,
        "stage": stage,
        "entity": entity,
        "parent_entity": parent_entity,
        "entity_level": entity_level_name,
        "einzelplan": einzelplan,
        "einzelplan_name": einzelplan_name,
        "kapitel": kapitel,
        "kapitel_name": kapitel_name,
        "titelgruppe": titelgruppe,
        "titelgruppe_name": titelgruppe_name,
        "titel": titel,
        "titel_name": titel_name,
        "funktion": funktion,
        "io": io,
        "amount_raw": format(amount, "f"),
        "amount_scale": scale,
        "amount_eur": to_eur(amount, scale),
        "page": page,
        "extraction": extraction,
        "confidence": confidence,
        "source_url": source_url,
        "source_sha256": source_sha256,
        "source_file": source_file,
        "license": license_name,
        "notes": notes,
    }


def read_text(path: Path) -> str:
    data = path.read_bytes()
    for encoding in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def page_scale(text: str, fallback: str) -> str:
    found = scale_from_text(text)
    return found if found != "unbekannt" else fallback
