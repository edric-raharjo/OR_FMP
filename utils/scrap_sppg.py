from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup

url = "https://www.sismonbgn.com/data"

headers = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/137.0.0.0 Safari/537.36"
    )
}

response = requests.get(url, headers=headers, timeout=30)
response.raise_for_status()

soup = BeautifulSoup(response.text, "html.parser")

table = soup.find("table")

rows = []
for tr in table.find_all("tr"):
    cols = tr.find_all(["th", "td"])
    rows.append([col.get_text(" ", strip=True) for col in cols])

header = rows[0]
data = rows[1:]

df = pd.DataFrame(data, columns=header)

output_dir = Path("outputs/data")
output_dir.mkdir(parents=True, exist_ok=True)

output_file = output_dir / "current_sppg.csv"
df.to_csv(output_file, index=False)

print(f"Saved {len(df):,} rows to {output_file}")
