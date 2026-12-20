"""DUSIB identities, public map points and entirely synthetic operating inventory."""

import json, math, re
from pathlib import Path

ROOT = Path(__file__).parent
REPORT = json.loads((ROOT / "directory.json").read_text())
POINTS = json.loads((ROOT / "points.json").read_text())
LANDMARKS = [
    ("SKK", "Sarai Kale Khan", "सराय काले खां", 28.5888, 77.2568),
    ("AV", "Anand Vihar", "आनंद विहार", 28.6469, 77.3160),
    ("KG", "Kashmere Gate", "कश्मीरी गेट", 28.6675, 77.2282),
    ("CP", "Connaught Place", "कनॉट प्लेस", 28.6328, 77.2197),
    ("ND", "New Delhi Railway Station", "नई दिल्ली रेलवे स्टेशन", 28.6428, 77.2197),
    ("JM", "Jama Masjid", "जामा मस्जिद", 28.6507, 77.2334),
    ("AI", "AIIMS", "एम्स", 28.5672, 77.21),
    ("DG", "Delhi Gate", "दिल्ली गेट", 28.639, 77.240),
    ("NZ", "Nizamuddin", "निज़ामुद्दीन", 28.588, 77.253),
    ("NP", "Nehru Place", "नेहरू प्लेस", 28.5515, 77.251),
    ("DW", "Dwarka Mor", "द्वारका मोड़", 28.619, 77.033),
    ("RH", "Rohini West", "रोहिणी पश्चिम", 28.715, 77.115),
    ("KB", "Karol Bagh", "करोल बाग", 28.644, 77.188),
    ("RB", "Rajouri Garden", "राजौरी गार्डन", 28.649, 77.122),
    ("SD", "Shahdara", "शाहदरा", 28.673, 77.29),
    ("LP", "Lajpat Nagar", "लाजपत नगर", 28.57, 77.236),
    ("OK", "Okhla", "ओखला", 28.543, 77.275),
    ("SK", "Saket", "साकेत", 28.521, 77.202),
    ("VT", "Vishwavidyalaya", "विश्वविद्यालय", 28.695, 77.215),
    ("GT", "GTB Hospital", "जीटीबी अस्पताल", 28.684, 77.309),
    ("MP", "Mangolpuri", "मंगोलपुरी", 28.696, 77.083),
    ("JP", "Janakpuri West", "जनकपुरी पश्चिम", 28.63, 77.078),
]
AREAS = [
    dict(
        code=c,
        label=en,
        hi=hi,
        point=[x, y],
        aliases=[en, hi]
        + (
            {
                "SKK": ["SKK", "सराय काले ख़ाँ"],
                "AV": ["AV"],
                "KG": ["Kashmiri Gate"],
                "CP": ["CP"],
            }.get(c, [])
        ),
    )
    for c, en, hi, x, y in LANDMARKS
]
CENTRES = {a["code"]: a["point"] for a in AREAS}


def origin(area):
    if area in CENTRES:
        return CENTRES[area]
    if re.fullmatch(r"28\.\d{1,6},7[67]\.\d{1,6}", area):
        x, y = map(float, area.split(","))
        if 28.4 <= x <= 28.89 and 76.83 <= y <= 77.36:
            return [x, y]
    raise ValueError("Choose a starting point within Delhi")


def distance(a, b):
    if not b:
        return None
    x, y = map(math.radians, a)
    u, v = map(math.radians, b)
    return round(
        12742
        * math.asin(
            math.sqrt(
                math.sin((x - u) / 2) ** 2
                + math.cos(x) * math.cos(u) * math.sin((y - v) / 2) ** 2
            )
        ),
        2,
    )


def desk(r):
    n = r["code"]
    name = r["name"]
    restricted = re.search(
        "rehab|drug|recovery|children|juvenile|de.addiction", name, re.I
    )
    family = not re.search(r"\b(male|men|ladies|women|female|boys)\b", name, re.I)
    return dict(
        id=str(n),
        label=name,
        available=0 if restricted else min(r["capacity"], 4 + n * 7 % 18),
        family_ok=family,
        individual_ok=not re.search("family", name, re.I),
        step_free=n % 3 != 0
        and not re.search(r"first floor|second floor|third floor|\bF\.F\.", name, re.I),
    )


DESKS = [desk(r) for r in REPORT["records"]]
