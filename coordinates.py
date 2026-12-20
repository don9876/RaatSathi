"""Refresh source points separately from occupancy. Never store page contents."""

import json, re, time, httpx
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor


def extract(page):
    values = re.findall(r"var\s+(?:lat|lng)\s*=\s*([0-9.]+)\s*;", page)
    if len(values) != 2:
        return
    lat, lon = sorted(map(float, values))
    if 28.4 < lat < 28.89 and 76.83 < lon < 77.36:
        return [round(lat, 6), round(lon, 6)]


def fetch(code):
    time.sleep(0.45)
    try:
        r = httpx.get(
            f"https://delhishelterboard.in/occupancy-report/ns-detail.php?nsid={code}",
            timeout=10,
        )
        r.raise_for_status()
        return code, extract(r.text)
    except Exception as err:
        print(code, type(err).__name__)
        return code, None


if __name__ == "__main__":
    path = Path("points.json")
    points = json.loads(path.read_text()) if path.exists() else {}
    with ThreadPoolExecutor(3) as pool:
        for i, (code, point) in enumerate(
            pool.map(
                fetch,
                [
                    r["code"]
                    for r in json.load(open("directory.json"))["records"]
                    if str(r["code"]) not in points
                ],
            )
        ):
            if point:
                points[str(code)] = point
            if i % 20 == 0:
                print(i, len(points), flush=True)
            path.write_text(json.dumps(points, indent=1))
