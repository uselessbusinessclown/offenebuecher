# Niedersachsen

Haushaltspläne, Nachträge, Entwürfe und Haushaltsrechnungen als PDF. Zeilen in `data/normalized/partial/ni.pdf_lines.parquet`. Die Datei `ni.budget_lines.parquet` ist unverändert.

Eine Titelzeile hat Titelnummer, Bezeichnung und Betrag. `421 01` wird zu `42101`. Die Einheit steht auf der Seite: `1000 EUR` ist tausend, die Haushaltsrechnung ist in Euro. Ist-Spalten im Plan haben das Stadium ist und die Notiz „Ist-Spalte im Haushaltsplan, nicht die Haushaltsrechnung.“ Sie ersetzen die Haushaltsrechnung nicht. Jahre vor 2020 aus Vergleichsspalten sind nicht gespeichert.

Im Haushaltsplan 2020 stehen auf den Seiten 346 und 348 vierzig Titel des Kapitels 0321 in Euro, die übrigen Titel in tausend Euro.

Stichprobe:

- 2020 soll, Kapitel 0101, Titel 41101, Aufwendungen für Abgeordnete, 16.109 tausend Euro, 16.109.000 Euro, Seite 120.
- 2023 nachtrag, Kapitel 0101, Titel 41101, Aufwendungen für Abgeordnete, 18.048 tausend Euro, 18.048.000 Euro, Seite 34.
- 2024 soll, Kapitel 0101, Titel 41101, Aufwendungen für Abgeordnete, 18.070 tausend Euro, 18.070.000 Euro, Seite 148.
- 2028 entwurf, Kapitel 0101, Titel 52501, Aus- und Fortbildung der Bediensteten, 120 tausend Euro, 120.000 Euro, Seite 182.
- 2020 ist, Kapitel 0101, Titel 41101, Aufwendungen für Abgeordnete, 15.266.341,39 Euro, Seite 54, Vertrauen medium, weil das Jahr aus „Haushaltsjahr 2020“ kommt.

Die Ausgabesumme zählt Titel, deren Nummer mit 4 bis 9 beginnt.

