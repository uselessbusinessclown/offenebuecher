"""Sondervermögen, Personalausgaben und besetzte Stellen."""

from pathlib import Path

import pandas as pd

from haushalte.build import _mark_funds, _personal
from haushalte.parse_personalstand import parse_personalstand
from haushalte.personal import personal_art


def test_personal_groups_follow_the_title() -> None:
    assert personal_art("42201") == "beamte"
    assert personal_art("42301") == "soldaten"
    assert personal_art("42801") == "tarif"
    assert personal_art("42711") == "tarif"
    assert personal_art("41101") == "abgeordnete"
    assert personal_art("43101") == "versorgung"
    assert personal_art("44101") == "beihilfe"
    assert personal_art("46101") == "sonstige"
    assert personal_art("51101") == ""
    assert personal_art("52") == ""


def test_known_fund_chapters_are_marked_and_eu_funds_are_not() -> None:
    frame = pd.DataFrame(
        [
            {
                "jurisdiction": "bund",
                "kapitel": "6092",
                "kapitel_name": "Wirtschaftsplan",
                "entity": "",
                "entity_level": "kapitel",
            },
            {
                "jurisdiction": "bund",
                "kapitel": "1106",
                "kapitel_name": "Europäischer Fonds",
                "entity": "",
                "entity_level": "kapitel",
            },
            {
                "jurisdiction": "bw",
                "kapitel": "1201",
                "kapitel_name": "Sondervermögen Landesstraßen",
                "entity": "",
                "entity_level": "kapitel",
            },
            {
                "jurisdiction": "bund",
                "kapitel": "0901",
                "kapitel_name": "0901",
                "entity": "Digitale Infrastruktur",
                "entity_level": "sondervermoegen",
            },
            {
                "jurisdiction": "st",
                "kapitel": "1325",
                "kapitel_name": "Schuldenverwaltung",
                "entity": "Maßnahme des Sondervermögens Corona",
                "entity_level": "sondervermoegen",
            },
        ]
    )
    marked = _mark_funds(frame)
    assert marked.loc[0, "entity_level"] == "sondervermoegen"
    assert marked.loc[0, "entity"] == "Klima- und Transformationsfonds"
    assert marked.loc[1, "entity_level"] == "kapitel"
    assert marked.loc[2, "entity_level"] == "sondervermoegen"
    assert marked.loc[2, "entity"] == "Sondervermögen Landesstraßen"
    assert marked.loc[3, "entity_level"] == "kapitel"
    assert marked.loc[3, "entity"] == "0901"
    assert marked.loc[4, "entity_level"] == "kapitel"
    assert marked.loc[4, "entity"] == "Schuldenverwaltung"


def test_personal_sums_keep_detail_when_a_total_line_exists() -> None:
    rows = []
    for titel, amount, name in (
        ("42201", 100, "Bezüge der Beamten"),
        ("42801", 40, "Entgelte der Arbeitnehmer"),
        ("40000", 999, "Ausgaben insgesamt"),
    ):
        rows.append(
            {
                "jurisdiction": "bund",
                "year": 2024,
                "stage": "soll",
                "io": "A",
                "titel": titel,
                "titel_name": name,
                "amount_eur": amount,
                "entity_level": "kapitel",
                "einzelplan": "06",
                "einzelplan_name": "Inneres",
            }
        )
    art, ressort = _personal(pd.DataFrame(rows))
    by_art = dict(zip(art["personal_art"], art["summe_eur"], strict=True))
    assert by_art == {"beamte": 100, "tarif": 40}
    assert set(ressort["einzelplan"]) == {"06"}


def test_einzelplan_headcount_skips_the_breakdown(tmp_path: Path) -> None:
    frame = pd.DataFrame(
        [
            ["3.2 Beschäftigte am 30.06.2021 nach Einzelplänen", None, None, None, None, None],
            ["Epl.-Nr.", "Einzelplan", None, "Beschäftigte", "Beamte", "Arbeitnehmer"],
            ["01", "Bundespräsident", None, "240", "80", "165"],
            [None, "davon:", "Bundespräsidialamt", "200", "70", "130"],
        ]
    )
    path = tmp_path / "personalstand-2021.xlsx"
    frame.to_excel(path, sheet_name="3.2_S.1", header=False, index=False)
    rows = parse_personalstand(path, year=2021, source_url="https://example.test/p.xlsx", source_sha256="abc", license_name="DL")
    assert len(rows) == 2
    by_kind = {row["besoldung"]: row["anzahl"] for row in rows}
    assert by_kind == {"Beamte und Richter": 80, "Arbeitnehmer": 165}
    assert {row["einzelplan"] for row in rows} == {"01"}
    assert {row["stellenart"] for row in rows} == {"besetzt"}
    assert "keine genehmigten Planstellen" in rows[0]["notes"]


def test_later_reports_are_thousands_and_skip_the_hierarchy(tmp_path: Path) -> None:
    federal = pd.DataFrame(
        [
            ["74111", "30.06.2024", "Bundesbereich", "Insgesamt", "Beamte und Richter", "Insgesamt", "10.5"],
            ["74111", "30.06.2024", "Bundesbereich", "Insgesamt", "Arbeitnehmer", "Insgesamt", "4"],
            ["74111", "30.06.2024", "Bundesbereich", "03 Verteidigung", "Beamte und Richter", "Insgesamt", "9"],
            ["74111", "30.06.2024", "Bundesbereich", "Insgesamt", "Insgesamt", "Insgesamt", "14.5"],
        ],
        columns=[
            "Statistik_Code",
            "Stichtag",
            "Beschaeftigungsbereich",
            "Aufgabenbereich",
            "Dienst_Arbeitsverhaeltnis",
            "Geschlecht",
            "Anzahl_Beschaeftigte_in_1000",
        ],
    )
    area = pd.DataFrame(
        [
            ["30.06.2024", "Öffentlicher Dienst insgesamt", "Insgesamt", "Insgesamt", "Insgesamt", "5206"],
            ["30.06.2024", "kommunaler Bereich", "Insgesamt", "Beamte und Richter", "Insgesamt", "2"],
            ["30.06.2024", "Bundesbereich", "Insgesamt", "Beamte und Richter", "Insgesamt", "99"],
        ],
        columns=[
            "Stichtag",
            "Beschaeftigungsbereich",
            "Aufgabenbereich",
            "Dienst_Arbeitsverhaeltnis",
            "Geschlecht",
            "Anzahl_Beschaeftigte_in_1000",
        ],
    )
    path = tmp_path / "personalstand-2024.xlsx"
    with pd.ExcelWriter(path) as writer:
        federal.to_excel(writer, sheet_name="csv-74111-15", index=False)
        area.to_excel(writer, sheet_name="csv-74111-03", index=False)
    rows = parse_personalstand(path, year=2024, source_url="https://example.test/p.xlsx", source_sha256="abc", license_name="DL")
    by_key = {(row["jurisdiction"], row["besoldung"]): row["anzahl"] for row in rows}
    assert by_key[("bund", "Beamte und Richter")] == 10500
    assert by_key[("bund", "Arbeitnehmer")] == 4000
    assert by_key[("kommunal", "Beamte und Richter")] == 2000
    assert all(row["jurisdiction"] != "bund" or row["anzahl"] != 99000 for row in rows)
    assert all("1.000" in row["notes"] for row in rows)
