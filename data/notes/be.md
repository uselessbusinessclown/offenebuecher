# Berlin

Lesen lassen sich zwei Arbeitsmappen der Senatsverwaltung für Finanzen, Lizenz CC BY.

- `doppelhaushalt_2020_2021.xlsx` hat die Jahresspalten „Ansatz 2020 in €“ und „Ansatz 2021 in €“. Einheit Euro steht in der Spaltenüberschrift. Die Bezirke sind die Einzelpläne 31 bis 45 und bleiben in der Datei.
- `opendata_2020_1_nachtrag.xlsx` hat nur das Jahr 2020 und nur Soll in den Spalten Jahr, BetragTyp und Betrag. Die Spalte Betrag nennt die Einheit nicht. Dieselbe Reihe beschriftet 2020/2021 mit „in €“, und die Beträge liegen in derselben Größenordnung (kleine Titel bei 1.000, nicht bei 1). Deshalb steht die Einheit auf Euro. Ohne diese Festlegung würde die Betragsheuristik Tausend Euro annehmen, weil der Median unter 500.000 liegt.

Ab 2022 veröffentlicht Berlin eine Zeile je Jahr (Spalten Jahr, BetragTyp, Betrag) statt Jahresspalten. Jede Datei mischt zwei Haushaltsjahre und enthält nur Soll. Der Tabellenparser kann daraus kein Jahr lesen, ohne die Beträge des anderen Jahres umzudeklarieren. Diese Dateien sind deshalb Lücken, nicht Dokumente:

- Soll 2022/2023, XLSX
- 2. Nachtrag 2022/2023, CSV
- Soll 2024/2025, CSV
- 2., 3. und 4. Nachtrag 2024/2025, CSV
- Soll 2026/2027, CSV

Im GovData-Abbild von Berlin Open Data fehlt ein 1. Nachtrag 2022/2023 und ein 1. Nachtrag 2024/2025 als eigene Datei. Eine tabellarische Haushaltsrechnung (Ist) für 2020 bis 2025 ist dort nicht katalogisiert.
