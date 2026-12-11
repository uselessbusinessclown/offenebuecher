# Öffentliche Haushalte seit 2020

Dieses Verzeichnis speichert amtliche Haushaltszahlen des Bundes, der 16 Länder sowie der Sozialversicherung und rechtlich selbständigen Anstalten. Jede Zahl stammt aus einer amtlichen Datei. An der Zeile hängen Quellenlink, SHA-256 und, wo die Quelle sie hergibt, Seite oder Tabellenzeile. Es werden keine eigenen Schätzungen ergänzt.

Enthalten sind die Haushaltsjahre ab 2020 bis zum zuletzt veröffentlichten Plan, einschließlich Doppelhaushalten, Nachträgen und bereits veröffentlichten Entwürfen. Nachträge ersetzen das Soll nicht. Eine spätere Nachtragsdatei ersetzt nur die ältere Nachtragsdatei derselben Titelzeile; abweichende Beträge bleiben in `data/normalized/amount_conflicts.parquet` sichtbar.

## Was in einer Zeile steht

`data/normalized/budget_lines.parquet` und die Tabelle `budget_lines` in `data/haushalte.duckdb` führen je Titelzeile Gebiet, Jahr, Stadium (`soll`, `nachtrag`, `ist`, `entwurf`), Einzelplan, Kapitel, Titel, Bezeichnung, Einnahme oder Ausgabe, Betrag in Euro, Einheit der Quelle, Verfahren (`csv`, `xlsx`, `xls`, `pdf`, `api`) und die Quelle.

Die Summe der Titelzeilen ist nicht das politisch genannte Haushaltsvolumen. Verrechnungen, Tilgungen, leere Ansätze und gedruckte Summenzeilen liegen darin anders als in der Übersicht eines Haushaltsgesetzes. Die hessische Open-Data-Datei speichert Ausgaben negativ und Einnahmen positiv. Die Zusammenführung dreht das auf den Betrag: ordentliche Ausgaben und Einnahmen werden positiv, Minderausgaben und negative Einnahmen bleiben negativ. Übersichten der Pflegeversicherung und der Rentenversicherung enthalten die dort gedruckten Summen- und davon-Zeilen neben ihren Teilzeilen. Diese Zeilen tragen `entity_level = aggregat` und dürfen nicht noch einmal auf ihre Teilzeilen addiert werden.

Fehlt in der amtlichen Datei eine Spalte für die Richtung, wird sie aus dem Gruppierungsplan gelesen: Hauptgruppe 0 und die Hauptgruppen 1 bis 3 sind Einnahmen, 4 bis 9 Ausgaben. Eine ein- oder zweistellige Gruppe ist eine Hauptgruppe 0, der die führende Null fehlt.

Stellen aus demselben Dokument gehören in `stellen`, nicht in die Eurobeträge. Behörden des Bundes stehen in `authorities`. Die Zuordnung eines Kapitels zu einer Behörde in `authority_matches` ist ein Vorschlag und überschreibt keine Haushaltszeile.

Kapitel eines Sondervermögens tragen `entity_level = sondervermoegen`. Ihre Titel bleiben in der Summe des Haushalts und sind keine zusätzlichen Milliarden daneben. Kreditermächtigungen, aufgenommene Kredite und noch nicht verwendete Mittel stehen nicht als eigene Größe in den Dateien. Personalausgaben der Hauptgruppe 4 stehen in `personal_ausgaben` und `personal_ressort`: Gruppe 422 Beamte, 423 Soldaten, 427 und 428 Tarifbeschäftigte. `stellen` enthält zusätzlich die besetzten Stellen der Personalstandstatistik zum 30. Juni, auf 5 gerundet. Das sind keine genehmigten Planstellen. Eine Zahlung an einen Empfänger wird nur übernommen, wenn die amtliche Zeile selbst den Haushaltstitel nennt.

## Lauf

```bash
uv sync
uv run haushalte fetch
uv run haushalte parse
uv run haushalte build
```

`fetch` lädt die in `src/haushalte/sources` genannten Dateien nach `data/raw` und schreibt die Prüfsumme daneben. Vorhandene Dateien werden nicht erneut geladen. `parse` schreibt Teilbestände nach `data/normalized/partial`. `build` führt sie zusammen, prüft Beträge zwischen Quellen und schreibt Parquet, DuckDB und `COVERAGE.md`.

`uv run pytest` prüft Beträge, Titelnummern, das Langformat und eine Jahresübersicht ohne Netz.

## Abfragen

```sql
SELECT year, io, zeilen, summe_eur
FROM sum_checks
WHERE jurisdiction = 'bund' AND stage = 'soll' AND extraction = 'csv'
ORDER BY year, io;

SELECT kapitel, titel, titel_name, io, amount_eur
FROM budget_lines
WHERE jurisdiction = 'bund' AND year = 2025 AND stage = 'soll' AND einzelplan = '04'
ORDER BY kapitel, titel;

SELECT year, parent_entity, titel_name, amount_eur
FROM budget_lines
WHERE jurisdiction = 'pflege' AND titel_name = 'Beitragseinnahmen'
ORDER BY year;
```

```bash
uv run python -c "import duckdb; print(duckdb.sql(\"SELECT year, summe_eur FROM 'data/normalized/sum_checks.parquet' WHERE jurisdiction = 'bund' AND stage = 'soll' AND io = 'A' AND extraction = 'csv' ORDER BY year\"))"
```

## Abdeckung und Lücken

`COVERAGE.md` nennt je Gebiet, Jahr und Stadium die Zeilenzahl, das Verfahren und die Dokumente, die nicht lesbar waren. Gemeinden und Kreise sind nicht enthalten, soweit sie nicht Teil des Landeshaushalts sind. Berliner Bezirke und die Stadtgemeinde Bremen bleiben drin. Eigene Haushalte einzelner Dienststellen, interne Wirtschaftspläne einzelner Krankenkassen und die urheberrechtlich geschützten Prüfungsmitteilungen des Bundesrechnungshofs sind nicht gespeichert.

Mehrere Länder veröffentlichen den Haushalt nur als PDF, dessen Titel und Betrag der vorhandene Parser nicht zuverlässig trennt. Diese Jahre stehen als Lücke, nicht als erfundene Zeile. Die Bund-Soll-CSV bleibt die führende Quelle für den Kernhaushalt. `bundeshaushalt.de` beantwortet schlichte HTTP-Abrufe mit einer Sperrseite; die gespeicherten Soll-Dateien stammen dennoch von den amtlichen Adressen, und die Prüfsumme gilt für die abgelegte Kopie.

## Lizenzen

Amtliche Werke sind nach § 5 UrhG gemeinfrei. Wo eine Stelle eine Offenlizenz nennt, steht sie an der Quelle in `src/haushalte/sources` und an der Zeile. Offenlizenzierte Daten, insbesondere der Senatsverwaltung für Finanzen Berlin und des Hessischen Ministeriums der Finanzen, sind mit Namensnennung zu verwenden.
