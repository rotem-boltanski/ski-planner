"""Names in Latin letters: the page is in English, and the names in Bansko are often in Cyrillic."""

import re

CYRILLIC = re.compile(r"[\u0400-\u04FF]")
# The official Bulgarian system, the one on road signs.
LETTERS = dict(zip("абвгдезийклмнопрстуфъь", "abvgdeziyklmnoprstufay")) | {
    "ж": "zh", "х": "h", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "sht", "ю": "yu", "я": "ya"}


def _to_latin(text: str) -> str:
    text = re.sub(r"ия\b", "иа", text)  # "София" -> "Sofia"
    result = "".join(LETTERS.get(c, c) if c.islower() else LETTERS.get(c.lower(), c).capitalize() for c in text)
    return result.replace("–", "-")


def readable(name: str | None) -> str | None:
    """"Плато 1" -> "Plato 1". Where the name also has a Latin version ("Моста, Mosta"), only that one is kept."""
    if not name or not CYRILLIC.search(name):
        return name
    parts = [p.strip() for p in name.split(",") if p.strip()]
    latin = [p for p in parts if not CYRILLIC.search(p)] or [_to_latin(p) for p in parts]
    return ", ".join({p.casefold(): p for p in reversed(latin)}[k] for k in dict.fromkeys(p.casefold() for p in latin))
