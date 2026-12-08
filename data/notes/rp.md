# Rheinland-Pfalz

Maschinenlesbar ist der Doppelhaushalt 2025/2026, veröffentlicht vom Ministerium der Finanzen und auf Open.RLP unter CC0:

- https://fm.rlp.de/fileadmin/04/Themen/Finanzen/Landeshaushalt/Haushalt_2025_2026/RP_DHH_2025_2026.xlsx
- dieselbe Fassung als CSV

Genutzt wird die XLSX-Datei. Die CSV ist CP850; Umlaute wären damit falsch. In der XLSX stehen dort, wo die CSV leer ist, teils explizite Nullen. Diese Nullen stehen in der Datei und werden mitgelesen. Die Spalte `Ansatz 2024 in EUR` ist der Vergleich zum Vorjahr und kein eigener Haushaltsplan 2024.

`EA` enthält `0` und `1`. Der Parser bildet daraus kein E/A.

2020 bis 2024, die Nachträge und die Haushaltsrechnungen liegen auf https://fm.rlp.de/themen/finanzen/landeshaushalt/haushaltsplaene nur als PDF. Ein 2027/2028-Plan ist nicht veröffentlicht, nur eine Ministerratsvorlage.
