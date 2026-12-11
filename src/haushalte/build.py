"""Teilbestände zusammenführen, Summen prüfen, DuckDB und Coverage schreiben."""

from __future__ import annotations

import re
from pathlib import Path

import duckdb
import pandas as pd

from haushalte.authorities import match_authorities
from haushalte.paths import COVERAGE, DUCKDB, NORMALIZED, PARTIAL, ensure_dirs
from haushalte.personal import personal_art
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
_ABSURD_EUR = 1_000_000_000_000
_STRUCTURED = {"csv", "xlsx", "xls", "ods", "api", "api-summe"}
_KAPITEL_PAD = {"be", "sn", "sh"}
# Kapitel des Bundeshaushalts, die den Wirtschaftsplan eines Sondervermögens oder Fonds tragen.
# 1106 bleibt draußen: das ist die Beteiligung an EU-Fonds, kein Sondervermögen des Bundes.
BUND_FUNDS = {
    "0690": "Versorgungsrücklage des Bundes",
    "0691": "Versorgungsfonds des Bundes",
    "1491": "Sondervermögen Bundeswehr",
    "1790": "Sondervermögen Kinderbetreuungsausbau",
    "1791": "Sondervermögen Ganztägige Betreuung",
    "6091": "Investitions- und Tilgungsfonds",
    "6092": "Klima- und Transformationsfonds",
    "6093": "Sondervermögen Infrastruktur und Klimaneutralität",
    "6094": "Fonds nach § 5 Mauergrundstücksgesetz",
    "6095": "Aufbauhilfefonds",
    "6096": "Kommunalinvestitionsförderungsfonds",
    "6097": "Sondervermögen Digitale Infrastruktur",
    "6098": "Aufbauhilfe 2021",
    "6099": "Wirtschaftsstabilisierungsfonds",
}
_FUND_COLUMNS = ["jurisdiction", "year", "stage", "kapitel", "name", "io", "zeilen", "summe_eur"]
_PERSONAL_COLUMNS = ["jurisdiction", "year", "stage", "personal_art", "zeilen", "summe_eur"]
_RESSORT_COLUMNS = [
    "jurisdiction",
    "year",
    "stage",
    "einzelplan",
    "einzelplan_name",
    "personal_art",
    "zeilen",
    "summe_eur",
]
_ART_LABEL = {
    "beamte": "Beamte",
    "soldaten": "Soldaten",
    "tarif": "Tarifbeschäftigte",
    "abgeordnete": "Abgeordnete",
    "versorgung": "Versorgung",
    "beihilfe": "Beihilfe",
    "sonstige": "sonstige Personalausgaben",
}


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


def _pad_code(value: object, width: int) -> str:
    text = "" if value is None or (isinstance(value, float) and pd.isna(value)) else str(value).strip()
    if text.isdigit() and len(text) < width:
        return text.zfill(width)
    return text


def _normalize_codes(frame: pd.DataFrame) -> pd.DataFrame:
    """Führende Nullen an Einzelplan und, wo die Jahre sie unterschiedlich führen, am Kapitel."""
    if frame.empty:
        return frame
    work = frame.copy()
    work["einzelplan"] = work["einzelplan"].map(lambda value: _pad_code(value, 2))
    pad = work["jurisdiction"].isin(_KAPITEL_PAD)
    work.loc[pad, "kapitel"] = work.loc[pad, "kapitel"].map(lambda value: _pad_code(value, 4))
    return work


def _apply_direction(frame: pd.DataFrame) -> pd.DataFrame:
    """Leere Richtung und ein- oder zweistellige Steuergruppen aus dem Gruppierungsplan."""
    if frame.empty:
        return frame
    work = frame.copy()
    digits = work["titel"].map(lambda value: re.sub(r"\D", "", "" if value is None else str(value)))
    inferred = digits.map(io_from_titel)
    current = work["io"].fillna("").astype(str).str.strip()
    short = digits.str.len().between(1, 2)
    work.loc[current.eq("") | short, "io"] = inferred[current.eq("") | short]
    return work


