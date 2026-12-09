"""Teilbestände zusammenführen, Summen prüfen, DuckDB und Coverage schreiben."""

from __future__ import annotations

import re
from pathlib import Path

import duckdb
import pandas as pd

from haushalte.authorities import match_authorities
from haushalte.paths import COVERAGE, DUCKDB, NORMALIZED, PARTIAL, ensure_dirs
from haushalte.rows import EXTRACTION_RANK, io_from_titel
from haushalte.schema import (
    AUTHORITY_COLUMNS,
    BUDGET_COLUMNS,
    DOCUMENT_COLUMNS,
    GAP_COLUMNS,
    MATCH_COLUMNS,
    STELLEN_COLUMNS,
    budget_frame,
)

_RANK = {"high": 3, "medium": 2, "low": 1}


def _read_many(pattern: str, columns: list[str]) -> pd.DataFrame:
    frames = []
    for path in sorted(PARTIAL.glob(pattern)):
        frame = pd.read_parquet(path)
        if not frame.empty:
            frames.append(frame)
    if not frames:
        return pd.DataFrame(columns=columns)
    return pd.concat(frames, ignore_index=True)


def _revision(path: object) -> int:
    """Höhere Nachtragsnummer gewinnt, wenn zwei Dateien dieselbe Titelzeile führen."""
    if path is None or pd.isna(path):
        return 0
    name = Path(str(path)).stem.lower()
    candidates = [int(value) for value in re.findall(r"n(?:hh)?(\d{1,2})(?!\d)", name)]
    candidates += [int(value) for value in re.findall(r"(\d{1,2})\s*er\s*n(?:hh)?", name)]
    candidates += [int(value) for value in re.findall(r"(\d{1,2})n(?:hh)(?!\d)", name)]
    if candidates:
        return max(candidates)
    if re.search(r"nachtrag|nhh", name):
        return 1
    return 0


