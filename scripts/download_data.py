"""Downloads the TTC subway delay files from Toronto Open Data.

    python scripts/download_data.py            # into data/raw
then rebuild with: python -m ttc build --raw data/raw && python -m ttc gold
"""
from pathlib import Path

import requests

BASE = "https://ckan0.cf.opendata.inter.prod-toronto.ca"
PACKAGE = "ttc-subway-delay-data"
OUT = Path(__file__).resolve().parent.parent / "data" / "raw"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    pkg = requests.get(f"{BASE}/api/3/action/package_show", params={"id": PACKAGE},
                       timeout=60).json()["result"]
    for res in pkg["resources"]:
        url = res.get("url") or ""
        name = url.rsplit("/", 1)[-1]
        if not name.endswith((".xlsx", ".csv")) or "datastore/dump" in url:
            continue
        if "2014" in name or "2017" in name:          # the study uses 2018 onwards
            continue
        r = requests.get(url, timeout=300)
        r.raise_for_status()
        (OUT / name).write_bytes(r.content)
        print(f"saved {name} ({len(r.content) / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
