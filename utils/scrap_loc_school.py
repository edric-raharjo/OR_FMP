import random
import re
import time
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup

INPUT_CSV = "outputs/data/merged.csv"
OUTPUT_CSV = "outputs/data/schools_with_coords.csv"

BASE_URL = "https://referensi.data.kemendikdasmen.go.id/pendidikan/npsn/{}"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/137.0.0.0 Safari/537.36"
    )
}

session = requests.Session()
session.headers.update(HEADERS)


def get_coordinates(npsn):
    url = BASE_URL.format(npsn)

    try:
        r = session.get(url, timeout=30)
        r.raise_for_status()

        soup = BeautifulSoup(r.text, "html.parser")
        text = soup.get_text(" ", strip=True)

        lat_match = re.search(r"Lintang\s*:\s*(-?\d+(?:\.\d+)?)", text)
        lon_match = re.search(r"Bujur\s*:\s*(-?\d+(?:\.\d+)?)", text)

        lat = float(lat_match.group(1)) if lat_match else None
        lon = float(lon_match.group(1)) if lon_match else None

        return lat, lon

    except Exception as e:
        print(f"{npsn}: {e}")
        return None, None


df = pd.read_csv(INPUT_CSV, dtype={"NPSN": str})

df["latitude"] = None
df["longitude"] = None

for i, npsn in enumerate(df["NPSN"], start=1):
    print(f"[{i}/{len(df)}] {npsn}")

    lat, lon = get_coordinates(npsn)

    df.loc[df["NPSN"] == npsn, "latitude"] = lat
    df.loc[df["NPSN"] == npsn, "longitude"] = lon

    time.sleep(random.uniform(0.5, 1.0))

Path(OUTPUT_CSV).parent.mkdir(parents=True, exist_ok=True)
df.to_csv(OUTPUT_CSV, index=False)

print(f"\nSaved to {OUTPUT_CSV}")
