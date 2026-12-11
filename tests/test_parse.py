"""Parser und Zusammenführung ohne Netz."""

import json
from decimal import Decimal
from pathlib import Path

import pandas as pd
from fpdf import FPDF

from haushalte.build import _dedupe
from haushalte.money import detect_scale, parse_amount, to_eur
from haushalte.parse_bund import parse_bund_csv
from haushalte.parse_pdf import parse_pdf_file, parse_plan_text
from haushalte.schema import budget_frame

FIXTURES = Path(__file__).parent / "fixtures"
PLAN = """
Einzelplan 01
Überblick zum Kapitel 0101 Soll 2024 1 000 € Soll 2023 1 000 € Ist 2022 1 000 €
421 01
-011
Bezuege des Bundespraesidenten 260 250 248
"""


def test_amount_sequence_splits_columns() -> None:
    from haushalte.money import parse_amount_sequence

    assert parse_amount_sequence(["260", "250", "248"]) == [Decimal(260), Decimal(250), Decimal(248)]
    assert parse_amount_sequence(["387", "214", "000"]) == [Decimal(387_214_000)]
    assert parse_amount_sequence(["813", "000", "878", "000", "888", "524"]) == [
        Decimal(813_000),
        Decimal(878_000),
        Decimal(888_524),
    ]
    assert parse_amount_sequence(["17", "110", "000", "17", "350", "000", "15", "637", "395"]) == [
        Decimal(17_110_000),
        Decimal(17_350_000),
        Decimal(15_637_395),
    ]


def test_parse_amount_german() -> None:
    assert parse_amount("1.234,50") == Decimal("1234.50")
    assert parse_amount("17 110 000") == Decimal("17110000")
    assert parse_amount("-11 908 000") == Decimal("-11908000")
    assert parse_amount("–") is None
    assert to_eur(Decimal("260"), "tausend") == 260_000


def test_column_unit_beats_prose_billions() -> None:
    from haushalte.money import scale_from_text

    text = "Soll 2024 1 000 €\nDas Stammkapital beträgt 248,8 Mrd. €."
    assert scale_from_text(text) == "tausend"
    assert scale_from_text("Angaben in Mrd. €") == "milliarden"
    assert scale_from_text("Angaben in EUR") == "euro"
    assert scale_from_text("Tit. Zweckbestimmung Tsd. EUR") == "tausend"


def test_detect_scale_thousands() -> None:
    assert detect_scale([Decimal(v) for v in (10, 200, 1100, 5000, 90, 0)]) == "tausend"


def test_bund_csv_fixture() -> None:
    lines, note = parse_bund_csv(
        FIXTURES / "bund_sample.csv",
        year=2024,
        stage="soll",
        source_url="https://example.test/hh.csv",
        source_sha256="abc",
        license_name="Amtliches Werk (§ 5 UrhG)",
        scale="tausend",
    )
    assert "3 Titel" in note
    by_titel = {row["titel"]: row for row in lines}
    assert by_titel["42101"]["amount_eur"] == 260_000
    assert by_titel["42101"]["io"] == "A"
    assert by_titel["42101"]["confidence"] == "high"
    assert by_titel["68601"]["entity_level"] == "sondervermoegen"
    assert by_titel["68601"]["kapitel"] == "6092"


def test_plan_text_soll_and_ist() -> None:
    lines, stellen, note = parse_plan_text(
        PLAN,
        jurisdiction="bund",
        year=2024,
        stage="soll",
        source_url="https://example.test/epl.pdf",
        source_sha256="def",
        source_file="epl.pdf",
        license_name="Amtliches Werk (§ 5 UrhG)",
        extraction="pdf",
    )
    assert stellen == []
    assert "PDF-Zeilen" in note
    stages = {(row["stage"], row["year"]): row["amount_eur"] for row in lines}
    assert stages[("soll", 2024)] == 260_000
    assert stages[("ist", 2022)] == 248_000
    assert lines[0]["titel"] == "42101"


