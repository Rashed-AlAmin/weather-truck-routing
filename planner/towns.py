"""Suggest US towns while the user types."""

from pathlib import Path

# One town per line, such as "Denver, CO". The biggest cities come first.
TOWNS_FILE = Path(__file__).parent / "us_towns.txt"
MAX_SUGGESTIONS = 6


def simplify(text):
    """Make spellings match: "Saint Louis" and "St. Louis" become "st louis"."""
    text = text.lower().replace(".", "").replace("-", " ").strip()
    if text.startswith("saint "):
        text = text.replace("saint ", "st ", 1)
    return text


# Read once when the server starts: [("denver, co", "Denver, CO"), ...]
TOWNS = [
    (simplify(town), town)
    for town in TOWNS_FILE.read_text(encoding="utf-8").splitlines()
]


def suggest_towns(text):
    """Return the biggest towns that start with this text."""
    text = simplify(text)
    if len(text) < 2:
        return []
    return [town for name, town in TOWNS if name.startswith(text)][:MAX_SUGGESTIONS]
