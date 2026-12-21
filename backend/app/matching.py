"""Decides which marketplace products can stand in for an estimation item.

A product matches when it is the same kind of material and no stated size or grade
disagrees. Brand is ignored on purpose: comparing brands is what gives a price range.
"""
import re

KINDS = {
    "raw_material": {
        "Cement": r"cement",
        "Steel Rod": r"rods?|rebars?|steel",
        "Bricks": r"bricks?",
        "Sand": r"sand",
        "Stone": r"stones?|aggregates?",
    },
    "sanitaryware": {
        "Basin": r"basins?|sinks?",
        "Commode": r"commodes?|toilets?|closet|wc",
        "Tap": r"taps?|faucets?|mixers?",
        "Pipe": r"pipes?",
        "Fittings": r"fittings?|elbows?|valves?",
    },
}
SIZE = re.compile(r"(\d+(?:\.\d+)?(?:/\d+)?)\s*-?\s*(mm|inch(?:es)?|in\b|\")", re.IGNORECASE)
GRADE = re.compile(r"\b(coarse|fine)\b", re.IGNORECASE)


def kind_of(item_name, seller_type):
    """The product category an item belongs to, or None.

    In "Basin Mixer Tap" the last word names the thing, so the last keyword wins.
    Notes in brackets are ignored.
    """
    name = re.sub(r"\([^)]*\)", " ", item_name)
    found = None, -1
    for kind, pattern in KINDS[seller_type].items():
        for match in re.finditer(rf"\b(?:{pattern})\b", name, re.IGNORECASE):
            if match.start() > found[1]:
                found = kind, match.start()
    return found[0]


def _sizes(text):
    sizes = {}
    for value, unit in SIZE.findall(text):
        sizes.setdefault("mm" if unit.lower() == "mm" else "inch", set()).add(value)
    return sizes


def same_spec(item_name, product_name):
    """False when both names state a size, or a grade, and they differ."""
    wanted, offered = _sizes(item_name), _sizes(product_name)
    if any(not wanted[unit] & offered[unit] for unit in wanted.keys() & offered.keys()):
        return False
    grades = [{g.lower() for g in GRADE.findall(text)} for text in (item_name, product_name)]
    return not all(grades) or bool(grades[0] & grades[1])


def same_unit(a, b):
    clean = lambda unit: unit.strip().lower().rstrip("s")
    return clean(a) == clean(b)
