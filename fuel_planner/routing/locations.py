def normalize_location(value: str) -> str:
    return " ".join(value.split()).casefold()
