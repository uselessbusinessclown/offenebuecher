"""Haushaltszeilen aus PDF-Text. Eine Zeile nur mit Titelnummer, Bezeichnung und Betrag."""

from __future__ import annotations

import re
from decimal import Decimal
from pathlib import Path

import pdfplumber

from haushalte.money import parse_amount, scale_from_text, split_text_and_amounts, to_eur
from haushalte.rows import clean, io_from_titel, line_from_amount

_ABSURD_EUR = 1_000_000_000_000

_TITEL_LINE = re.compile(r"^(\d{3})\s+(\d{2})\s*$")
_TITEL_INLINE = re.compile(r"\b(\d{5})\b")
_TITEL_SAME_LINE = re.compile(r"^(\d{3})\s+(\d{2})(?:-\d)?\s+(\d{3})\s+(\S.*)$")
_FUNCTION_LINE = re.compile(r"^-(\d{3})\s*$")
_PAGE_LINE = re.compile(r"^-\s*\d+\s*-$")
_SOLL = re.compile(r"Soll\s+(20\d{2})")
_IST = re.compile(r"Ist\s+(20\d{2})")
_KAPITEL = re.compile(r"Kapitel\s+(\d{4})\b")
_KAPITEL_PAIR = re.compile(r"^(\d{2})\s+(\d{2})\s+[A-ZÄÖÜ]")
_EINZELPLAN = re.compile(r"Einzelplan\s+(\d{2})\b")
_SONDER = re.compile(r"Wirtschaftsplan des Sondervermögens\s+[\"„]?([^\"“\n(]+)", re.IGNORECASE)
_STELLEN_PAGE = re.compile(r"stellenplan", re.IGNORECASE)
_BESOLDUNG = re.compile(r"\b([ABWCE]\s?\d{1,2}|TV-?[LE]\s?\d{0,2})\b", re.IGNORECASE)


def _letters(line: str) -> str:
    return re.sub(r"[^A-Za-zÄÖÜäöüß]", "", line)