def test_pdf_fixture(tmp_path: Path) -> None:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=12)
    pdf.multi_cell(0, 8, "Angaben in 1.000 Euro\n42101 Bezuege des Bundespraesidenten 260")
    path = tmp_path / "plan.pdf"
    pdf.output(path)
    lines, _, _ = parse_pdf_file(
        path,
        jurisdiction="bund",
        year=2024,
        stage="soll",
        source_url="https://example.test/plan.pdf",
        source_sha256="ghi",
        license_name="Amtliches Werk (§ 5 UrhG)",
    )
    assert len(lines) == 1
    assert lines[0]["titel"] == "42101"
    assert lines[0]["amount_eur"] == 260_000
    assert lines[0]["extraction"] == "pdf"


def test_matrix_billion_euro_and_section(tmp_path: Path) -> None:
    import pandas as pd

    from haushalte.parse_matrix import parse_matrix

    frame = pd.DataFrame(
        [
            ["Finanzentwicklung", None, None],
            [None, 2024, 2025],
            ["Einnahmen", None, None],
            ["Beitragseinnahmen", 65.37, 72.45],
            ["davon", None, None],
            ["Beiträge für abhängig Beschäftigte", 38.81, 43.21],
            ["Ausgaben", None, None],
            ["Leistungsausgaben", 63.26, 70.42],
            ["Quelle: Bundesministerium für Gesundheit", None, None],
        ]
    )
    path = tmp_path / "pflege.xlsx"
    frame.to_excel(path, index=False, header=False)
    lines, note = parse_matrix(
        path,
        jurisdiction="pflege",
        year=2024,
        stage="ist",
        source_url="https://example.test/pflege.xlsx",
        source_sha256="abc",
        license_name="Amtliches Werk (§ 5 UrhG)",
        scale="milliarden",
        matrix={"year_row": 1, "entity": "Soziale Pflegeversicherung"},
    )
    assert "6 Übersichtszeilen" in note
    by_name = {(row["titel_name"], row["year"]): row for row in lines}
    beitrag = by_name[("Beitragseinnahmen", 2025)]
    assert beitrag["amount_eur"] == 72_450_000_000
    assert beitrag["io"] == "E"
    assert by_name[("Leistungsausgaben", 2024)]["io"] == "A"
    assert by_name[("Beiträge für abhängig Beschäftigte", 2024)]["io"] == "E"


def test_pdf_lines_require_titel_name_and_amount() -> None:
    from haushalte.pdf_collect import usable_lines

    kept, rejected = usable_lines(
        [
            {"titel": "421 01", "titel_name": "Bezuege", "amount_eur": 260000, "amount_scale": "tausend", "confidence": "medium"},
            {"titel": "", "titel_name": "Summe", "amount_eur": 1, "amount_scale": "euro", "confidence": "low"},
        ]
    )
    assert rejected == 1
    assert kept[0]["titel"] == "42101"
    assert kept[0]["extraction"] == "pdf"


def test_title_group_sets_direction() -> None:
    from haushalte.rows import io_from_titel

    assert io_from_titel("119") == "E"
    assert io_from_titel("421 01") == "A"
    assert io_from_titel("000") == ""
    assert io_from_titel("52") == "E"
    assert io_from_titel("01101") == "E"
    assert io_from_titel("93") == "E"


def test_year_column_splits_long_format(tmp_path: Path) -> None:
    from haushalte.parse_table import parse_table

    path = tmp_path / "berlin.csv"
    path.write_text(
        "Einzelplan;Einzelplanbezeichnung;Kapitel;Kapitelbezeichnung;Titel;Titelbezeichnung;Jahr;Betrag\n"
        "01;Abgeordnetenhaus;0101;Abgeordnetenhaus;42101;Bezuege;2022;1000\n"
        "01;Abgeordnetenhaus;0101;Abgeordnetenhaus;42101;Bezuege;2023;2000\n",
        encoding="utf-8",
    )
    lines, note = parse_table(
        path,
        jurisdiction="be",
        year=2022,
        stage="soll",
        source_url="https://example.test/be.csv",
        source_sha256="abc",
        license_name="CC BY",
        mapping={
            "columns": {"einzelplan": "Einzelplan", "kapitel": "Kapitel", "titel": "Titel", "titel_name": "Titelbezeichnung"},
            "year_column": "Jahr",
            "amount_column": "Betrag",
        },
        scale="euro",
    )
    assert "2 Zeilen" in note
    years = {row["year"]: row["amount_eur"] for row in lines}
    assert years[2022] == 1000
    assert years[2023] == 2000


