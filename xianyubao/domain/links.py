import re

OFFER = re.compile(
    r"https?://(?:detail|m)\.1688\.com/offer/([1-9][0-9]{0,19})\.html/?(?:[?#][^\s]*)?",
    re.ASCII | re.IGNORECASE,
)


def normalize(value: str) -> tuple[str, str] | None:
    value = value.strip()
    if any(c.isspace() or not c.isprintable() for c in value):
        return None
    match = OFFER.fullmatch(value)
    if not match:
        return None
    item = match[1]
    return item, f"https://detail.1688.com/offer/{item}.html"
