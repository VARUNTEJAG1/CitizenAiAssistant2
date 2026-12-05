import re
from datetime import date, datetime

_TE_DIGITS = str.maketrans("౦౧౨౩౪౫౬౭౮౯", "0123456789")


def validate_field(spec: dict, raw: str) -> tuple[bool, str | None]:
    """Returns (ok, normalized value). Never guesses: invalid input is rejected."""
    raw = (raw or "").translate(_TE_DIGITS).strip()
    t = spec.get("type", "text")
    if t == "date":
        for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d"):
            try:
                d = datetime.strptime(raw, fmt).date()
            except ValueError:
                continue
            if d > date.today() and not spec.get("allow_future", False):
                return False, None
            return True, d.isoformat()
        return False, None
    if t == "number":
        cleaned = raw.replace(",", "")
        if re.fullmatch(r"\d+(\.\d+)?", cleaned):
            return True, cleaned
        return False, None
    return (len(raw) >= 2, raw if len(raw) >= 2 else None)


def label(spec: dict, lang: str) -> str:
    return spec["label_te"] if lang == "te" else spec["label_en"]
