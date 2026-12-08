"""Kommandozeile: fetch, parse, build, coverage."""

from __future__ import annotations

import argparse
import json

from haushalte.build import build
from haushalte.fetch import fetch_sources
from haushalte.parse_run import parse_stored


def _only(value: str) -> set[str] | None:
    if not value:
        return None
    return {part.strip() for part in value.split(",") if part.strip()}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="haushalte", description="Öffentliche Haushalte seit 2020 sammeln.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    fetch = sub.add_parser("fetch", help="Quellen herunterladen")
    fetch.add_argument("--only", default="", help="Kommagetrennte Gebiets-IDs")
    parse = sub.add_parser("parse", help="Gespeicherte Dateien in das Schema lesen")
    parse.add_argument("--only", default="")
    sub.add_parser("build", help="Parquet, DuckDB, Summen und COVERAGE.md erzeugen")
    sub.add_parser("coverage", help="Wie build")
    args = parser.parse_args(argv)
    if args.cmd == "fetch":
        rows = fetch_sources(_only(args.only))
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return
    if args.cmd == "parse":
        counts = parse_stored(_only(args.only))
        print(json.dumps(counts, ensure_ascii=False, indent=2))
        return
    counts = build()
    print(json.dumps(counts, ensure_ascii=False, indent=2))
