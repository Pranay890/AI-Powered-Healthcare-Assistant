"""Extract only labelled rows. Never invent units, limits or clinical meaning."""

import re
from collections import Counter
from decimal import Decimal

NAMES = {
    "HbA1c": r"hb\s*a1c|a1c|hemoglobin a1c|glycated hemoglobin",
    "Hemoglobin": r"ha?emoglobin|hgb|hb",
    "TSH": r"tsh|thyroid[- ]stimulating hormone",
    "WBC": r"wbc|white blood cells?(?: count)?",
    "RBC": r"rbc|red blood cells?(?: count)?",
    "Platelets": r"plt|platelets?(?: count)?",
    "Hematocrit": r"hct|ha?ematocrit",
    "Fasting glucose": r"fasting (?:blood |plasma )?(?:sugar|glucose)|fbs",
    "Glucose": r"(?:blood )?glucose",
}
NUMBER = r"\d{1,7}(?:\.\d{1,6})?"
UNITS = r"%|g/dl|g/l|mg/dl|mmol/l|mmol/mol|miu/l|(?:u|μ|µ)iu/ml|(?:x\s*)?10\^?(?:3|6|9|12)/(?:[uμµ]?l)|cells/[uμµ]l"
LABELS = "|".join(f"({pattern})" for pattern in NAMES.values())
LABEL = re.compile(r"^(?:" + LABELS + r")\s*[:=\-]?\s*", re.IGNORECASE)
VALUE = re.compile(
    rf"(?P<value>[<>≤≥]?\s*{NUMBER})\s*(?P<unit>{UNITS})?(?![\w./,])", re.IGNORECASE
)
RANGE = re.compile(rf"({NUMBER})\s*(?:[-–—]|to)\s*({NUMBER})", re.IGNORECASE)


def extract(text):
    rows = []
    for n, line in enumerate(text.splitlines(), 1):
        cleaned = line.strip().lstrip("-• ").replace("|", " ").strip()
        label = LABEL.match(cleaned)
        if not label:
            continue
        value = VALUE.match(cleaned, label.end())
        if not value:
            continue
        tail = cleaned[value.end() :].strip()
        if tail.startswith(("-", "–", "—")):
            continue
        limits = RANGE.search(tail)
        rows.append(
            {
                "name": list(NAMES)[label.lastindex - 1],
                "value": value["value"].strip(),
                "unit": value["unit"] or "",
                "range": limits[0] if limits else "",
                "line": n,
                "evidence": line.strip()[:250],
            }
        )
    return rows


def differences(earlier, later):
    def unique(rows):
        counts = Counter(r["name"] for r in rows)
        return {r["name"]: r for r in rows if counts[r["name"]] == 1}

    left, right = unique(earlier), unique(later)
    changes = []
    for name in dict.fromkeys(r["name"] for r in earlier + later):
        a, b = left.get(name), right.get(name)
        delta = None
        reason = "Missing or repeated test"
        if a and b:
            reason = "Different or missing units"
            if a["unit"] and a["unit"].lower() == b["unit"].lower():
                reason = "Qualified value"
                if all(re.fullmatch(NUMBER, x["value"]) for x in (a, b)):
                    delta = format(Decimal(b["value"]) - Decimal(a["value"]), "+f")
                    reason = ""
        changes.append(
            {"name": name, "earlier": a, "later": b, "delta": delta, "reason": reason}
        )
    return changes
