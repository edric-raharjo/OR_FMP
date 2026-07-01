import time
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup

BASE_URL = (
    "https://referensi.data.kemendikdasmen.go.id/pendidikan/dikdas/{code}/3/jf/5/s1"
)

OUTPUT_DIR = Path("outputs/data")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

headers = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/137.0.0.0 Safari/537.36"
    )
}

all_dfs = []

for num in range(56001, 56032):
    code = f"{num:06d}"
    url = BASE_URL.format(code=code)

    print(f"Processing {code}...")

    try:
        response = requests.get(
            url,
            headers=headers,
            timeout=30,
        )
        response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")

        table = soup.find("table")

        if table is None:
            print(f"  No table found for {code}")
            continue

        rows = []

        for tr in table.find_all("tr"):
            cols = tr.find_all(["th", "td"])
            rows.append([col.get_text(" ", strip=True) for col in cols])

        if len(rows) < 2:
            print(f"  Empty table for {code}")
            continue

        header = rows[0]
        data = rows[1:]

        df = pd.DataFrame(data, columns=header)

        # Optional: keep track of source code
        df["district_code"] = code

        output_file = OUTPUT_DIR / f"schools_{code}.csv"
        df.to_csv(output_file, index=False)

        print(f"  Saved {output_file}")

        all_dfs.append(df)

    except Exception as e:
        print(f"  Failed for {code}: {e}")

    time.sleep(5)

# Merge all results
if all_dfs:
    merged = pd.concat(all_dfs, ignore_index=True)

    merged_file = OUTPUT_DIR / "merged.csv"
    merged.to_csv(merged_file, index=False)

    print(f"\nMerged {len(all_dfs)} files")
    print(f"Saved {merged_file}")
else:
    print("\nNo data collected.")