def _drop_absurd(frame: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Beträge über einer Billion Euro sind verklebte PDF-Spalten, kein Titel."""
    if frame.empty:
        return frame, 0
    amounts = pd.to_numeric(frame["amount_eur"], errors="coerce").abs()
    bad = amounts > _ABSURD_EUR
    return frame.loc[~bad.fillna(False)].copy(), int(bad.fillna(False).sum())


def _drop_pdf_outliers(frame: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """PDF-Betrag verwerfen, der denselben Titel in der Tabelle um ein Vielfaches übersteigt."""
    if frame.empty:
        return frame, 0
    work = frame.copy()
    work["_digits"] = work["titel"].map(lambda value: re.sub(r"\D", "", "" if value is None else str(value)))
    work["_abs"] = pd.to_numeric(work["amount_eur"], errors="coerce").abs()
    structured = work[work["extraction"].isin(_STRUCTURED) & work["_digits"].ne("")]
    if structured.empty:
        return frame, 0
    ceiling = (
        structured.groupby(["jurisdiction", "year", "stage", "_digits"], dropna=False)["_abs"].max().to_dict()
    )
    pdf = work["extraction"].isin({"pdf", "txt"})
    drop = []
    for is_pdf, jurisdiction, year, stage, digits, amount in zip(
        pdf,
        work["jurisdiction"],
        work["year"],
        work["stage"],
        work["_digits"],
        work["_abs"],
        strict=False,
    ):
        if not is_pdf or not digits:
            drop.append(False)
            continue
        limit = ceiling.get((jurisdiction, year, stage, digits))
        drop.append(limit is not None and pd.notna(amount) and amount > max(1_000_000_000, 20 * float(limit)))
    mask = pd.Series(drop, index=work.index)
    return frame.loc[~mask].copy(), int(mask.sum())


def _normalize_signed(frame: pd.DataFrame) -> pd.DataFrame:
    """Ausgaben negativ und Einnahmen positiv: der Betrag wird die Größe, Minderungen bleiben negativ."""
    if frame.empty:
        return frame
    work = frame.copy()
    work["_eur"] = pd.to_numeric(work["amount_eur"], errors="coerce")
    for _, index in work.groupby(["jurisdiction", "extraction"], dropna=False).groups.items():
        part = work.loc[index]
        expenses = part.loc[part["io"].eq("A"), "_eur"].dropna()
        revenues = part.loc[part["io"].eq("E"), "_eur"].dropna()
        expenses = expenses[expenses != 0]
        revenues = revenues[revenues != 0]
        if expenses.empty or revenues.empty or float(expenses.median()) >= 0 or float(revenues.median()) <= 0:
            continue
        euros = part["_eur"]
        direction = part["io"]
        agree = ((direction.eq("A") & euros.lt(0)) | (direction.eq("E") & euros.gt(0))).fillna(False).to_numpy()
        contradict = ((direction.eq("A") & euros.gt(0)) | (direction.eq("E") & euros.lt(0))).fillna(False).to_numpy()
        agree_idx = part.index[agree]
        contradict_idx = part.index[contradict]
        work.loc[agree_idx, "amount_eur"] = euros.loc[agree_idx].abs()
        work.loc[contradict_idx, "amount_eur"] = -euros.loc[contradict_idx].abs()
    return work.drop(columns=["_eur"])


def _detail_rows(budget: pd.DataFrame) -> pd.DataFrame:
    """Titelzeilen ohne gedruckte Summen. Anders als die Gebietssumme bleibt die Einzelzeile erhalten, auch wenn eine Übersicht „insgesamt“ existiert."""
    if budget.empty:
        return budget
    work = budget.dropna(subset=["amount_eur"]).copy()
    if work.empty:
        return work
    name = work["titel_name"].fillna("").astype(str)
    rollup = name.str.contains(r"(?i)insgesamt|nachrichtlich")
    aggregat = work["entity_level"].fillna("").eq("aggregat")
    return work.loc[~rollup & ~aggregat]


def _rows_for_sums(budget: pd.DataFrame) -> pd.DataFrame:
    """Summenzeilen nicht zu ihren Teilzeilen addieren.

    Gibt eine Übersicht „Einnahmen insgesamt“ oder „Ausgaben insgesamt“ vor, zählt nur sie.
    Sonst fallen Zeilen mit „insgesamt“ oder „nachrichtlich“ aus der Summe.
    """
    if budget.empty:
        return budget
    work = budget.dropna(subset=["amount_eur"]).copy()
    if work.empty:
        return work
    name = work["titel_name"].fillna("").astype(str).str.strip()
    work["_top"] = name.str.match(r"(?i)^(Einnahmen|Ausgaben) insgesamt\b")
    work["_rollup"] = name.str.contains(r"(?i)insgesamt|nachrichtlich")
    has_top = work.groupby(["jurisdiction", "year", "stage"], dropna=False)["_top"].transform("any")
    keep = (has_top & work["_top"]) | (~has_top & ~work["_rollup"])
    return work.loc[keep].drop(columns=["_top", "_rollup"])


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


def _mark_funds(frame: pd.DataFrame) -> pd.DataFrame:
    """Bekannte Fondskapitel und Kapitel mit Sondervermögen im Namen kennzeichnen."""
    if frame.empty:
        return frame
    work = frame.copy()
    kapitel = work["kapitel"].fillna("").astype(str)
    kap_name = work["kapitel_name"].fillna("").astype(str)
    known = work["jurisdiction"].astype(str).eq("bund") & kapitel.isin(BUND_FUNDS)
    named = kap_name.str.lower().str.contains("sonderverm", regex=False)
    work.loc[known, "entity_level"] = "sondervermoegen"
    work.loc[known, "entity"] = kapitel[known].map(BUND_FUNDS)
    work.loc[named & ~known, "entity_level"] = "sondervermoegen"
    work.loc[named & ~known, "entity"] = kap_name[named & ~known]
    # Ein Fondsname im PDF bleibt oft auf den folgenden Zeilen stehen, auch wenn das
    # Kapitel ein anderes ist. Ohne Kapitelnummer oder ohne „Sondervermögen“ im
    # Kapitelnamen ist das kein eigener Wirtschaftsplan.
    sticky = work["entity_level"].fillna("").eq("sondervermoegen") & ~known & ~named
    chapter = kap_name.str.strip()
    work.loc[sticky, "entity_level"] = "kapitel"
    work.loc[sticky & chapter.ne(""), "entity"] = chapter[sticky & chapter.ne("")]
    return work


def _fund_summary(budget: pd.DataFrame) -> pd.DataFrame:
    if budget.empty or "entity_level" not in budget.columns:
        return pd.DataFrame(columns=_FUND_COLUMNS)
    work = _detail_rows(budget)
    work = work[work["entity_level"].fillna("").eq("sondervermoegen")].copy()
    if work.empty:
        return pd.DataFrame(columns=_FUND_COLUMNS)
    work["name"] = work["entity"].fillna("").astype(str).str.strip()
    missing = work["name"].eq("")
    work.loc[missing, "name"] = work.loc[missing, "kapitel_name"].fillna("").astype(str).str.strip()
    work["kapitel"] = work["kapitel"].fillna("").astype(str)
    grouped = (
        work.groupby(["jurisdiction", "year", "stage", "kapitel", "name", "io"], dropna=False)
        .agg(zeilen=("amount_eur", "size"), summe_eur=("amount_eur", "sum"))
        .reset_index()
    )
    grouped["summe_eur"] = grouped["summe_eur"].round().astype("int64")
    return grouped[_FUND_COLUMNS]


def _personal(budget: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    empty_art = pd.DataFrame(columns=_PERSONAL_COLUMNS)
    empty_ressort = pd.DataFrame(columns=_RESSORT_COLUMNS)
    if budget.empty:
        return empty_art, empty_ressort
    work = _detail_rows(budget)
    if work.empty:
        return empty_art, empty_ressort
    work = work[work["io"].fillna("").eq("A")].copy()
    work["personal_art"] = work["titel"].map(personal_art)
    work = work[work["personal_art"].ne("")]
    if work.empty:
        return empty_art, empty_ressort
    art = (
        work.groupby(["jurisdiction", "year", "stage", "personal_art"], dropna=False)
        .agg(zeilen=("amount_eur", "size"), summe_eur=("amount_eur", "sum"))
        .reset_index()
    )
    art["summe_eur"] = art["summe_eur"].round().astype("int64")
    work["einzelplan"] = work["einzelplan"].fillna("").astype(str)
    work["_name"] = work["einzelplan_name"].fillna("").astype(str).str.strip()
    ressort = (
        work.groupby(["jurisdiction", "year", "stage", "einzelplan", "personal_art"], dropna=False)
        .agg(zeilen=("amount_eur", "size"), summe_eur=("amount_eur", "sum"))
        .reset_index()
    )
    names = (
        work.loc[work["_name"].ne("")]
        .sort_values("_name")
        .groupby(["jurisdiction", "year", "stage", "einzelplan", "personal_art"], dropna=False)["_name"]
        .agg(lambda series: max(series, key=len))
        .reset_index(name="einzelplan_name")
    )
    ressort = ressort.merge(
        names,
        how="left",
        on=["jurisdiction", "year", "stage", "einzelplan", "personal_art"],
    )
    ressort["einzelplan_name"] = ressort["einzelplan_name"].fillna("")
    ressort["summe_eur"] = ressort["summe_eur"].round().astype("int64")
    return art[_PERSONAL_COLUMNS], ressort[_RESSORT_COLUMNS]


def build() -> dict[str, int]:
    ensure_dirs()
    budget = _read_budget()
    budget = _normalize_codes(budget)
    budget = _apply_direction(budget)
    budget, absurd = _drop_absurd(budget)
    budget, outliers = _drop_pdf_outliers(budget)
    budget = _normalize_signed(budget)
    budget, conflicts = _dedupe(budget)
    budget = _mark_funds(budget)
    dropped = absurd + outliers
    stellen = _read_many("*.stellen.parquet", STELLEN_COLUMNS)
    documents = _read_many("*.documents.parquet", DOCUMENT_COLUMNS)
    gaps = _read_many("*.gaps.parquet", GAP_COLUMNS)
    authorities = _authorities()
    matches = match_authorities(budget, authorities)
    funds = _fund_summary(budget)
    personal, ressort = _personal(budget)

    budget.to_parquet(NORMALIZED / "budget_lines.parquet", index=False)
    stellen.to_parquet(NORMALIZED / "stellen.parquet", index=False)
    documents.to_parquet(NORMALIZED / "documents.parquet", index=False)
    gaps.to_parquet(NORMALIZED / "gaps.parquet", index=False)
    authorities.to_parquet(NORMALIZED / "authorities.parquet", index=False)
    matches.to_parquet(NORMALIZED / "authority_matches.parquet", index=False)
    conflicts.to_parquet(NORMALIZED / "amount_conflicts.parquet", index=False)
    funds.to_parquet(NORMALIZED / "sondervermoegen.parquet", index=False)
    personal.to_parquet(NORMALIZED / "personal_ausgaben.parquet", index=False)
    ressort.to_parquet(NORMALIZED / "personal_ressort.parquet", index=False)

    sums = _sums(budget)
    sums.to_parquet(NORMALIZED / "sum_checks.parquet", index=False)
    _duckdb(budget, stellen, documents, gaps, authorities, matches, sums, funds, personal, ressort)
    _coverage(
        budget,
        stellen,
        documents,
        gaps,
        authorities,
        matches,
        conflicts,
        sums,
        funds,
        personal,
        dropped,
    )
    return {
        "budget_lines": len(budget),
        "stellen": len(stellen),
        "documents": len(documents),
        "authorities": len(authorities),
        "conflicts": len(conflicts),
        "dropped": dropped,
        "sondervermoegen": len(funds),
        "personal": len(personal),
    }


def _sums(budget: pd.DataFrame) -> pd.DataFrame:
    if budget.empty:
        return pd.DataFrame(columns=["jurisdiction", "year", "stage", "io", "extraction", "zeilen", "summe_eur"])
    work = _rows_for_sums(budget)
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
    funds: pd.DataFrame,
    personal: pd.DataFrame,
    ressort: pd.DataFrame,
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
            ("sondervermoegen", funds),
            ("personal_ausgaben", personal),
            ("personal_ressort", ressort),
        ):
            connection.register("incoming", frame)
            connection.execute(f"CREATE TABLE {name} AS SELECT * FROM incoming")
            connection.unregister("incoming")
    finally:
        connection.close()


def _euro(value: int) -> str:
    return f"{value:,.0f}".replace(",", ".") + " Euro"


def _count(value: float) -> str:
    return f"{int(round(float(value))):,}".replace(",", ".")


def _stored_lines(budget: pd.DataFrame, jurisdiction: object, year: object, stage: object) -> int:
    if budget.empty:
        return 0
    try:
        wanted = int(year)
    except (TypeError, ValueError):
        return 0
    years = pd.to_numeric(budget["year"], errors="coerce")
    mask = (
        budget["jurisdiction"].astype(str).eq(str(jurisdiction))
        & budget["stage"].fillna("").astype(str).eq("" if stage is None or (isinstance(stage, float) and pd.isna(stage)) else str(stage))
        & years.eq(wanted)
    )
    return int(mask.sum())


def _coverage(
    budget: pd.DataFrame,
    stellen: pd.DataFrame,
    documents: pd.DataFrame,
    gaps: pd.DataFrame,
    authorities: pd.DataFrame,
    matches: pd.DataFrame,
    conflicts: pd.DataFrame,
    sums: pd.DataFrame,
    funds: pd.DataFrame,
    personal: pd.DataFrame,
    dropped: int = 0,
) -> None:
    lines = [
        "# Abdeckung der Haushaltsdaten",
        "",
        "Jede Summe ist die Addition der gespeicherten Titelzeilen ohne Summenzeilen. Sie ist nicht das politisch genannte Haushaltsvolumen, weil Verrechnungen, Tilgungen und leere Ansätze darin anders liegen als in der Übersicht eines Haushaltsgesetzes. Gibt eine Übersicht die Zeilen „Einnahmen insgesamt“ und „Ausgaben insgesamt“ vor, zählt nur sie. Sonst bleiben Zeilen mit „insgesamt“ oder „nachrichtlich“ aus der Summe. Unterzeilen derselben Titelnummer, etwa Titelgruppen oder Berliner Bezirke, bleiben einzeln erhalten. Liegt dieselbe Titelzeile in einer späteren Nachtragsdatei noch einmal vor, gilt die höhere Nachtragsnummer und sonst die im Dateinamen spätere Fassung. Die Haushaltsrechnung behält den Vorzug vor der Ist-Spalte eines Haushaltsplans. Abweichende Beträge der anderen Datei stehen unter den Betragsabweichungen.",
        "",
        "Sondervermögen, die als Kapitel im Haushalt stehen, bleiben in der Summe des Gebiets. Sie sind keine zusätzlichen Milliarden neben dem Haushalt. Nebenhaushalte mit eigener Datei, also Bundesagentur für Arbeit, Krankenversicherung, Rentenversicherung, Pflege und Unfallversicherung, sind eigene Gebiete. Ein Zuschuss des Bundes an diese Träger steht im Bundeshaushalt und noch einmal in deren Rechnung. Beide Ebenen sind brutto. Eine konsolidierte Gesamtrechnung, die Zahlungen zwischen staatlichen Einheiten herausrechnet, liegt nicht vor.",
        "",
        f"Haushaltszeilen: {len(budget)}. Stellenzeilen: {len(stellen)}. Dokumente: {len(documents)}. Behörden: {len(authorities)}. Zuordnungsvorschläge: {len(matches)}. Betragsabweichungen zwischen Quellen: {len(conflicts)}. Verworfene Ausreißer: {dropped}.",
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
            stored = _stored_lines(budget, row["jurisdiction"], row["year"], row["stage"])
            suffix = f" In der Tabelle stehen dazu {stored} Zeilen." if stored else ""
            lines.append(f"- {row['jurisdiction']} {row['year']} {row['stage']}: {row['reason']}{suffix} ({row['url']})")
    lines.extend(["", "## Sondervermögen im Haushalt", ""])
    lines.append(
        "Gezählt sind die Titelzeilen mit der Ebene sondervermoegen. Die Summe steckt schon in der Gebietssumme. "
        "Ausgewiesen ist der Haushaltsansatz oder der Ist-Betrag des Titels, nicht die Kreditermächtigung, "
        "nicht der aufgenommene Kredit und nicht der noch nicht verwendete Rest. "
        "Die Soll-Dateien 2020 und 2022 des Bundes enthalten die Fondskapitel in Einzelplan 60 nicht."
    )
    lines.append("")
    if funds.empty:
        lines.append("Keine gekennzeichneten Sondervermögen.")
    else:
        bund_funds = funds[funds["jurisdiction"].astype(str).eq("bund")]
        for _, row in bund_funds.sort_values(["year", "kapitel", "stage", "io"]).iterrows():
            lines.append(
                f"- bund {row['year']} {row['stage']} {row['kapitel']} {row['name']} {row['io'] or 'ohne Richtung'}: "
                f"{_euro(int(row['summe_eur']))} aus {int(row['zeilen'])} Zeilen"
            )
        other = funds[~funds["jurisdiction"].astype(str).eq("bund")]
        if not other.empty:
            folded = (
                other.groupby(["jurisdiction", "year", "stage", "io"], dropna=False)
                .agg(zeilen=("zeilen", "sum"), summe_eur=("summe_eur", "sum"))
                .reset_index()
            )
            for _, row in folded.sort_values(["jurisdiction", "year", "stage", "io"]).iterrows():
                lines.append(
                    f"- {row['jurisdiction']} {row['year']} {row['stage']} {row['io'] or 'ohne Richtung'}: "
                    f"{_euro(int(row['summe_eur']))} aus {int(row['zeilen'])} Zeilen in Sondervermögenskapiteln"
                )
    lines.extend(["", "## Personalausgaben der Hauptgruppe 4", ""])
    lines.append(
        "Abgeleitet aus der Titelnummer, nicht aus einem Stellenplan. "
        "422 sind Bezüge der Beamten, 423 Sold, 427 und 428 Entgelte der Tarifbeschäftigten, "
        "43 Versorgung, 44 Beihilfe. Die übrigen Gruppen der Hauptgruppe 4 stehen als sonstige Personalausgaben. "
        "Die Aufteilung nach Ressort liegt in personal_ressort."
    )
    lines.append("")
    if personal.empty:
        lines.append("Keine Personalausgaben erkannt.")
    else:
        for (jurisdiction, year, stage), part in personal.groupby(["jurisdiction", "year", "stage"], dropna=False):
            total = int(part["summe_eur"].sum())
            bits = [
                f"{_ART_LABEL.get(str(row['personal_art']), row['personal_art'])} {_euro(int(row['summe_eur']))}"
                for _, row in part.sort_values("personal_art").iterrows()
            ]
            lines.append(f"- {jurisdiction} {year} {stage}: {_euro(total)} ({'; '.join(bits)})")
    lines.extend(["", "## Besetzte Stellen", ""])
    lines.append(
        "Personen am 30. Juni aus der Personalstandstatistik, auf 5 gerundet. "
        "Das sind besetzte Stellen, keine genehmigten Planstellen. "
        "Ab 2022 nennt die Quelle die Anzahl in 1.000 Personen; gespeichert ist das Tausendfache. "
        "Berufs- und Zeitsoldaten stehen bei den Beamten und Richtern. "
        "2020 und 2021 sind nach Einzelplänen des Bundes gespeichert, danach nur die Summe des Beschäftigungsbereichs. "
        "Die Zeilen der Art besetzt dürfen addiert werden. Genehmigt und besetzt liegen nicht nebeneinander vor."
    )
    lines.append("")
    filled = stellen[stellen["stellenart"].fillna("").eq("besetzt")] if not stellen.empty and "stellenart" in stellen.columns else stellen.iloc[0:0]
    if filled.empty:
        lines.append("Keine besetzten Stellen.")
    else:
        grouped_staff = (
            filled.groupby(["jurisdiction", "year", "besoldung"], dropna=False)["anzahl"].sum().reset_index()
        )
        for _, row in grouped_staff.sort_values(["jurisdiction", "year", "besoldung"]).iterrows():
            lines.append(
                f"- {row['jurisdiction']} {int(row['year'])} {row['besoldung']}: {_count(row['anzahl'])} Personen"
            )
    lines.extend(
        [
            "",
            "## Nicht enthalten",
            "",
            "- Gemeinden und Kreise, soweit sie nicht Teil des Landeshaushalts sind. Die Personalstandstatistik nennt nur die Summe des kommunalen Personals, keinen Haushaltsplan.",
            "- Eigene Haushalte einzelner Dienststellen, die nur als Kapitel der obersten Behörde erscheinen.",
            "- Interne Wirtschaftspläne einzelner Krankenkassen ohne zentrale amtliche Datei.",
            "- Prüfungsmitteilungen des Bundesrechnungshofs. Sie sind urheberrechtlich geschützt und werden nicht gespeichert.",
            "- ERP-Sondervermögen und Bundeseisenbahnvermögen. Ihre Wirtschaftspläne liegen als PDF vor und nicht als Titelzeilen in den CSV-Dateien des Bundeshaushalts.",
            "- Ist-Beträge der Sondervermögen in der Haushaltsrechnung 2025. Die Datei antwortet mit HTTP 503. In den Soll-Dateien sind die Fondskapitel enthalten.",
            "- Kreditermächtigungen, tatsächlich aufgenommene Kredite und noch nicht verwendete Mittel der Sondervermögen. Die gespeicherten Beträge sind Ansätze und Ist-Ausgaben der Titel.",
            "- Genehmigte Planstellen und der Unterschied zwischen genehmigten und besetzten Stellen.",
            "- Empfänger von Fördermitteln, Zuwendungen und Aufträgen. Eine Verknüpfung wird nur gespeichert, wenn Empfänger und Haushaltstitel in derselben amtlichen Zeile stehen. Der Förderkatalog des Bundes und die Vergabebekanntmachungen enthalten diese Stelle nicht.",
            "",
        ]
    )
    COVERAGE.write_text("\n".join(lines), encoding="utf-8")