def test_bund_api_title_is_euro(tmp_path: Path) -> None:
    from haushalte.parse_api import parse_bund_api

    payload = {
        "meta": {"year": 2021, "account": "expenses", "quota": "target"},
        "detail": {"id": "0101", "label": "0101 Bundespräsident", "tableLabel": "Titel"},
        "children": [
            {
                "id": "010142101",
                "budgetNumber": "0101 421 01 - 011",
                "label": "0101 421 01 Bezüge des Bundespräsidenten",
                "value": 255000.0,
            }
        ],
    }
    path = tmp_path / "api.jsonl"
    path.write_text(json.dumps(payload) + "\n", encoding="utf-8")
    lines, note = parse_bund_api(path, source_url="https://example.test/api", source_sha256="abc", license_name="Amtliches Werk (§ 5 UrhG)")
    assert "1 API" in note
    assert lines[0]["titel"] == "42101"
    assert lines[0]["kapitel"] == "0101"
    assert lines[0]["amount_eur"] == 255_000
    assert lines[0]["amount_scale"] == "euro"
    assert lines[0]["io"] == "A"
    assert lines[0]["funktion"] == "011"
    assert lines[0]["einzelplan_name"] == ""
    assert lines[0]["kapitel_name"] == "Bundespräsident"


def test_dedupe_keeps_sublines_and_later_nachtrag() -> None:
    shared = {
        "jurisdiction": "nw",
        "year": 2020,
        "stage": "nachtrag",
        "einzelplan": "10",
        "kapitel": "10",
        "titel": "119",
        "io": "E",
        "extraction": "xls",
        "confidence": "high",
    }
    rows = [
        {**shared, "titelgruppe": "1", "amount_eur": 1000, "titel_name": "A", "source_file": "HHP-2020N2R-Rohdaten.xls"},
        {**shared, "titelgruppe": "3", "amount_eur": 2500, "titel_name": "B", "source_file": "HHP-2020N2R-Rohdaten.xls"},
        {**shared, "titelgruppe": "1", "amount_eur": 1000, "titel_name": "A", "source_file": "HHP-2020N1R-Rohdaten.xls"},
        {**shared, "titelgruppe": "3", "amount_eur": 9000, "titel_name": "B", "source_file": "HHP-2020N1R-Rohdaten.xls"},
        {
            **shared,
            "parent_entity": "Mitte",
            "titelgruppe": "",
            "titel": "11934",
            "amount_eur": 1400,
            "titel_name": "Rueckzahlung",
            "source_file": "opendata.xlsx",
        },
        {
            **shared,
            "parent_entity": "Pankow",
            "titelgruppe": "",
            "titel": "11934",
            "amount_eur": 1400,
            "titel_name": "Rueckzahlung",
            "source_file": "opendata.xlsx",
        },
    ]
    kept, conflicts = _dedupe(budget_frame(rows))
    nachtrag = kept[kept["titel"] == "119"]
    assert set(nachtrag["titelgruppe"]) == {"1", "3"}
    assert set(nachtrag["source_file"]) == {"HHP-2020N2R-Rohdaten.xls"}
    bezirke = kept[kept["titel"] == "11934"]
    assert set(bezirke["parent_entity"]) == {"Mitte", "Pankow"}
    assert len(conflicts) == 1
    assert int(conflicts.iloc[0]["other_eur"]) == 9000


