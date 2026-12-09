# Saarland

Einzelpläne, Nachträge und Haushaltsrechnungen als PDF. saarland.de antwortet mit HTTP 403. Die Dateien stammen aus dem Wayback-Archiv, die amtliche Adresse steht in der Metadatei. Zeilen in `data/normalized/partial/sl.pdf_lines.parquet`. Die Datei `sl.budget_lines.parquet` ist unverändert.

Ein Jahr besteht aus den Einzelplänen, nicht nur aus Einzelplan 05. `Einzelplan_05a.pdf` und `Einzelplan_05b.pdf` für 2019/2020 sind bytegleich, die Titelzeilen stehen einmal. Im Doppelhaushalt 2026/2027 fehlen die Einzelpläne 02, 06, 08, 18 und 19 im Archiv.

Ansatzspalten sind in Euro, Ist-Spalten im Plan in Tausend Euro, sofern die Seite `TEUR` sagt. Eine Zahl mit Cent oder mit zwei Tausenderpunkten (`20.000.000`, `136.337.274,15`) ist in Euro geschrieben. Ist-Spalten im Plan tragen die Notiz „Ist-Spalte im Haushaltsplan, nicht die Haushaltsrechnung.“

Stichprobe:

- 2020 soll, Kapitel 0101, Titel 11901, Einnahmen aus Veröffentlichungen, 1.600 Euro, Seite 6.
- 2023 soll, Kapitel 0101, Titel 41101, Abgeordnetenentschädigung, 4.050.000 Euro, Seite 7.
- 2024 soll, Kapitel 0501, Titel 42101, Amtsbezüge des Ministers, 183.400 Euro, Seite 8.
- 2025 soll, Kapitel 0501, Titel 42101, Amtsbezüge des Ministers, 188.900 Euro, Seite 8.
- 2020 ist, Kapitel 0101, Titel 41101, Abgeordnetenentschädigung, 3.797.783,97 Euro, Seite 106, Vertrauen medium. Ist 2022 im Plan, derselbe Titel 42101, 174 tausend Euro, 174.000 Euro.

Die Ausgabesumme zählt Titel, deren Nummer mit 4 bis 9 beginnt. In der Haushaltsrechnung 2022 liegen darin Darlehen und Zuführungen an Sondervermögen, deshalb liegt die Summe über dem Soll. Nachträge enthalten nur die geänderten Titel.

| Jahr | Stadium | Zeilen | Einheit | Ausgabesumme EUR | Quelle |
| --- | --- | ---: | --- | ---: | --- |
| 2020 | soll | 2145 | euro | 4.538.625.084 | 15 Einzelpläne |
| 2020 | nachtrag | 21 | euro | -21.332.900 | https://www.saarland.de/SharedDocs/Downloads/DE/mfe/Nachtragshaushaltsplan2020/Nachtragshaushalt_2020.pdf?__blob=publicationFile&v=3 |
| 2020 | ist | 2304 | euro | 4.552.376.181 | https://www.saarland.de/SharedDocs/Downloads/DE/mfe/Haushaltsrechnungen/Haushaltsrechnung_2020.pdf?__blob=publicationFile&v=1 |
| 2021 | soll | 2500 | euro | 4.926.918.088 | 15 Einzelpläne |
| 2021 | ist | 35 | euro | 44.037.329 | 2 Einzelpläne |
| 2021 | ist | 1943 | tausend | 4.482.526.000 | 15 Einzelpläne |
| 2021 | ist | 2484 | euro | 4.793.663.978 | https://www.saarland.de/SharedDocs/Downloads/DE/mfe/Haushaltsrechnungen/Haushaltsrechnung_2021.pdf?__blob=publicationFile&v=1 |
| 2022 | soll | 2464 | euro | 4.937.430.869 | 15 Einzelpläne |
| 2022 | nachtrag | 28 | euro | 3.630.679.700 | https://www.saarland.de/SharedDocs/Downloads/DE/mfw/Haushaltsplan_2023_final/Nachtragshaushalt_2022/Nachtragshaushalt2022.pdf?__blob=publicationFile&v=1 |
| 2022 | ist | 30 | euro | -118.040.031 | 2 Einzelpläne |
| 2022 | ist | 1979 | tausend | 7.950.877.000 | 15 Einzelpläne |
| 2022 | ist | 2717 | euro | 11.277.187.988 | https://www.saarland.de/SharedDocs/Downloads/DE/mfw/Haushaltsrechnungen/Haushaltsrechnung_2022.pdf?__blob=publicationFile&v=2 |
| 2023 | soll | 2278 | euro | 5.030.539.217 | 15 Einzelpläne |
| 2023 | ist | 2470 | euro | 6.541.696.500 | https://www.saarland.de/SharedDocs/Downloads/DE/mfw/Haushaltsrechnungen/Haushaltsrechnung_2023.pdf?__blob=publicationFile&v=1 |
| 2024 | soll | 2342 | euro | 5.583.397.529 | 15 Einzelpläne |
| 2024 | ist | 23 | euro | 29.317.123 | 2 Einzelpläne |
| 2024 | ist | 1529 | tausend | 3.954.765.000 | 10 Einzelpläne |
| 2025 | soll | 2284 | euro | 5.753.776.371 | 15 Einzelpläne |
| 2026 | soll | 1826 | euro | 4.632.383.040 | 10 Einzelpläne |
| 2027 | soll | 1784 | euro | 4.469.603.084 | 10 Einzelpläne |

Weiterhin ohne Titelzeilen:

- 2023 nachtrag: zwei Seiten, keine Titelzeile. https://www.saarland.de/SharedDocs/Downloads/DE/mfw/Haushaltsplan_2024-2025_final/Nachtragshaushalt-2023.pdf?__blob=publicationFile&v=1
- 2024 und 2025 nachtrag: `Nachragshaushalt_2024-2025.pdf` und `2.-Nachtragshaushalt-2024-2025.pdf` im Wayback-Archiv nicht vorhanden, live HTTP 403. Nicht gespeichert.
- 2024 ist: im Archiv nur ein HTML-Platzhalter.
- 2025 ist, 2026 ist: nicht veröffentlicht.
- 2026 und 2027 nachtrag: kein PDF.
- 2026 und 2027 soll: Einzelpläne 02, 06, 08, 18 und 19 fehlen.

Unlesbare Dateien: die beiden Nachtrags-PDFs 2024/2025, siehe oben. `Einzelplan21.pdf` des Doppelhaushalts 2021/2022 und `Haushaltsrechnung_2022.pdf` waren beim ersten Archivabruf abgeschnitten und wurden durch eine vollständige Fassung ersetzt. Die gespeicherten Dateien sind lesbar. Bundesrechnungshof-PDFs waren nicht verlinkt.
