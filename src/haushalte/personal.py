"""Personalausgaben aus der Hauptgruppe 4 des Gruppierungsplans."""

from __future__ import annotations

import re


def personal_art(titel: object) -> str:
    """Gruppe der Personalausgaben. Leer, wenn der Titel nicht zur Hauptgruppe 4 gehört.

    Die Gruppen folgen dem Gruppierungsplan, wie er in den Titelzeilen des Bundes steht:
    422 Beamte, 423 Soldaten, 427 und 428 Tarifbeschäftigte, 41 Abgeordnete,
    43 Versorgung, 44 Beihilfe. Alles andere in der Hauptgruppe 4 bleibt sonstige
    Personalausgabe, darunter Amtsträger, Versorgungsrücklage und Verstärkungen.
    """
    digits = re.sub(r"\D", "", "" if titel is None else str(titel))
    if len(digits) < 3 or digits[0] != "4":
        return ""
    gruppe = digits[:3]
    if gruppe == "422":
        return "beamte"
    if gruppe == "423":
        return "soldaten"
    if gruppe in {"427", "428"}:
        return "tarif"
    if gruppe.startswith("41"):
        return "abgeordnete"
    if gruppe.startswith("43"):
        return "versorgung"
    if gruppe.startswith("44"):
        return "beihilfe"
    return "sonstige"