def test_rechnung_beats_ist_column_in_the_plan() -> None:
    shared = {
        "jurisdiction": "st",
        "year": 2020,
        "stage": "ist",
        "einzelplan": "01",
        "kapitel": "0101",
        "titel": "42201",
        "io": "A",
        "extraction": "pdf",
        "titel_name": "Bezuege",
    }
    rows = [
        {
            **shared,
            "confidence": "high",
            "amount_eur": 100_000,
            "source_file": "Haushaltsplan.pdf",
            "notes": "Ist-Spalte im Haushaltsplan, nicht die Haushaltsrechnung.",
        },
        {
            **shared,
            "confidence": "medium",
            "amount_eur": 250_000,
            "source_file": "Haushaltsrechnung.pdf",
            "notes": "",
        },
    ]
    kept, conflicts = _dedupe(budget_frame(rows))
    assert kept.iloc[0]["source_file"] == "Haushaltsrechnung.pdf"
    assert int(kept.iloc[0]["amount_eur"]) == 250_000
    assert len(conflicts) == 1


def test_dedupe_keeps_csv_and_records_conflict() -> None:
    rows = [
        {
            "jurisdiction": "bund",
            "year": 2024,
            "stage": "soll",
            "einzelplan": "01",
            "kapitel": "0101",
            "titel": "42101",
            "io": "A",
            "extraction": "csv",
            "confidence": "high",
            "amount_eur": 260_000,
            "titel_name": "Bezuege",
        },
        {
            "jurisdiction": "bund",
            "year": 2024,
            "stage": "soll",
            "einzelplan": "01",
            "kapitel": "0101",
            "titel": "42101",
            "io": "A",
            "extraction": "pdf",
            "confidence": "low",
            "amount_eur": 999_000,
            "titel_name": "Bezuege",
        },
    ]
    frame = budget_frame(rows)
    kept, conflicts = _dedupe(frame)
    assert len(kept) == 1
    assert int(kept.iloc[0]["amount_eur"]) == 260_000
    assert kept.iloc[0]["extraction"] == "csv"
    assert len(conflicts) == 1
    assert isinstance(conflicts, pd.DataFrame)


def test_amount_column_keeps_ist_apart_from_soll(tmp_path: Path) -> None:
    from haushalte.parse_table import parse_table

    path = tmp_path / "sh.csv"
    path.write_text(
        "EP;Kapitel;Titel;Zweckbestimmung;Ist 2021 T€;Soll 2022 T€;Ansatz 2023 T€\n"
        "01;0101;42101;Bezuege;10;20;30\n",
        encoding="utf-8",
    )
    lines, note = parse_table(
        path,
        jurisdiction="sh",
        year=2023,
        stage="soll",
        source_url="https://example.test/sh.csv",
        source_sha256="abc",
        license_name="Amtliches Werk (§ 5 UrhG)",
        mapping={
            "columns": {"einzelplan": 0, "kapitel": 1, "titel": 2, "titel_name": 3},
            "amounts": {2021: 4, 2022: 5, 2023: 6},
        },
        scale="tausend",
    )
    assert "3 Zeilen" in note
    by_year = {row["year"]: row for row in lines}
    assert by_year[2021]["stage"] == "ist"
    assert by_year[2021]["amount_eur"] == 10_000
    assert "nicht die Haushaltsrechnung" in by_year[2021]["notes"]
    assert by_year[2022]["stage"] == "soll"
    assert by_year[2023]["stage"] == "soll"
    assert by_year[2023]["amount_eur"] == 30_000


