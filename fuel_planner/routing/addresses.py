import re

STREET_SUFFIXES = {
    "ave": "avenue",
    "blvd": "boulevard",
    "ct": "court",
    "dr": "drive",
    "hwy": "highway",
    "ln": "lane",
    "pkwy": "parkway",
    "rd": "road",
    "st": "street",
}
DIRECTIONS = {
    "n": "north", "s": "south", "e": "east", "w": "west",
    "ne": "northeast", "nw": "northwest", "se": "southeast", "sw": "southwest",
}


def normalize_street(value: str) -> str:
    words = re.findall(r"[^\W_]+", value.casefold())
    if not words:
        return ""
    words[0] = DIRECTIONS.get(words[0], words[0])
    suffix_index = -1
    if len(words) > 1 and words[-1] in DIRECTIONS:
        words[-1] = DIRECTIONS[words[-1]]
    if len(words) > 1 and words[-1] in DIRECTIONS.values():
        suffix_index = -2
    words[suffix_index] = STREET_SUFFIXES.get(words[suffix_index], words[suffix_index])
    return " ".join(words)
