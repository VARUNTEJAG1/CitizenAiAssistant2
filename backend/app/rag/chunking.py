import re

# Sentence end marks for English and Telugu (the danda is also used in Indic text).
_SENT = re.compile(r"(?<=[.!?\u0964])\s+")


def split_sentences(text: str) -> list[str]:
    out: list[str] = []
    for line in text.splitlines():
        line = " ".join(line.split())
        if line:
            out.extend(s.strip() for s in _SENT.split(line) if s.strip())
    return out


def chunk_text(text: str, max_chars: int = 350, overlap_sentences: int = 1) -> list[str]:
    sentences = split_sentences(text)
    chunks: list[str] = []
    cur: list[str] = []
    for s in sentences:
        if cur and sum(len(x) + 1 for x in cur) + len(s) > max_chars:
            chunks.append(" ".join(cur))
            cur = cur[-overlap_sentences:] if overlap_sentences else []
        cur.append(s)
    if cur and (not chunks or " ".join(cur) != chunks[-1]):
        chunks.append(" ".join(cur))
    return chunks