| Jahr | Stadium | Zeilen | Einheit | Ausgabesumme EUR | Quelle |
| --- | --- | ---: | --- | ---: | --- |
| 2020 | soll | 40 | euro | 7.306.000 | https://www.mf.niedersachsen.de/download/152298/Haushaltsplan_2020.pdf |
| 2020 | soll | 4580 | tausend | 36.713.508.000 | https://www.mf.niedersachsen.de/download/152298/Haushaltsplan_2020.pdf |
| 2020 | nachtrag | 80 | tausend | 18.568.223.000 | https://www.mf.niedersachsen.de/download/157882/2._Nachtragshaushaltsplan_2020.pdf |
| 2020 | ist | 5123 | tausend | 56.066.060.000 | https://www.mf.niedersachsen.de/download/180014/Haushaltsplan_2022_und_2023_gesamt.pdf |
| 2020 | ist | 4786 | euro | 40.787.142.998 | https://www.mf.niedersachsen.de/download/178174/Abschnitt_I_-_Haushaltsrechnung_2020.pdf |
| 2021 | soll | 4790 | tausend | 40.976.073.000 | https://www.mf.niedersachsen.de/download/165033/Haushaltsplan_2021_-_Gesamtdokument.pdf |
| 2021 | ist | 300 | tausend | 8.307.227.000 | https://www.mf.niedersachsen.de/download/195902/NI_-_2._Nachtragshaushaltsplan_2023.pdf.pdf |
| 2021 | ist | 4748 | euro | 38.296.582.034 | https://www.mf.niedersachsen.de/download/190987/Abschnitt_I_-_Haushaltsrechnung_2021.pdf.pdf |
| 2022 | soll | 4663 | tausend | 39.508.757.000 | https://www.mf.niedersachsen.de/download/180014/Haushaltsplan_2022_und_2023_gesamt.pdf |
| 2022 | ist | 5278 | tausend | 55.849.578.000 | https://www.mf.niedersachsen.de/download/203762/Haushaltsplan_2024.pdf |
| 2022 | ist | 4865 | euro | 39.009.301.144 | https://www.mf.niedersachsen.de/download/202301/Abschnitt_I_-_Haushaltsrechnung_2022.pdf |
| 2023 | soll | 4581 | tausend | 41.233.131.000 | https://www.mf.niedersachsen.de/download/180014/Haushaltsplan_2022_und_2023_gesamt.pdf |
| 2023 | nachtrag | 374 | tausend | 13.873.059.000 | https://www.mf.niedersachsen.de/download/195902/NI_-_2._Nachtragshaushaltsplan_2023.pdf.pdf |
| 2023 | ist | 17 | tausend | 5.000.000 | https://www.mf.niedersachsen.de/download/223692/Nachtragshaushaltsplan_2025_nicht_barrierefrei_.pdf |
| 2023 | ist | 5372 | tausend | 57.783.217.000 | https://www.mf.niedersachsen.de/download/210419/Haushaltsplan_2025_gesamt.pdf |
| 2023 | ist | 4931 | euro | 42.173.792.293 | https://www.mf.niedersachsen.de/download/213188/Abschnitt_I_-_Haushaltsrechnung_2023.pdf |
| 2024 | soll | 4698 | tausend | 44.745.913.000 | https://www.mf.niedersachsen.de/download/203762/Haushaltsplan_2024.pdf |
| 2024 | nachtrag | 16 | tausend | 593.000.000 | https://www.mf.niedersachsen.de/download/204640/Nachtragshaushaltsplan_2024.pdf |
| 2024 | ist | 5369 | tausend | 57.668.690.000 | https://www.mf.niedersachsen.de/download/220752/Haushaltsplan-2026_gesamt.pdf.pdf |
| 2024 | ist | 4952 | euro | 43.745.331.587 | https://www.mf.niedersachsen.de/download/224194/Abschnitt_I_-_Haushaltsrechnung_2024.pdf |
| 2025 | soll | 4724 | tausend | 46.870.533.000 | https://www.mf.niedersachsen.de/download/210419/Haushaltsplan_2025_gesamt.pdf |
| 2025 | nachtrag | 23 | tausend | 1.744.400.000 | https://www.mf.niedersachsen.de/download/223692/Nachtragshaushaltsplan_2025_nicht_barrierefrei_.pdf |
| 2025 | ist | 5385 | tausend | 58.941.950.000 | https://www.mf.niedersachsen.de/download/231382/Haushaltsplanentwurf_2027-2028_gesamt.pdf.pdf |
| 2026 | soll | 4777 | tausend | 52.158.208.000 | https://www.mf.niedersachsen.de/download/220752/Haushaltsplan-2026_gesamt.pdf.pdf |
| 2027 | entwurf | 4816 | tausend | 50.066.690.000 | https://www.mf.niedersachsen.de/download/231382/Haushaltsplanentwurf_2027-2028_gesamt.pdf.pdf |
| 2028 | entwurf | 4761 | tausend | 53.077.740.000 | https://www.mf.niedersachsen.de/download/231382/Haushaltsplanentwurf_2027-2028_gesamt.pdf.pdf |

Weiterhin ohne Titelzeilen:

- 2022 nachtrag: die Ansatzspalten für 2022 und 2023 liegen übereinander. https://www.mf.niedersachsen.de/download/191036/Nachtragshaushaltsplan_2022-2023.pdf
- 2025 ist: HTML-Übersicht, kein PDF. https://www.mf.niedersachsen.de/startseite/themen/haushalt/haushaltsrechnung/haushaltsrechnung-fur-die-haushaltsjahre-2019-bis-2024-1583.html
- 2026 ist: nicht veröffentlicht, dieselbe HTML-Seite.

Unlesbare Dateien: keine. Bundesrechnungshof-PDFs waren nicht verlinkt.