def parse_plan_text(
    text: str,
    *,
    jurisdiction: str,
    year: int,
    stage: str,
    source_url: str,
    source_sha256: str,
    source_file: str,
    license_name: str,
    extraction: str = "pdf",
) -> tuple[list[dict], list[dict], str]:
    """Titelzeilen aus einem Haushaltsplan-Text.

    Die Spalten Soll des Dokumentjahres und Ist des Vorjahres werden nur
    gesetzt, wenn eine Überblickzeile die Jahre nennt. Sonst bleibt die
    Einheit leer oder es wird nur der erste Betrag mit niedriger Sicherheit
    übernommen, wenn die Seite die Einheit nennt.
    """
    scale = scale_from_text(text)
    lines_out: list[dict] = []
    stellen: list[dict] = []
    einzelplan = ""
    kapitel = ""
    sonder = ""
    soll_year = year
    ist_year: int | None = None
    header_seen = False
    stellen_mode = False

    current: dict | None = None

    def emit(record: dict, amounts: list[Decimal], name: str) -> None:
        if not name or not re.search(r"[A-Za-zÄÖÜäöüß]{4,}", name):
            return
        entity = sonder or kapitel or einzelplan
        level = "sondervermoegen" if sonder else "kapitel"
        parent = einzelplan
        io = ""
        choices: list[tuple[int, str, Decimal, str]] = []
        if header_seen and len(amounts) >= 3 and ist_year:
            choices.append((soll_year, "soll", amounts[0], "medium"))
            choices.append((ist_year, "ist", amounts[2], "medium"))
        elif scale != "unbekannt" and amounts:
            choices.append((year, stage, amounts[0], "low"))
        else:
            return
        for row_year, row_stage, amount, confidence in choices:
            used_scale = scale if scale != "unbekannt" else "tausend" if header_seen else scale
            if used_scale == "unbekannt":
                continue
            euro = to_eur(amount, used_scale)
            if euro is None or abs(euro) > _ABSURD_EUR:
                continue
            note = ""
            if confidence == "low":
                note = "Erster Betrag der Zeile, Spaltenzuordnung unsicher."
            elif row_stage == "ist":
                note = "Ist-Spalte im Haushaltsplan, nicht die Haushaltsrechnung."
            lines_out.append(
                line_from_amount(
                    amount=amount,
                    scale=used_scale,
                    jurisdiction=jurisdiction,
                    year=row_year,
                    stage=row_stage,
                    entity=entity,
                    parent_entity=parent,
                    entity_level_name=level,
                    einzelplan=einzelplan,
                    einzelplan_name=einzelplan,
                    kapitel=kapitel,
                    kapitel_name=kapitel,
                    titel=record["titel"],
                    titel_name=clean_name(name),
                    funktion=record.get("funktion", ""),
                    io=io,
                    extraction=extraction,
                    confidence=confidence if scale != "unbekannt" or header_seen else "low",
                    source_url=source_url,
                    source_sha256=source_sha256,
                    source_file=source_file,
                    license_name=license_name,
                    notes=note,
                )
            )

    def clean_name(value: str) -> str:
        value = re.sub(r"\s+", " ", value).strip(" -|")
        return value[:400]

    def close() -> None:
        nonlocal current
        if not current:
            return
        emit(current, list(current["amounts"]), " ".join(current["name_parts"]))
        current = None

    for raw_line in text.splitlines():
        line = raw_line.strip().strip("|").strip()
        if not line or _PAGE_LINE.match(line):
            continue
        if _STELLEN_PAGE.search(line):
            stellen_mode = True
        if "Soll" in line and "20" in line:
            solls = _SOLL.findall(line)
            ists = _IST.findall(line)
            if solls:
                soll_year = int(solls[0])
                header_seen = "1 000" in line or "1.000" in line or scale_from_text(line) == "tausend"
                if scale == "unbekannt" and header_seen:
                    scale = "tausend"
            if ists:
                ist_year = int(ists[0])
        sonder_match = _SONDER.search(line)
        if sonder_match:
            sonder = clean(sonder_match.group(1))
        epl_match = _EINZELPLAN.search(line)
        if epl_match:
            einzelplan = epl_match.group(1)
        kap_match = _KAPITEL.search(line)
        if kap_match and not kap_match.group(1).startswith("20"):
            kapitel = kap_match.group(1)
        pair = _KAPITEL_PAIR.match(line)
        if pair:
            kapitel = pair.group(1) + pair.group(2)
            einzelplan = einzelplan or pair.group(1)
        titel_match = _TITEL_LINE.match(line)
        if titel_match:
            close()
            current = {
                "titel": titel_match.group(1) + titel_match.group(2),
                "funktion": "",
                "name_parts": [],
                "amounts": [],
            }
            continue
        if current and _FUNCTION_LINE.match(line) and not current["funktion"]:
            current["funktion"] = _FUNCTION_LINE.match(line).group(1)
            continue
        if current:
            text_only, tokens = split_text_and_amounts(line)
            letters = _letters(text_only)
            if tokens and len(letters) < 4:
                current["amounts"] = tokens
                close()
                continue
            if tokens and letters:
                cleaned = re.sub(r"\s+", " ", text_only).strip(" -")
                if cleaned:
                    current["name_parts"].append(cleaned)
                current["amounts"] = tokens
                close()
                continue
            if letters and len(line) < 240 and not line.lower().startswith("erläuter"):
                current["name_parts"].append(line)
                continue
        if stellen_mode:
            stellen.extend(_stellen_from_line(line, jurisdiction, year, stage, einzelplan, kapitel, source_url, source_sha256, source_file))
        same_line = _same_line_titel(
            line, scale, jurisdiction, year, stage, einzelplan, kapitel, sonder,
            source_url, source_sha256, source_file, license_name, extraction,
        )
        if same_line:
            lines_out.append(same_line)
            continue
        inline = _inline_titel(line, scale, jurisdiction, year, stage, einzelplan, kapitel, sonder, source_url, source_sha256, source_file, license_name, extraction)
        if inline:
            lines_out.append(inline)
    close()
    status = f"{len(lines_out)} PDF-Zeilen, {len(stellen)} Stellen, Einheit {scale}"
    return lines_out, stellen, status


