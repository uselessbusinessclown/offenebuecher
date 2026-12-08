"""Gemeinsames Spaltenschema für Haushaltszeilen, Stellen und Nachweise."""

from __future__ import annotations

import hashlib
from typing import Any

import pandas as pd
import pyarrow as pa

BUDGET_COLUMNS = [
    "line_id",
    "jurisdiction",
    "year",
    "stage",
    "entity",
    "parent_entity",
    "entity_level",
    "einzelplan",
    "einzelplan_name",
    "kapitel",
    "kapitel_name",
    "titelgruppe",
    "titelgruppe_name",
    "titel",
    "titel_name",
    "funktion",
    "io",
    "amount_raw",
    "amount_scale",
    "amount_eur",
    "page",
    "extraction",
    "confidence",
    "source_url",
    "source_sha256",
    "source_file",
    "license",
    "notes",
]

STELLEN_COLUMNS = [
    "stellen_id",
    "jurisdiction",
    "year",
    "stage",
    "entity",
    "parent_entity",
    "einzelplan",
    "kapitel",
    "stellenart",
    "besoldung",
    "anzahl",
    "page",
    "extraction",
    "confidence",
    "source_url",
    "source_sha256",
    "source_file",
    "notes",
]

DOCUMENT_COLUMNS = [
    "doc_id",
    "jurisdiction",
    "year",
    "stage",
    "url",
    "sha256",
    "local_path",
    "format",
    "bytes",
    "retrieved_at",
    "license",
    "parser",
    "parse_status",
    "row_count",
    "notes",
]

AUTHORITY_COLUMNS = [
    "authority_id",
    "name",
    "abbreviation",
    "jurisdiction",
    "level",
    "parent_name",
    "ressort",
    "address",
    "source_url",
    "match_method",
]

GAP_COLUMNS = ["jurisdiction", "year", "stage", "reason", "url"]

MATCH_COLUMNS = [
    "jurisdiction",
    "kapitel_name",
    "authority_name",
    "abbreviation",
    "score",
    "method",
]


def _stable_id(prefix: str, parts: list[Any]) -> str:
    blob = "|".join("" if p is None else str(p) for p in parts)
    return prefix + hashlib.sha256(blob.encode("utf-8")).hexdigest()[:20]


def budget_frame(rows: list[dict[str, Any]]) -> pd.DataFrame:
    normalized = []
    for row in rows:
        item = {key: row.get(key) for key in BUDGET_COLUMNS}
        item["line_id"] = item["line_id"] or _stable_id(
            "ln_",
            [
                item["jurisdiction"],
                item["year"],
                item["stage"],
                item["einzelplan"],
                item["kapitel"],
                item["titel"],
                item["io"],
                item["parent_entity"],
                item["entity"],
                item["funktion"],
                item["titelgruppe"],
                item["source_sha256"],
                item["page"],
                item["amount_raw"],
                item["titel_name"],
            ],
        )
        normalized.append(item)
    frame = pd.DataFrame(normalized, columns=BUDGET_COLUMNS)
    return _cast_budget(frame)


def stellen_frame(rows: list[dict[str, Any]]) -> pd.DataFrame:
    normalized = []
    for row in rows:
        item = {key: row.get(key) for key in STELLEN_COLUMNS}
        item["stellen_id"] = item["stellen_id"] or _stable_id(
            "st_",
            [item["jurisdiction"], item["year"], item["kapitel"], item["besoldung"], item["anzahl"], item["page"]],
        )
        normalized.append(item)
    frame = pd.DataFrame(normalized, columns=STELLEN_COLUMNS)
    if frame.empty:
        return frame
    frame["year"] = pd.to_numeric(frame["year"], errors="coerce").astype("Int32")
    frame["page"] = pd.to_numeric(frame["page"], errors="coerce").astype("Int32")
    frame["anzahl"] = pd.to_numeric(frame["anzahl"], errors="coerce")
    return frame


def documents_frame(rows: list[dict[str, Any]]) -> pd.DataFrame:
    frame = pd.DataFrame([{key: row.get(key) for key in DOCUMENT_COLUMNS} for row in rows], columns=DOCUMENT_COLUMNS)
    if frame.empty:
        return frame
    frame["year"] = pd.to_numeric(frame["year"], errors="coerce").astype("Int32")
    frame["bytes"] = pd.to_numeric(frame["bytes"], errors="coerce").astype("Int64")
    frame["row_count"] = pd.to_numeric(frame["row_count"], errors="coerce").astype("Int32")
    return frame


def gaps_frame(rows: list[dict[str, Any]]) -> pd.DataFrame:
    frame = pd.DataFrame([{key: row.get(key) for key in GAP_COLUMNS} for row in rows], columns=GAP_COLUMNS)
    if not frame.empty:
        frame["year"] = pd.to_numeric(frame["year"], errors="coerce").astype("Int32")
    return frame


def _cast_budget(frame: pd.DataFrame) -> pd.DataFrame:
    if frame.empty:
        return frame
    frame["year"] = pd.to_numeric(frame["year"], errors="coerce").astype("Int32")
    frame["page"] = pd.to_numeric(frame["page"], errors="coerce").astype("Int32")
    frame["amount_eur"] = pd.to_numeric(frame["amount_eur"], errors="coerce").astype("Int64")
    for key in BUDGET_COLUMNS:
        if key in {"year", "page", "amount_eur"}:
            continue
        frame[key] = frame[key].astype("string")
    return frame


BUDGET_ARROW = pa.schema(
    [
        ("line_id", pa.string()),
        ("jurisdiction", pa.string()),
        ("year", pa.int32()),
        ("stage", pa.string()),
        ("entity", pa.string()),
        ("parent_entity", pa.string()),
        ("entity_level", pa.string()),
        ("einzelplan", pa.string()),
        ("einzelplan_name", pa.string()),
        ("kapitel", pa.string()),
        ("kapitel_name", pa.string()),
        ("titelgruppe", pa.string()),
        ("titelgruppe_name", pa.string()),
        ("titel", pa.string()),
        ("titel_name", pa.string()),
        ("funktion", pa.string()),
        ("io", pa.string()),
        ("amount_raw", pa.string()),
        ("amount_scale", pa.string()),
        ("amount_eur", pa.int64()),
        ("page", pa.int32()),
        ("extraction", pa.string()),
        ("confidence", pa.string()),
        ("source_url", pa.string()),
        ("source_sha256", pa.string()),
        ("source_file", pa.string()),
        ("license", pa.string()),
        ("notes", pa.string()),
    ]
)
