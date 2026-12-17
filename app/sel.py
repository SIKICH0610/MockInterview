"""Social-emotional (SEL) score from the team parts.

Nine items count (agreed Nov 2026): separation, and eight ratings from the team parts.
Each is worth 2 / 1 / 0 (best option first; a yes/no item is 2 / 0). An item with nothing
recorded is left out of both the score and the maximum.

"Raised a hand" is a Story Time rating (Dec 2026: every child introduces themselves, so it is not a
choice there). Sessions rated before that have it under Self Introduction; it counts from wherever it
was recorded. There is no longer any rule that fixes other ratings at 0.
"""
SEP_POINTS = {"independent": 2, "brief": 1, "support": 0}
# (team part, rating key) on the current interview; other interviews simply have fewer of them
ITEMS = [
    ("Self Introduction", "initiative"),  # only where it was recorded before the move to Story Time
    ("Self Introduction", "confidence"), ("Self Introduction", "listen"),
    ("Story Time", "initiative"), ("Story Time", "listen"), ("Story Time", "empathy"),
    ("Cutting & Drawing", "sharing"), ("Cutting & Drawing", "problem"), ("Cutting & Drawing", "attitude"),
]


def option_points(options, value):
    """2 for the first option, 0 for the last, 1 in between; None when the value is not one of them."""
    names = [en for en, _ in options]
    if value not in names:
        return None
    i = names.index(value)
    return 2 if i == 0 else (0 if i == len(names) - 1 else 1)


def score(dims_map, sep_stage, sep_response, dim_values):
    """{"items": [{stage, key, d, value, pts}], "score", "max", "n"}
    key is None for separation; d is the rating definition (None for separation)."""
    items = []
    if sep_stage and sep_response in SEP_POINTS:
        items.append({"stage": sep_stage, "key": None, "d": None, "value": sep_response, "pts": SEP_POINTS[sep_response]})
    for stage, key in ITEMS:
        d = next((x for x in dims_map.get(stage, []) if x["key"] == key), None)
        if d is None:
            continue
        pts = option_points(d["options"], dim_values.get((stage, key)))
        if pts is not None:
            items.append({"stage": stage, "key": key, "d": d, "value": dim_values[(stage, key)], "pts": pts})
    return {"items": items, "score": sum(i["pts"] for i in items), "max": 2 * len(items), "n": len(items)}