def _same_line_titel(
    line: str,
    scale: str,
    jurisdiction: str,
    year: int,
    stage: str,
    einzelplan: str,
    kapitel: str,
    sonder: str,
    source_url: str,
    source_sha256: str,
    source_file: str,
    license_name: str,
    extraction: str,
) -> dict | None:
    """Titel, Funktion und Beträge in einer Zeile, wie in den Thüringer Einzelplänen.

    Die letzte Zahl ist der Ansatz des Planjahres. Ohne genannte Einheit bleibt
    die Zeile draußen.
    """
    match = _TITEL_SAME_LINE.match(line)
    # Nur volle Euro. In Tausend gedruckte Zeilen zerlegt der Betrags-Splitter
    # anders, und ein letzter Restbetrag wäre der falsche Ansatz.
    if not match or scale != "euro":
        return None
    if "verpflicht" in line.lower():
        return None
    name, amounts = split_text_and_amounts(match.group(4))
    name = re.sub(r"\s+", " ", name).strip(" .-")
    # Drei Spalten, Bezeichnung ohne Ziffern. Sonst ist der letzte Betrag
    # oft eine Verpflichtungsermächtigung oder eine Zahl aus dem Text.
    if len(amounts) != 3 or re.search(r"\d", name) or not re.search(r"[A-Za-zÄÖÜäöüß]{4,}", name):
        return None
    if any(abs(amount) > Decimal("5000000000") for amount in amounts):
        return None
    euro = to_eur(amounts[-1], scale)
    if euro is None or abs(euro) > _ABSURD_EUR:
        return None
    return line_from_amount(
        amount=amounts[-1],
        scale=scale,
        jurisdiction=jurisdiction,
        year=year,
        stage=stage,
        entity=sonder or kapitel or einzelplan,
        parent_entity=einzelplan,
        entity_level_name="sondervermoegen" if sonder else "kapitel",
        einzelplan=einzelplan,
        einzelplan_name=einzelplan,
        kapitel=kapitel,
        kapitel_name=kapitel,
        titel=match.group(1) + match.group(2),
        titel_name=name[:400],
        funktion=match.group(3),
        io=io_from_titel(match.group(1) + match.group(2)),
        extraction=extraction,
        confidence="medium",
        source_url=source_url,
        source_sha256=source_sha256,
        source_file=source_file,
        license_name=license_name,
        notes="Titel und Betrag stehen in einer Zeile, übernommen ist der letzte Betrag.",
    )


def _inline_titel(
    line: str,
    scale: str,
    jurisdiction: str,
    year: int,
    stage: str,
    einzelplan: str,
    kapitel: str,
    sonder: str,
    source_url: str,
    source_sha256: str,
    source_file: str,
    license_name: str,
    extraction: str,
) -> dict | None:
    match = _TITEL_INLINE.search(line)
    if not match or scale == "unbekannt":
        return None
    if re.search(r"bgbl|artikel|absatz|gesetz", line, re.IGNORECASE):
        return None
    name, amounts = split_text_and_amounts(line)
    if not amounts:
        return None
    name = name[: match.start()] + " " + name[match.end() :] if match.start() < len(name) else name
    name = re.sub(r"\s+", " ", name).strip(" -")
    if not re.search(r"[A-Za-zÄÖÜäöüß]{4,}", name):
        return None
    euro = to_eur(amounts[-1], scale)
    if euro is None or abs(euro) > _ABSURD_EUR:
        return None
    return line_from_amount(
        amount=amounts[-1],
        scale=scale,
        jurisdiction=jurisdiction,
        year=year,
        stage=stage,
        entity=sonder or kapitel or einzelplan,
        parent_entity=einzelplan,
        entity_level_name="sondervermoegen" if sonder else "kapitel",
        einzelplan=einzelplan,
        einzelplan_name=einzelplan,
        kapitel=kapitel,
        kapitel_name=kapitel,
        titel=match.group(1),
        titel_name=name[:400],
        extraction=extraction,
        confidence="low",
        source_url=source_url,
        source_sha256=source_sha256,
        source_file=source_file,
        license_name=license_name,
        notes="Einzeilige PDF-Zeile, letzter Betrag.",
    )


def _stellen_from_line(
    line: str,
    jurisdiction: str,
    year: int,
    stage: str,
    einzelplan: str,
    kapitel: str,
    source_url: str,
    source_sha256: str,
    source_file: str,
) -> list[dict]:
    found = _BESOLDUNG.search(line)
    if not found:
        return []
    numbers = re.findall(r"\d+(?:,\d+)?", line[found.end() :])
    if not numbers:
        return []
    anzahl = parse_amount(numbers[0])
    if anzahl is None or anzahl > 100000:
        return []
    return [
        {
            "jurisdiction": jurisdiction,
            "year": year,
            "stage": stage,
            "entity": kapitel,
            "parent_entity": einzelplan,
            "einzelplan": einzelplan,
            "kapitel": kapitel,
            "stellenart": "Stelle",
            "besoldung": re.sub(r"\s+", "", found.group(1)).upper(),
            "anzahl": float(anzahl),
            "page": None,
            "extraction": "pdf",
            "confidence": "low",
            "source_url": source_url,
            "source_sha256": source_sha256,
            "source_file": source_file,
            "notes": "Nur übernommen, weil die Seite einen Stellenplan nennt.",
        }
    ]


def parse_pdf_file(
    path: Path,
    *,
    jurisdiction: str,
    year: int,
    stage: str,
    source_url: str,
    source_sha256: str,
    license_name: str,
) -> tuple[list[dict], list[dict], str]:
    parts: list[str] = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            parts.append(page.extract_text() or "")
    return parse_plan_text(
        "\n".join(parts),
        jurisdiction=jurisdiction,
        year=year,
        stage=stage,
        source_url=source_url,
        source_sha256=source_sha256,
        source_file=str(path),
        license_name=license_name,
        extraction="pdf",
    )
