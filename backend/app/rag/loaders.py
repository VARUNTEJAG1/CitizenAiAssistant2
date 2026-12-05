from pathlib import Path

SUPPORTED = {".pdf", ".docx", ".txt"}


def load_pages(path: str | Path) -> list[tuple[int | None, str]]:
    """Returns [(page_number or None, text)] for PDF, DOCX or TXT."""
    path = Path(path)
    ext = path.suffix.lower()
    if ext == ".pdf":
        import pymupdf
        with pymupdf.open(path) as pdf:
            return [(i + 1, page.get_text()) for i, page in enumerate(pdf) if page.get_text().strip()]
    if ext == ".docx":
        import docx
        d = docx.Document(str(path))
        parts = [p.text for p in d.paragraphs if p.text.strip()]
        for table in d.tables:
            for row in table.rows:
                parts.append(" | ".join(c.text.strip() for c in row.cells))
        return [(None, "\n".join(parts))] if parts else []
    if ext == ".txt":
        text = path.read_text(encoding="utf-8", errors="replace")
        return [(None, text)] if text.strip() else []
    raise ValueError(f"Unsupported file type: {ext}")
