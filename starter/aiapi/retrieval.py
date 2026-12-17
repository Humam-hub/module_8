"""Tiny keyword retrieval over the company documents (a simple stand-in for the Module 6 pipeline)."""
import re
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Passage:
    """A piece of text and the file it came from."""

    source: str
    text: str


def _words(text: str) -> set[str]:
    """Lower-case words of 3+ letters."""
    return set(re.findall(r"[a-z0-9]{3,}", text.lower()))


def load_passages(*folders: Path) -> list[Passage]:
    """Read every .md/.txt file and split it into paragraphs (one passage each)."""
    passages: list[Passage] = []
    for folder in folders:
        if not Path(folder).exists():
            continue  # a missing folder is fine (no uploads yet)
        for path in sorted(Path(folder).glob("*")):
            if path.suffix.lower() not in (".md", ".txt"):
                continue  # ignore other file types
            for block in re.split(r"\n\s*\n", path.read_text(encoding="utf-8", errors="ignore")):
                if len(block.strip()) > 30:  # skip tiny fragments
                    passages.append(Passage(source=path.name, text=block.strip()))
    return passages


def search(question: str, passages: list[Passage], top_k: int = 3) -> list[Passage]:
    """Rank passages by how many question words they contain (simple but easy to explain)."""
    q = _words(question)
    scored = [(len(q & _words(p.text)), p) for p in passages]  # overlap score
    scored = [item for item in scored if item[0] > 0]  # drop passages with no overlap
    scored.sort(key=lambda item: item[0], reverse=True)  # best first
    return [p for _, p in scored[:top_k]]
