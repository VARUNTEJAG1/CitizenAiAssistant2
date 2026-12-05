def detect_language(text: str) -> str:
    """Telugu if a meaningful share of letters sit in the Telugu Unicode block, else English."""
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return "en"
    telugu = sum(1 for c in letters if "\u0c00" <= c <= "\u0c7f")
    return "te" if telugu / len(letters) >= 0.3 else "en"
