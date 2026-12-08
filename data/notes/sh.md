# Schleswig-Holstein

2020 und 2021 kommen vom Open-Data-Portal (Amtliches Werk, lizenzfrei nach § 5 Abs. 1 UrhG). Ab 2023 liegen die Titellisten auf www.schleswig-holstein.de. Dieser Host beantwortet den TLS-Handshake aus dieser Umgebung nicht. Die CSV-Texte sind deshalb über einen anderen Abruf gespeichert; `fetch` lädt sie nicht erneut, solange die Datei liegt.

Die Spalten heißen `T€`. Es wird nur der Ansatz des Planjahres gelesen, nicht Ist und Soll der Vorjahre in derselben Datei. 2027 ist der Haushaltsentwurf; die Spalte ARV ist keine Betragsspalte.

In der Fassung 2025 waren Zweckbestimmungen mit Anführungszeichen über mehrere Zeilen gebrochen. Die Zeilen sind wieder zusammengefügt, die drei Beträge am Zeilenende bleiben die veröffentlichten Werte.

2022 gibt es nur als `hh22_zip.zip`. Dazu fehlt hier der Download, und der Parser öffnet keine ZIP-Datei. Nachträge der Jahre 2022 bis 2026 sind Gesetzestexte ohne eigene Titelliste. Haushaltsrechnungen im Portal enden 2017.
