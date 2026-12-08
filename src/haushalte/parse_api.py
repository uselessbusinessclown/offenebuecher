"""Titelzeilen aus der JSON-Antwort der Bundeshaushalt-API.

Die Beträge der API sind Euro, nicht Tausend Euro.
"""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

from haushalte.rows import clean, line_from_amount


def _responses(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        return []
    if text.startswith("["):
        data = json.loads(text)
        return data if isinstance(data, list) else [data]
    rows = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        rows.append(json.loads(line))
    return rows


def _name(label: str, id_prefix: str) -> str:
    text = clean(label)
    for token in (id_prefix, id_prefix[:4], id_prefix[:2]):
        if token and text.startswith(token):
            text = text[len(token) :].strip()
    return text


def parse_bund_api(
    path: Path,
    *,
    source_url: str,
    source_sha256: str,
    license_name: str,
) -> tuple[list[dict], str]:
    lines = []
    for payload in _responses(path):
        meta = payload.get("meta") or {}
        detail = payload.get("detail") or {}
        year = int(meta.get("year") or 0)
        account = str(meta.get("account") or "")
        quota = str(meta.get("quota") or "target")
        stage = "ist" if quota == "actual" else "soll"
        io = "A" if account == "expenses" else "E" if account == "income" else ""
        parent_id = str(detail.get("id") or "")
        parent_name = _name(str(detail.get("label") or ""), parent_id)
        table = str(detail.get("tableLabel") or "")
        for child in payload.get("children") or []:
            child_id = str(child.get("id") or "")
            if not child_id.isdigit() or child.get("value") is None:
                continue
            amount = Decimal(str(child["value"]))
            budget_number = str(child.get("budgetNumber") or "")
            funktion = ""
            if " - " in budget_number:
                funktion = budget_number.rsplit(" - ", 1)[-1].strip()
            if len(child_id) >= 9:
                einzelplan, kapitel, titel = child_id[:2], child_id[:4], child_id[4:9]
                level = "kapitel"
                extraction = "api"
                notes = ""
                confidence = "high"
            elif table == "Einzelplan" and len(child_id) == 2:
                einzelplan, kapitel, titel = child_id, "", ""
                level = "einzelplan"
                extraction = "api-summe"
                notes = "Einzelplansumme aus der Bundeshaushalt-API, keine Titelzeile."
                confidence = "high"
            else:
                continue
            entity = _name(str(child.get("label") or ""), child_id) or parent_name
            lines.append(
                line_from_amount(
                    amount=amount,
                    scale="euro",
                    jurisdiction="bund",
                    year=year,
                    stage=stage,
                    entity=entity,
                    parent_entity=parent_name,
                    entity_level_name=level,
                    einzelplan=einzelplan,
                    einzelplan_name=parent_name if level == "kapitel" else entity,
                    kapitel=kapitel,
                    kapitel_name=parent_name if level == "kapitel" else "",
                    titel=titel,
                    titel_name=entity if level == "kapitel" else "",
                    funktion=funktion,
                    io=io,
                    extraction=extraction,
                    confidence=confidence,
                    source_url=source_url
                    or f"https://www.bundeshaushalt.de/internalapi/budgetData?year={year}&account={account}&quota={quota}&unit=single&id={parent_id}",
                    source_sha256=source_sha256,
                    source_file=str(path),
                    license_name=license_name,
                    notes=notes,
                )
            )
    return lines, f"{len(lines)} API-Zeilen"