def test_build_drops_glued_pdf_and_unsigned_hessen() -> None:
    from haushalte.build import _apply_direction, _drop_absurd, _normalize_signed, _rows_for_sums, _sums

    glued = pd.DataFrame(
        [
            {
                "jurisdiction": "bund",
                "year": 2024,
                "stage": "soll",
                "einzelplan": "60",
                "kapitel": "0901",
                "titel": "57501",
                "titel_name": "Zinsen",
                "io": "A",
                "extraction": "pdf",
                "amount_eur": 2_322_097_702_940_000,
            },
            {
                "jurisdiction": "he",
                "year": 2026,
                "stage": "soll",
                "einzelplan": "1",
                "kapitel": "100",
                "titel": "52",
                "titel_name": "Erbschaftsteuer",
                "io": "A",
                "extraction": "csv",
                "amount_eur": 1_000,
            },
            {
                "jurisdiction": "he",
                "year": 2026,
                "stage": "soll",
                "einzelplan": "1",
                "kapitel": "100",
                "titel": "422",
                "titel_name": "Bezuege",
                "io": "A",
                "extraction": "csv",
                "amount_eur": -5_000,
            },
            {
                "jurisdiction": "he",
                "year": 2026,
                "stage": "soll",
                "einzelplan": "1",
                "kapitel": "100",
                "titel": "11",
                "titel_name": "Lohnsteuer",
                "io": "E",
                "extraction": "csv",
                "amount_eur": 8_000,
            },
            {
                "jurisdiction": "he",
                "year": 2026,
                "stage": "soll",
                "einzelplan": "1",
                "kapitel": "100",
                "titel": "972",
                "titel_name": "Globale Minderausgaben",
                "io": "A",
                "extraction": "csv",
                "amount_eur": 700,
            },
            {
                "jurisdiction": "he",
                "year": 2026,
                "stage": "soll",
                "einzelplan": "1",
                "kapitel": "100",
                "titel": "511",
                "titel_name": "Geschaeftsbedarf",
                "io": "A",
                "extraction": "pdf",
                "amount_eur": 9_000,
            },
            {
                "jurisdiction": "he",
                "year": 2026,
                "stage": "soll",
                "einzelplan": "1",
                "kapitel": "100",
                "titel": "111",
                "titel_name": "Steuern",
                "io": "E",
                "extraction": "pdf",
                "amount_eur": 9_000,
            },
        ]
    )
    kept, dropped = _drop_absurd(glued)
    assert dropped == 1
    assert set(kept["jurisdiction"]) == {"he"}
    directed = _apply_direction(kept)
    tax = directed[directed["titel"] == "52"].iloc[0]
    assert tax["io"] == "E"
    signed = _normalize_signed(directed)
    by_titel = {row.titel: int(row.amount_eur) for row in signed.itertuples()}
    assert by_titel["422"] == 5_000
    assert by_titel["11"] == 8_000
    assert by_titel["52"] == 1_000
    assert by_titel["972"] == -700
    assert by_titel["511"] == 9_000

    overview = pd.DataFrame(
        [
            {"jurisdiction": "drv", "year": 2024, "stage": "ist", "io": "A", "extraction": "xlsx", "titel_name": "Ausgaben insgesamt", "amount_eur": 100},
            {"jurisdiction": "drv", "year": 2024, "stage": "ist", "io": "A", "extraction": "xlsx", "titel_name": "Renten", "amount_eur": 80},
            {"jurisdiction": "drv", "year": 2024, "stage": "ist", "io": "A", "extraction": "xlsx", "titel_name": "nachrichtlich: Vermögen", "amount_eur": 40},
            {"jurisdiction": "unfall", "year": 2024, "stage": "ist", "io": "", "extraction": "csv", "titel_name": "000 bis 090 insgesamt", "amount_eur": 50},
            {"jurisdiction": "unfall", "year": 2024, "stage": "ist", "io": "", "extraction": "csv", "titel_name": "Renten an Versicherte", "amount_eur": 20},
        ]
    )
    summed = _sums(overview)
    drv = summed[summed["jurisdiction"] == "drv"].iloc[0]
    assert int(drv["summe_eur"]) == 100
    assert int(drv["zeilen"]) == 1
    unfall = summed[summed["jurisdiction"] == "unfall"].iloc[0]
    assert int(unfall["summe_eur"]) == 20
    assert len(_rows_for_sums(overview)) == 2