def _dedupe(frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Behält jede Unterzeile einer Datei. Eine zweite Datei ersetzt sie nur, wenn sie dieselbe Titelzeile genauer führt."""
    empty_conflicts = pd.DataFrame(
        columns=["key", "year", "titel", "kept_extraction", "kept_eur", "other_extraction", "other_eur"]
    )
    if frame.empty:
        return frame, empty_conflicts
    work = frame.copy()
    work["_rank"] = work["extraction"].map(lambda value: EXTRACTION_RANK.get(str(value), 0))
    work["_conf"] = work["confidence"].map(lambda value: _RANK.get(str(value), 0))
    work["_rev"] = work["source_file"].map(_revision)
    work["_account"] = (
        ~work["notes"].fillna("").astype(str).str.contains("Ist-Spalte im Haushaltsplan")
    ).astype(int)
    work["_key"] = (
        work["jurisdiction"].fillna("").astype(str)
        + "|"
        + work["year"].fillna("").astype(str)
        + "|"
        + work["stage"].fillna("").astype(str)
        + "|"
        + work["einzelplan"].fillna("").astype(str)
        + "|"
        + work["kapitel"].fillna("").astype(str)
        + "|"
        + work["titel"].fillna("").astype(str)
        + "|"
        + work["io"].fillna("").astype(str)
    )
    work["_source"] = work["source_file"].fillna("").astype(str)
    missing = work["_source"].str.strip().eq("")
    work.loc[missing, "_source"] = "extraction:" + work.loc[missing, "extraction"].fillna("").astype(str)
    source_rank = (
        work.groupby(["_key", "_source"], sort=False)
        .agg(_rank=("_rank", "max"), _account=("_account", "max"), _conf=("_conf", "max"), _rev=("_rev", "max"))
        .reset_index()
        .sort_values(
            ["_key", "_rank", "_account", "_conf", "_rev", "_source"],
            ascending=[True, False, False, False, False, False],
        )
    )
    winners = source_rank.drop_duplicates("_key", keep="first")[["_key", "_source"]].rename(columns={"_source": "_winner"})
    work = work.merge(winners, on="_key", how="left")
    kept = work[work["_source"] == work["_winner"]].copy()
    others = work[work["_source"] != work["_winner"]].copy()
    conflicts_frame = empty_conflicts
    if not others.empty:
        known = kept.loc[kept["amount_eur"].notna(), ["_key", "amount_eur", "extraction"]].rename(
            columns={"amount_eur": "_kept_eur", "extraction": "_kept_extraction"}
        )
        compared = others.reset_index(drop=True).reset_index().merge(known, on="_key", how="left")
        compared["_delta"] = (compared["amount_eur"] - compared["_kept_eur"]).abs()
        closest = compared.groupby("index", sort=False)["_delta"].min()
        bad_index = closest[closest > 1000].index
        if len(bad_index):
            bad = compared[compared["index"].isin(bad_index)].drop_duplicates("index")
            conflicts_frame = pd.DataFrame(
                {
                    "key": bad["_key"].astype(str),
                    "year": bad["year"],
                    "titel": bad["titel"],
                    "kept_extraction": bad["_kept_extraction"].astype(str),
                    "kept_eur": bad["_kept_eur"].astype("int64"),
                    "other_extraction": bad["extraction"].astype(str),
                    "other_eur": bad["amount_eur"].astype("int64"),
                }
            )
    identity = ["_key", "parent_entity", "entity", "funktion", "titelgruppe", "titel_name", "amount_eur", "page", "source_sha256"]
    kept = kept.drop_duplicates(identity, keep="first")
    kept = kept.drop(columns=["_rank", "_conf", "_rev", "_account", "_key", "_source", "_winner"])
    kept["line_id"] = None
    refreshed = budget_frame(kept.to_dict(orient="records"))
    return refreshed, conflicts_frame


def _authorities() -> pd.DataFrame:
    frames = []
    for name in ("authorities.abbr.parquet", "authorities.address.parquet"):
        path = PARTIAL / name
        if path.exists():
            frames.append(pd.read_parquet(path))
    if not frames:
        return pd.DataFrame(columns=AUTHORITY_COLUMNS)
    combined = pd.concat(frames, ignore_index=True)
    return combined.drop_duplicates("authority_id")


def _read_budget() -> pd.DataFrame:
    frames = [
        _read_many("*.budget_lines.parquet", BUDGET_COLUMNS),
        _read_many("*.pdf_lines.parquet", BUDGET_COLUMNS),
    ]
    frames = [frame for frame in frames if not frame.empty]
    if not frames:
        return pd.DataFrame(columns=BUDGET_COLUMNS)
    return pd.concat(frames, ignore_index=True)


def build() -> dict[str, int]:
    ensure_dirs()
    budget = _read_budget()
    if not budget.empty:
        missing_io = budget["io"].fillna("").astype(str).str.strip().eq("")
        budget.loc[missing_io, "io"] = budget.loc[missing_io, "titel"].map(io_from_titel)
    budget, conflicts = _dedupe(budget)
    stellen = _read_many("*.stellen.parquet", STELLEN_COLUMNS)
    documents = _read_many("*.documents.parquet", DOCUMENT_COLUMNS)
    gaps = _read_many("*.gaps.parquet", GAP_COLUMNS)
    authorities = _authorities()
    matches = match_authorities(budget, authorities)

    budget.to_parquet(NORMALIZED / "budget_lines.parquet", index=False)
    stellen.to_parquet(NORMALIZED / "stellen.parquet", index=False)
    documents.to_parquet(NORMALIZED / "documents.parquet", index=False)
    gaps.to_parquet(NORMALIZED / "gaps.parquet", index=False)
    authorities.to_parquet(NORMALIZED / "authorities.parquet", index=False)
    matches.to_parquet(NORMALIZED / "authority_matches.parquet", index=False)
    conflicts.to_parquet(NORMALIZED / "amount_conflicts.parquet", index=False)

    sums = _sums(budget)
    sums.to_parquet(NORMALIZED / "sum_checks.parquet", index=False)
    _duckdb(budget, stellen, documents, gaps, authorities, matches, sums)
    _coverage(budget, stellen, documents, gaps, authorities, matches, conflicts, sums)
    return {
        "budget_lines": len(budget),
        "stellen": len(stellen),
        "documents": len(documents),
        "authorities": len(authorities),
        "conflicts": len(conflicts),
    }


def _sums(budget: pd.DataFrame) -> pd.DataFrame:
    if budget.empty:
        return pd.DataFrame(columns=["jurisdiction", "year", "stage", "io", "extraction", "zeilen", "summe_eur"])
    work = budget.dropna(subset=["amount_eur"]).copy()
    if work.empty:
        return pd.DataFrame(columns=["jurisdiction", "year", "stage", "io", "extraction", "zeilen", "summe_eur"])
    grouped = (
        work.groupby(["jurisdiction", "year", "stage", "io", "extraction"], dropna=False)
        .agg(zeilen=("amount_eur", "size"), summe_eur=("amount_eur", "sum"))
        .reset_index()
    )
    grouped["summe_eur"] = grouped["summe_eur"].astype("int64")
    return grouped


def _duckdb(
    budget: pd.DataFrame,
    stellen: pd.DataFrame,
    documents: pd.DataFrame,
    gaps: pd.DataFrame,
    authorities: pd.DataFrame,
    matches: pd.DataFrame,
    sums: pd.DataFrame,
) -> None:
    if DUCKDB.exists():
        DUCKDB.unlink()
    connection = duckdb.connect(str(DUCKDB))
    try:
        for name, frame in (
            ("budget_lines", budget),
            ("stellen", stellen),
            ("documents", documents),
            ("gaps", gaps),
            ("authorities", authorities),
            ("authority_matches", matches),
            ("sum_checks", sums),
        ):
            connection.register("incoming", frame)
            connection.execute(f"CREATE TABLE {name} AS SELECT * FROM incoming")
            connection.unregister("incoming")
    finally:
        connection.close()


def _euro(value: int) -> str:
    return f"{value:,.0f}".replace(",", ".") + " Euro"


def _coverage(
    budget: pd.DataFrame,
    stellen: pd.DataFrame,
    documents: pd.DataFrame,
    gaps: pd.DataFrame,
    authorities: pd.DataFrame,
    matches: pd.DataFrame,
    conflicts: pd.DataFrame,
    sums: pd.DataFrame,
) -> None:
    lines = [
        "# Abdeckung der Haushaltsdaten",
        "",
        "Jede Summe ist die Addition der gespeicherten Titelzeilen. Sie ist nicht das politisch genannte Haushaltsvolumen, weil Verrechnungen, Tilgungen, Summenzeilen und leere Ansätze darin anders liegen als in der Übersicht eines Haushaltsgesetzes. Unterzeilen derselben Titelnummer, etwa Titelgruppen oder Berliner Bezirke, bleiben einzeln erhalten. Liegt dieselbe Titelzeile in einer späteren Nachtragsdatei noch einmal vor, gilt die höhere Nachtragsnummer und sonst die im Dateinamen spätere Fassung. Die Haushaltsrechnung behält den Vorzug vor der Ist-Spalte eines Haushaltsplans. Abweichende Beträge der anderen Datei stehen unter den Betragsabweichungen.",
        "",
        f"Haushaltszeilen: {len(budget)}. Stellenzeilen: {len(stellen)}. Dokumente: {len(documents)}. Behörden: {len(authorities)}. Zuordnungsvorschläge: {len(matches)}. Betragsabweichungen zwischen Quellen: {len(conflicts)}.",
        "",
        "## Zeilen je Gebiet",
        "",
    ]
    if budget.empty:
        lines.append("Noch keine Haushaltszeilen.")
    else:
        grouped = budget.groupby(["jurisdiction", "year", "stage", "extraction"], dropna=False).size().reset_index(name="zeilen")
        for _, row in grouped.sort_values(["jurisdiction", "year", "stage"]).iterrows():
            lines.append(
                f"- {row['jurisdiction']} {row['year']} {row['stage']} über {row['extraction']}: {int(row['zeilen'])} Zeilen"
            )
    lines.extend(["", "## Summen der Titelzeilen mit Eurobetrag", ""])
    if sums.empty:
        lines.append("Keine Eurobeträge.")
    else:
        for _, row in sums.sort_values(["jurisdiction", "year", "stage", "io"]).iterrows():
            lines.append(
                f"- {row['jurisdiction']} {row['year']} {row['stage']} {row['io'] or 'ohne Richtung'} ({row['extraction']}): {_euro(int(row['summe_eur']))} aus {int(row['zeilen'])} Zeilen"
            )
    lines.extend(["", "## Dokumente", ""])
    if documents.empty:
        lines.append("Keine Dokumente.")
    else:
        for _, row in documents.sort_values(["jurisdiction", "year"]).iterrows():
            lines.append(
                f"- {row['jurisdiction']} {row['year']} {row['stage']} {row['parser']}: {row['parse_status']}, {row['row_count']} Zeilen, {row['url']}"
            )
    lines.extend(["", "## Lücken", ""])
    if gaps.empty:
        lines.append("Keine erfasste Lücke. Was nie als amtliche Datei gefunden wurde, steht zusätzlich in den Notizen der Sammlung.")
    else:
        for _, row in gaps.iterrows():
            lines.append(f"- {row['jurisdiction']} {row['year']} {row['stage']}: {row['reason']} ({row['url']})")
    lines.extend(
        [
            "",
            "## Nicht enthalten",
            "",
            "- Gemeinden und Kreise, soweit sie nicht Teil des Landeshaushalts sind.",
            "- Eigene Haushalte einzelner Dienststellen, die nur als Kapitel der obersten Behörde erscheinen.",
            "- Interne Wirtschaftspläne einzelner Krankenkassen ohne zentrale amtliche Datei.",
            "- Prüfungsmitteilungen des Bundesrechnungshofs. Sie sind urheberrechtlich geschützt und werden nicht gespeichert.",
            "",
        ]
    )
    COVERAGE.write_text("\n".join(lines), encoding="utf-8")
