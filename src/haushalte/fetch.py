"""Amtliche Dateien laden und mit Prüfsumme ablegen."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
import yaml

from haushalte.paths import RAW, SOURCES, ensure_dirs
from haushalte.rows import sha256_file

USER_AGENT = "haushalte-open-data/0.1 (oeffentliche Haushaltsdaten; +https://www.bundeshaushalt.de)"


def load_sources(only: set[str] | None = None) -> list[dict[str, Any]]:
    found = []
    for path in sorted(SOURCES.rglob("*.yaml")):
        document = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        document["_file"] = str(path)
        if only and document.get("id") not in only:
            continue
        found.append(document)
    return found


def _target(source: dict[str, Any], item: dict[str, Any]) -> Path:
    jurisdiction = source["id"]
    year = item.get("year") or "ohne-jahr"
    stage = item.get("stage") or "unbekannt"
    name = item.get("filename") or Path(item["url"].split("?", 1)[0]).name
    return RAW / jurisdiction / str(year) / stage / name


def _write_meta(path: Path, source: dict[str, Any], item: dict[str, Any], digest: str) -> None:
    meta = {
        "url": item["url"],
        "jurisdiction": source["id"],
        "year": item.get("year"),
        "stage": item.get("stage"),
        "parser": item.get("parser", source.get("parser", "tabular")),
        "license": source.get("license", ""),
        "sha256": digest,
        "scale": item.get("scale", source.get("scale")),
        "columns": item.get("columns") or source.get("columns") or {},
        "amounts": item.get("amounts") or source.get("amounts") or {},
        "year_column": item.get("year_column") or source.get("year_column"),
        "amount_column": item.get("amount_column") or source.get("amount_column"),
        "sheet": item.get("sheet", source.get("sheet")),
        "header": item.get("header", source.get("header")),
        "matrix": item.get("matrix") or source.get("matrix") or {},
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
    }
    if item.get("row_count") is not None:
        meta["row_count"] = item.get("row_count")
    if item.get("collect_notes"):
        meta["collect_notes"] = item.get("collect_notes")
    path.with_suffix(path.suffix + ".meta.yaml").write_text(
        yaml.safe_dump(meta, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )


def fetch_sources(only: set[str] | None = None) -> list[dict[str, Any]]:
    ensure_dirs()
    results = []
    headers = {"User-Agent": USER_AGENT, "Accept": "*/*"}
    with httpx.Client(headers=headers, follow_redirects=True, timeout=90) as client:
        for source in load_sources(only):
            for item in source.get("documents") or []:
                target = _target(source, item)
                target.parent.mkdir(parents=True, exist_ok=True)
                if target.exists() and target.stat().st_size > 0:
                    digest = sha256_file(target)
                    _write_meta(target, source, item, digest)
                    results.append({"id": source["id"], "url": item["url"], "status": "vorhanden", "path": str(target)})
                    continue
                try:
                    response = client.get(item["url"])
                except httpx.HTTPError as exc:
                    results.append({"id": source["id"], "url": item["url"], "status": "fehler", "detail": str(exc)})
                    continue
                content_type = response.headers.get("content-type", "")
                if response.status_code != 200 or "text/html" in content_type and target.suffix != ".html":
                    results.append(
                        {
                            "id": source["id"],
                            "url": item["url"],
                            "status": "abgewiesen",
                            "detail": f"HTTP {response.status_code}",
                        }
                    )
                    continue
                target.write_bytes(response.content)
                digest = sha256_file(target)
                _write_meta(target, source, item, digest)
                results.append({"id": source["id"], "url": item["url"], "status": "geladen", "path": str(target), "sha256": digest})
    log = RAW / "fetch-log.json"
    log.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    return results
