import random
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

CODES = """_id,CODE,DESCRIPTION
1,SUDP,DISORDERLY PATRON
2,MUPAA,PAA - NO TROUBLE FOUND
3,EUDO,DOOR PROBLEMS RE:FAULTY EQUIPMENT
4,MUIS,INJURED/ILL CUSTOMER IN STATION - TRANSPORTED
5,PUSTC,SIGNALS - TRACK CIRCUIT PROBLEMS
"""
STATIONS = ["BLOOR STATION", "YONGE BD STATION", "UNION STATION", "DUNDAS STATION", "TMU STATION",
            "EGLINTON WEST STATION", "KIPLING STATION", "SHEPPARD STATION", "FINCH STATION",
            "KENNEDY BD STATION"]
LINES = {"BLOOR STATION": "YU", "YONGE BD STATION": "BD", "UNION STATION": "YU", "DUNDAS STATION": "YU",
         "TMU STATION": "YU", "EGLINTON WEST STATION": "YU", "KIPLING STATION": "BD",
         "SHEPPARD STATION": "SHP",
         "FINCH STATION": "YU", "KENNEDY BD STATION": "BD"}


@pytest.fixture(scope="session")
def raw_dir(tmp_path_factory):
    """Small fake TTC download in the real file formats (CSV since 2025)."""
    d = tmp_path_factory.mktemp("raw")
    (d / "code-descriptions.csv").write_text(CODES, encoding="utf-8")
    rng = random.Random(0)
    rows = ["_id,Date,Time,Day,Station,Code,Min Delay,Min Gap,Bound,Line,Vehicle"]
    import datetime as dt
    day = dt.date(2023, 8, 1)
    i = 0
    while day <= dt.date(2026, 10, 31):
        for _ in range(rng.randint(2, 6)):
            st = rng.choice(STATIONS)
            hour = rng.choice([6, 7, 8, 8, 8, 9, 12, 17, 17, 22])
            code = rng.choice(["SUDP", "MUPAA", "EUDO", "MUIS", "PUSTC", "XXNEW"])
            delay = rng.choice([0, 0, 3, 5, 8])
            i += 1
            rows.append(f"{i},{day.isoformat()},{hour:02d}:{rng.randint(0, 59):02d},{day.strftime('%A')},{st},{code},"
                        f"{delay},{delay + 4 if delay else 0},N,{LINES[st]},5000")
        day += dt.timedelta(days=1)
    rows.append(f"{i + 1},2025-03-03,08:10,Monday,YONGE-UNIVERSITY AND B,MUPAA,0,0,,YU/BD,0")
    (d / "ttc-subway-delay-data-since-2025.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    return d


@pytest.fixture(scope="session")
def built(raw_dir, tmp_path_factory):
    from ttc.build import build
    out = tmp_path_factory.mktemp("built")
    summary = build(raw_dir, out / "ttc.db", out / "results")
    return out / "ttc.db", summary
