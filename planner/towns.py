"""US towns and their positions, from a file in the project.

Finding a town here needs no outside service, so it is fast and always works.
"""

import csv
from pathlib import Path

TOWNS_FILE = Path(__file__).parent / "us_towns.tsv"
MAX_SUGGESTIONS = 6


def simplify(text):
    """Make spellings match: "Saint Louis,MO" and "St. Louis, MO" are the same."""
    text = text.lower().replace(".", "").replace("-", " ").replace(",", ", ")
    text = " ".join(text.split())  # no double spaces
    if text.startswith("saint "):
        text = text.replace("saint ", "st ", 1)
    return text


def read_towns():
    """Return {"denver, co": place, ...}. The biggest cities come first."""
    with open(TOWNS_FILE, newline="", encoding="utf-8") as file:
        return {
            simplify(row["town"]): {
                "name": row["town"],
                "latitude": float(row["latitude"]),
                "longitude": float(row["longitude"]),
            }
            for row in csv.DictReader(file, delimiter="\t")
        }


TOWNS = read_towns()  # once, when the server starts


def find_town(text):
    """Return the place for a town and state such as "Denver, CO", or None."""
    return TOWNS.get(simplify(text))


def suggest_towns(text):
    """Return the biggest towns that start with this text."""
    text = simplify(text)
    if len(text) < 2:
        return []
    found = [town["name"] for key, town in TOWNS.items() if key.startswith(text)]
    return found[:MAX_SUGGESTIONS]
