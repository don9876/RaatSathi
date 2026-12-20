"""Offline Delhi directory. Import the public report manually with python directory.py."""

import html, json, re
from datetime import datetime
from pathlib import Path
from urllib.request import urlopen

SOURCE = "https://delhishelterboard.in/occupancy-report/"
CACHE = Path(__file__).with_name("directory.json")


def parse(page):
    dates = [
        datetime.strptime(x, "%d/%m/%Y").date().isoformat()
        for x in re.findall(r'<td colspan="2">(\d+/\d+/\d+)</td>', page)
    ]
    chunks = re.split(r'onclick="return spop\(\d+\)">', page)[1:]
    if len(dates) != 7 or sorted(set(dates)) != dates or len(chunks) < 100:
        raise ValueError("Unexpected report format")
    records = []
    for chunk in chunks:
        name = " ".join(
            html.unescape(re.sub("<[^>]*>", "", chunk.split("</a>")[0])).split()
        )
        code = int(re.search(r"ns-detail.php\?nsid=(\d+)", chunk)[1])
        tail = chunk.split("View more details", 1)[1].split("</tr>", 1)[0]
        cells = re.findall(r"<td>(?:<span[^>]*>)?(NA|\d+)(?:</span>)?</td>", tail)
        if len(cells) != 15 or not name or re.search(r"\d{10}", name):
            raise ValueError((code, len(cells)))
        records.append(
            dict(
                code=code,
                name=name,
                capacity=int(cells[0]),
                night=[int(x) if x != "NA" else None for x in cells[2::2]],
            )
        )
    if len(set(r["code"] for r in records)) != len(records):
        raise ValueError("Duplicate codes")
    return dict(source=SOURCE, dates=dates, records=records)


def save(page):
    data = parse(page)
    tmp = CACHE.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf8")
    tmp.replace(CACHE)
    print(len(data["records"]), data["dates"][-1])


if __name__ == "__main__":
    with urlopen(SOURCE, timeout=20) as response:
        save(response.read().decode("utf8"))