def test_bremen_haushaltsstelle_and_aggregat(tmp_path: Path) -> None:
    from haushalte.parse_table import parse_table

    path = tmp_path / "hb.csv"
    path.write_text(
        "PGR;Aggregat;Haushaltsstelle;Zweckbestimmung;FKZ;BKZ;FBZ;Anschlag 2024\n"
        "01.01.01;EINN.KONSU;0010.11904-9;Ablichtungen;011;010;;1.250,00\n"
        "07.01.01;AUSG.KONSU;0501.53220-6;Sachausgaben;042;501;;2.000,00\n",
        encoding="cp1252",
    )
    lines, note = parse_table(
        path,
        jurisdiction="hb",
        year=2024,
        stage="soll",
        source_url="https://example.test/hb.csv",
        source_sha256="abc",
        license_name="CC BY",
        mapping={
            "columns": {"haushaltsstelle": 2, "titel_name": 3, "funktion": 4, "io": 1},
            "amounts": {2024: 7},
        },
        scale="euro",
    )
    assert "2 Zeilen" in note
    by_titel = {row["titel"]: row for row in lines}
    assert by_titel["11904"]["io"] == "E"
    assert by_titel["11904"]["einzelplan"] == "00"
    assert by_titel["11904"]["kapitel"] == "0010"
    assert by_titel["11904"]["amount_eur"] == 1250
    assert by_titel["53220"]["io"] == "A"
    assert by_titel["53220"]["einzelplan"] == "05"
    assert by_titel["53220"]["kapitel"] == "0501"


def test_second_header_row_and_finanzposition(tmp_path: Path) -> None:
    from haushalte.parse_table import parse_table

    path = tmp_path / "bw.csv"
    path.write_text(
        ";;;;;;;in EUR\n"
        "Einzelplan;Name;Kapitel;Einnahmen/Ausgaben;Finanzposition;Zweck;Funktion;HH-Soll\n"
        "01;Landtag;0101;Einnahmen;0101.11901;Einnahmen aus Veroeffentlichungen;011;1000\n"
        "01;Landtag;0101;Ausgaben;0101.51101;Geschaeftsbedarf;011;2500\n",
        encoding="utf-8",
    )
    lines, note = parse_table(
        path,
        jurisdiction="bw",
        year=2026,
        stage="soll",
        source_url="https://example.test/bw.csv",
        source_sha256="abc",
        license_name="Amtliches Werk",
        mapping={
            "header": 1,
            "columns": {
                "einzelplan": 0,
                "einzelplan_name": 1,
                "kapitel": 2,
                "io": 3,
                "titel": 4,
                "titel_name": 5,
                "funktion": 6,
            },
            "amounts": {2026: 7},
        },
        scale="euro",
    )
    assert "2 Zeilen" in note
    by_titel = {row["titel"]: row for row in lines}
    assert by_titel["11901"]["io"] == "E"
    assert by_titel["11901"]["kapitel"] == "0101"
    assert by_titel["11901"]["amount_eur"] == 1000
    assert by_titel["51101"]["io"] == "A"
    assert by_titel["51101"]["einzelplan_name"] == "Landtag"


def test_thueringen_titel_and_amount_on_one_line() -> None:
    text = "\n".join(
        [
            "Einzelplan 11",
            "Kapitel 1101",
            "Angaben in EUR",
            "511 01 011 Geschäftsbedarf sowie Geräte 57.043 85.000 90.000",
            "518 01 011 Mieten und Pachten 19.500 1.881",
            "883 01 011 Verpflichtungsermächtigung: EUR Betrag: 0 0 45.000.000",
            "Summe HGr. 5: 9.008.763 8.821.600 9.929.800",
        ]
    )
    lines, _stellen, status = parse_plan_text(
        text,
        jurisdiction="th",
        year=2025,
        stage="soll",
        source_url="https://example.test/ep.pdf",
        source_sha256="abc",
        source_file="ep.pdf",
        license_name="Amtliches Werk",
    )
    assert len(lines) == 1
    assert "1 PDF-Zeilen" in status
    assert lines[0]["titel"] == "51101"
    assert lines[0]["funktion"] == "011"
    assert lines[0]["kapitel"] == "1101"
    assert lines[0]["amount_eur"] == 90_000
    assert lines[0]["io"] == "A"
