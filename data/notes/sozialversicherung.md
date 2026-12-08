# Sozialversicherung, Stand der Sammlung

Geprüft am 8. Dezember 2026. Übernommen werden nur Beträge, die der vorhandene Parser aus der amtlichen Datei selbst liest. PDF-Rechnungen, die keine Titelzeile mit Nummer, Bezeichnung und Betrag ergeben, bleiben eine Lücke. Arbeitsmappen, deren Rechnung nicht auf dem ersten Blatt steht, bleiben eine Lücke, weil der Tabellenparser nur das erste Blatt liest. Die Einheit wird nur gesetzt, wenn die Quelle Euro oder Tausend Euro nennt. Mrd. Euro und Mio. Euro werden nicht auf Tausend umgedeutet.

Prüfungsmitteilungen des Bundesrechnungshofs sind nicht gespeichert.

## Bundesagentur für Arbeit

Haushaltspläne und Jahresrechnungen stehen im Statistikportal unter den Themen `abrechnung-haushaltsplan` und `abrechnung-jahresrechnung`.

Pläne im Katalog: 2022, 2023, 2024, 2025, 2026, jeweils PDF. 2020 und 2021 sind dort nicht gelistet, die üblichen Dateipfade antworten mit HTTP 404.

Jahresrechnungen im Katalog: 2020 bis 2024, PDF. 2025 und 2026 fehlen.

Der Plan 2025 (192 Seiten, Beträge in TEUR) ergibt im PDF-Parser eine Fehlzeile mit Betrag 0. Die Jahresrechnung 2024 ergibt 16 Fehlzeilen, darunter zweistellige Eurobeträge an Stellen, deren Text Milliardenansätze nennt. Beide Formate bleiben Lücken.

Die monatliche Abrechnung `r906iii` ist xlsx und nennt die Einheit Euro. Das erste Blatt ist leer und versteckt. Die Haushaltspositionen liegen auf späteren Blättern. Auch das bleibt eine Lücke und ersetzt die Jahresrechnung nicht.

## Deutsche Rentenversicherung

Ein Titel-Haushaltsplan der gesamten gesetzlichen Rentenversicherung ist nicht als zentrale Datei veröffentlicht. Die DRV Bund stellt für 2024 ein Vorwort mit Gesamtübersicht als Fließtext-PDF bereit. Trägerhaushalte werden nicht einzeln gesammelt.

Offene BMAS-Reihen:

- Statistischer und finanzieller Bericht: auf der Übersichtsseite nur 2024, Excel und PDF. Im Excel liegen `Einnahmen_Ausgaben` und `Jahresrechnung` hinter dem Blatt Versicherungsverhältnis. Das erste Blatt liefert keine Beträge.
- Tabellenanhang des Rentenversicherungsberichts: Excel 2025 und 2026. Das erste Blatt ist das Inhaltsverzeichnis. Einnahmen stehen auf einem späteren Blatt, ausgewiesen in Mio. Euro, im Anhang 2025 ab 2022 und im Anhang 2026 ab 2023. 2020 liegt nur als Berichts-PDF vor. Die Seite für 2021 antwortet mit HTTP 404.
- Unterjährige Finanzdaten: einseitiges PDF, Haushaltsjahr 2026 bis Oktober, in 1.000 Euro. Der Parser erkennt die Einheit und keine Zeile.

## Gesundheitsfonds und gesetzliche Krankenversicherung

Endgültige KJ1 der GKV: PDF 2020 bis 2025. Die KJ1 2024 ergibt 0 Zeilen. Jahres-Excel der vorläufigen KV45 gibt es für das volle Jahr 2024 und 2025. Das erste Blatt heißt Gliederung, die Rechnung beginnt auf dem nächsten Blatt. 2026 liegt nur für das erste und das erste bis zweite Quartal vor und wird nicht als Jahresbetrag gespeichert.

Jahresrechnungen des Gesundheitsfonds: PDF-Übersicht 2016 bis 2021 und PDF-Übersicht 2022 bis 2025, Kopfzeile „in €“. Der Parser zieht 0 Zeilen. Eine xlsx-Fassung dieser Übersicht antwortet mit HTTP 404. 2026 ist keine Jahresrechnung veröffentlicht. Die Monatsübersicht der Ein- und Auszahlungen ist laut Bundesamt für Soziale Sicherung nicht die Jahresrechnung.

Einzelne Krankenkassen werden nicht abgegriffen.

## Soziale Pflegeversicherung

Zentrale Datei ist die BMG-Finanzentwicklung, Excel und PDF, Reihe bis 2025. Das erste Blatt der Arbeitsmappe ist 1995 bis 2006. 2020 und 2021 stehen auf „2007-2021“, 2022 bis 2025 auf „2022-2025“. Die Quelle nennt „in Mrd. €“. 2025 weist dort 72,454737 Mrd. Euro Beitragseinnahmen aus. Diese Zahl wird nicht in die Haushaltstabelle geschrieben, weil Blatt und Einheit nicht zum Parser passen. 2026 ist nicht in der Datei. Einzelne Pflegekassen werden nicht abgegriffen.

## Gesetzliche Unfallversicherung

Zentrale amtliche Datei des BMAS: Tabelle 6 Rechnungsergebnisse als CSV, Berichtsjahre 2021 bis 2024. Die Bezeichnung steht in der Spalte Kontenart und landet in `titel_name`. Der Betrag ist die Spalte „sämtliche Versicherungsträger“ (dritte Datenspalte, Index 3). Kontenklasse und Kontengruppe füllen Kapitel und Titelgruppe. Die Titelnummer bleibt leer. Die CSV nennt keine Einheit. Die Beträge sind volle Euro; die automatische Einheitenwahl des Parsers ergibt Euro (Median weit über 500.000).

Die CSV enthält Einzelkonten und Zwischensummen („insgesamt“). Eine Addition aller Zeilen ist nicht der Jahresüberschuss.

2020 ist auf der BMAS-Seite nicht verlinkt. 2025 ebenso. 2026 gibt es nur als unterjähriges Übersicht-PDF in 1.000 Euro, ohne Titelzeilen.

Die Arbeitsmappe desselben Berichts hat das Inhaltsverzeichnis als erstes Blatt. Verwendet wird deshalb die CSV der Tabelle 6, nicht die Mappe und nicht die Übersichtstabelle 7. Einzelne Berufsgenossenschaften werden nicht von ihren eigenen Seiten geladen.
