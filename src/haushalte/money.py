"""Beträge aus deutschen Haushaltsdateien lesen, ohne die Einheit zu raten."""

from __future__ import annotations

import re
from decimal import Decimal, ROUND_HALF_UP

_EMPTY = {"", "-", "–", "—", ".", "...", "–", "−"}


def parse_amount(raw: object) -> Decimal | None:
    """Eine gedruckte Zahl nach deutscher oder englischer Schreibweise lesen.

    ``1.234,56``, ``1.234`` (Tausenderpunkte), ``1234.56`` und ``17 110 000``
    sind zulässig. Striche und leere Felder sind kein Betrag.
    """
    if raw is None:
        return None
    if isinstance(raw, (int, float, Decimal)) and not isinstance(raw, bool):
        if isinstance(raw, float) and raw != raw:
            return None
        return Decimal(str(raw))
    text = str(raw).strip().replace("\u00a0", " ").replace("\u202f", " ")
    if text.lower() in {"nan", "none", "<na>"} or text in _EMPTY:
        return None
    negative = False
    if text.startswith("(") and text.endswith(")"):
        negative = True
        text = text[1:-1]
    text = text.replace(" ", "")
    if text[:1] in {"-", "−", "–"}:
        negative = True
        text = text[1:]
    text = text.strip()
    if not text or not re.fullmatch(r"\d[\d.,]*", text):
        return None
    if "," in text and "." in text:
        if text.rfind(",") > text.rfind("."):
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", "")
    elif "," in text:
        left, _, right = text.rpartition(",")
        if right.isdigit() and len(right) != 3:
            text = left.replace(".", "") + "." + right
        elif re.fullmatch(r"\d{1,3}(,\d{3})+", text):
            text = text.replace(",", "")
        else:
            text = text.replace(",", ".")
    elif text.count(".") > 1 or re.fullmatch(r"\d{1,3}(\.\d{3})+", text):
        text = text.replace(".", "")
    try:
        value = Decimal(text)
    except Exception:
        return None
    return -value if negative else value


def to_eur(value: Decimal, scale: str) -> int | None:
    if scale == "euro":
        factor = Decimal(1)
    elif scale == "tausend":
        factor = Decimal(1000)
    elif scale == "million":
        factor = Decimal(1_000_000)
    elif scale == "milliarden":
        factor = Decimal(1_000_000_000)
    else:
        return None
    return int((value * factor).to_integral_value(ROUND_HALF_UP))


def detect_scale(values: list[Decimal]) -> str:
    """Einheit an der Größenordnung der Titelzeilen erkennen.

    Ansätze in 1.000 Euro haben einen Median deutlich unter 500.000.
    Dieselbe Reihe in Euro liegt darüber. Ohne Werte bleibt die Einheit offen.
    """
    nonzero = [abs(v) for v in values if v != 0]
    if len(nonzero) < 5:
        return "unbekannt"
    ordered = sorted(nonzero)
    median = ordered[len(ordered) // 2]
    if median < Decimal(500_000):
        return "tausend"
    return "euro"


def parse_amount_sequence(tokens: list[str]) -> list[Decimal] | None:
    """Mehrere Beträge einer Zeile trennen.

    Tausendergruppen stehen mit Leerzeichen (``17 110 000``). Daneben können
    mehrere Spalten in derselben Zeile stehen. Eine Gruppe ``000`` ist ein
    Tausenderteil und kein eigener Betrag. Drei, zwei oder ein Betrag, in
    dieser Reihenfolge.
    """

    def valid(group: list[str]) -> bool:
        if not group:
            return False
        head = group[0].lstrip("-")
        if not head.isdigit() or not 1 <= len(head) <= 3:
            return False
        for part in group[1:]:
            if not part.isdigit() or len(part) != 3:
                return False
        if len(group) == 1 and head == "000":
            return False
        return True

    def join(group: list[str]) -> Decimal:
        sign = -1 if group[0].startswith("-") else 1
        digits = group[0].lstrip("-") + "".join(group[1:])
        return Decimal(digits) * sign

    count_tokens = len(tokens)
    for count in (3, 2, 1):
        if count > count_tokens or count_tokens % count:
            continue
        size = count_tokens // count
        groups = [tokens[index * size : (index + 1) * size] for index in range(count)]
        if all(valid(group) for group in groups):
            return [join(group) for group in groups]
    return None


def split_text_and_amounts(line: str) -> tuple[str, list[Decimal]]:
    matches = list(re.finditer(r"-?\d+", line))
    if not matches:
        return line, []
    tokens = [match.group(0) for match in matches]
    for start in range(len(tokens)):
        parsed = parse_amount_sequence(tokens[start:])
        if parsed is not None:
            return line[: matches[start].start()], parsed
    return line, []


def scale_from_text(text: str) -> str:
    """Einheit nur übernehmen, wenn die Seite sie nennt.

    Steht über den Spalten „1 000 €“, gilt das auch dann, wenn der Fließtext
    einen Betrag in Milliarden Euro erwähnt.
    """
    folded = text.replace("\u00a0", " ").replace("\u202f", " ").lower()
    if re.search(r"1[\s.]?000\s*(€|eur)|in\s*t€|in\s*tsd|tausend\s*euro|tsd\.?\s*(€|eur)", folded):
        return "tausend"
    if re.search(r"mrd\.?\s*(€|eur)|milliarden\s*euro", folded):
        return "milliarden"
    if re.search(r"mio\.?\s*(€|eur)|millionen\s*euro", folded):
        return "million"
    if re.search(r"angaben\s+in\s+euro?\b|beträge\s+in\s+euro?\b|in\s+euro?\b", folded):
        return "euro"
    return "unbekannt"
