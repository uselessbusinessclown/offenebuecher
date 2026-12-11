"""Liegt eine Datei mit Meta-Angaben vor, wird sie in das gemeinsame Schema gelesen."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from haushalte.authorities import parse_abbreviations, parse_addresses
from haushalte.fetch import load_sources
from haushalte.parse_api import parse_bund_api
from haushalte.parse_bund import parse_bund_csv
from haushalte.parse_matrix import parse_matrix
from haushalte.parse_pdf import parse_pdf_file, parse_plan_text
from haushalte.parse_personalstand import parse_personalstand
from haushalte.parse_table import parse_table
from haushalte.paths import PARTIAL, RAW, ensure_dirs
from haushalte.rows import read_text, sha256_file
from haushalte.schema import budget_frame, documents_frame, gaps_frame, stellen_frame


def iter_meta(only: set[str] | None = None) -> list[tuple[Path, dict[str, Any]]]:
    found = []
    if not RAW.exists():
        return found
    for meta_path in sorted(RAW.rglob("*.meta.yaml")):
        meta = yaml.safe_load(meta_path.read_text(encoding="utf-8")) or {}
        if only and meta.get("jurisdiction") not in only:
            continue
        data_path = Path(str(meta_path).removesuffix(".meta.yaml"))
        if data_path.exists():
            found.append((data_path, meta))
    return found


def parse_stored(only: set[str] | None = None) -> dict[str, int]:
    ensure_dirs()
    grouped: dict[str, dict[str, list]] = {}
    for source in load_sources(only):
        jurisdiction = str(source.get("id") or "")
        if not jurisdiction:
            continue
        bucket = grouped.setdefault(jurisdiction, {"lines": [], "stellen": [], "docs": [], "gaps": []})
        for gap in source.get("gaps") or []:
            bucket["gaps"].append(
                {
                    "jurisdiction": jurisdiction,
                    "year": gap.get("year"),
                    "stage": gap.get("stage") or "",
                    "reason": gap.get("reason") or "",
                    "url": gap.get("url") or "",
                }
            )
    for path, meta in iter_meta(only):
        jurisdiction = str(meta.get("jurisdiction") or "unbekannt")
        bucket = grouped.setdefault(jurisdiction, {"lines": [], "stellen": [], "docs": [], "gaps": []})
        digest = meta.get("sha256") or sha256_file(path)
        parser = meta.get("parser") or "tabular"
        year = int(meta["year"]) if meta.get("year") not in (None, "") else None
        stage = str(meta.get("stage") or "soll")
        license_name = str(meta.get("license") or "")
        url = str(meta.get("url") or "")
        notes = ""
        status = "ok"
        row_count = 0
        try:
            if parser == "bund_api":
                lines, notes = parse_bund_api(
                    path,
                    source_url=url,
                    source_sha256=digest,
                    license_name=license_name,
                )
                bucket["lines"].extend(lines)
                row_count = len(lines)
                status = "ok" if lines else "failed"
            elif parser == "bund_csv":
                lines, notes = parse_bund_csv(
                    path,
                    year=year or 0,
                    stage=stage,
                    source_url=url,
                    source_sha256=digest,
                    license_name=license_name,
                    scale=meta.get("scale"),
                )
                bucket["lines"].extend(lines)
                row_count = len(lines)
            elif parser == "matrix":
                lines, notes = parse_matrix(
                    path,
                    jurisdiction=jurisdiction,
                    year=year,
                    stage=stage,
                    source_url=url,
                    source_sha256=digest,
                    license_name=license_name,
                    matrix=meta.get("matrix") or {},
                    scale=meta.get("scale"),
                )
                bucket["lines"].extend(lines)
                row_count = len(lines)
                status = "ok" if lines else "failed"
            elif parser == "pdf":
                lines, stellen, notes = parse_pdf_file(
                    path,
                    jurisdiction=jurisdiction,
                    year=year or 0,
                    stage=stage,
                    source_url=url,
                    source_sha256=digest,
                    license_name=license_name,
                )
                bucket["lines"].extend(lines)
                bucket["stellen"].extend(stellen)
                row_count = len(lines)
                status = "ok" if lines else "partial"
            elif parser == "pdf_collect":
                row_count = int(meta.get("row_count") or 0)
                notes = str(meta.get("collect_notes") or "Titelzeilen stehen in der pdf_lines-Datei.")
                status = "ok" if row_count else "partial"
            elif parser == "pdf_text":
                lines, stellen, notes = parse_plan_text(
                    read_text(path),
                    jurisdiction=jurisdiction,
                    year=year or 0,
                    stage=stage,
                    source_url=url,
                    source_sha256=digest,
                    source_file=str(path),
                    license_name=license_name,
                    extraction="pdf",
                )
                bucket["lines"].extend(lines)
                bucket["stellen"].extend(stellen)
                row_count = len(lines)
                status = "partial" if lines else "failed"
            elif parser == "personalstand":
                stellen = parse_personalstand(
                    path,
                    year=year or 0,
                    source_url=url,
                    source_sha256=digest,
                    license_name=license_name,
                )
                bucket["stellen"].extend(stellen)
                row_count = len(stellen)
                notes = f"{row_count} besetzte Stellen, keine genehmigten Planstellen"
                status = "ok" if stellen else "partial"
            elif parser == "authorities_abbr":
                frame = parse_abbreviations(path, url)
                frame.to_parquet(PARTIAL / "authorities.abbr.parquet", index=False)
                row_count = len(frame)
                notes = f"{row_count} Abkürzungen"
            elif parser == "authorities_address":
                frame = parse_addresses(path, url)
                frame.to_parquet(PARTIAL / "authorities.address.parquet", index=False)
                row_count = len(frame)
                notes = f"{row_count} Anschriften"
            else:
                lines, notes = parse_table(
                    path,
                    jurisdiction=jurisdiction,
                    year=year,
                    stage=stage,
                    source_url=url,
                    source_sha256=digest,
                    license_name=license_name,
                    mapping={
                        "columns": meta.get("columns") or {},
                        "amounts": meta.get("amounts") or {},
                        "year_column": meta.get("year_column"),
                        "amount_column": meta.get("amount_column"),
                        "sheet": meta.get("sheet"),
                        "header": meta.get("header"),
                    },
                    scale=meta.get("scale"),
                )
                bucket["lines"].extend(lines)
                row_count = len(lines)
                status = "ok" if lines else "failed"
        except Exception as exc:
            status = "failed"
            notes = str(exc)
            bucket["gaps"].append(
                {"jurisdiction": jurisdiction, "year": year, "stage": stage, "reason": notes, "url": url}
            )
        if status in {"failed", "partial"} and not any(g.get("url") == url for g in bucket["gaps"]):
            if status == "failed":
                bucket["gaps"].append(
                    {
                        "jurisdiction": jurisdiction,
                        "year": year,
                        "stage": stage,
                        "reason": notes or "keine Haushaltszeilen erkannt",
                        "url": url,
                    }
                )
        bucket["docs"].append(
            {
                "doc_id": digest[:16],
                "jurisdiction": jurisdiction,
                "year": year,
                "stage": stage,
                "url": url,
                "sha256": digest,
                "local_path": str(path),
                "format": path.suffix.lower().lstrip("."),
                "bytes": path.stat().st_size,
                "retrieved_at": str(meta.get("retrieved_at") or ""),
                "license": license_name,
                "parser": parser,
                "parse_status": status,
                "row_count": row_count,
                "notes": notes,
            }
        )
    counts = {}
    for jurisdiction, bucket in grouped.items():
        budget_frame(bucket["lines"]).to_parquet(PARTIAL / f"{jurisdiction}.budget_lines.parquet", index=False)
        stellen_frame(bucket["stellen"]).to_parquet(PARTIAL / f"{jurisdiction}.stellen.parquet", index=False)
        documents_frame(bucket["docs"]).to_parquet(PARTIAL / f"{jurisdiction}.documents.parquet", index=False)
        gaps_frame(bucket["gaps"]).to_parquet(PARTIAL / f"{jurisdiction}.gaps.parquet", index=False)
        counts[jurisdiction] = len(bucket["lines"])
    return counts
