"""Conservative offline form hints. Never infer consent or send an offer."""

import re
import unicodedata

from engine import SEED


def hints(text):
    text = " ".join(unicodedata.normalize("NFC", text).lower().split())

    def has(phrase):
        return " " + phrase.lower() + " " in " " + text + " "

    text = re.sub(r"[.,!?।;:]+", " ", text)
    text = " ".join(text.split())
    areas = {a["code"] for a in SEED["areas"] if any(has(v) for v in a["aliases"])}
    words = [
        "one ek एक",
        "two do दो",
        "three teen तीन",
        "four chaar char चार",
        "five paanch पांच पाँच",
        "six chhe छह",
        "seven saat सात",
        "eight aath आठ",
    ]
    counts = {int(v) for v in re.findall(r"(?<!\w)\d+(?!\w)", text)}
    for i, variants in enumerate(words, 1):
        if any(has(w) for w in variants.split()):
            counts.add(i)
    family = any(has(v) for v in ["family", "parivar", "parivaar", "परिवार"])
    single = any(has(v) for v in ["individual", "alone", "akela", "अकेला"])
    fields = {}
    if len(areas) == 1:
        fields["area"] = areas.pop()
    if len(counts) == 1 and 1 <= min(counts) <= 8:
        fields["people"] = counts.pop()
    if family != single:
        fields["group"] = "family" if family else "individual"
    return fields
