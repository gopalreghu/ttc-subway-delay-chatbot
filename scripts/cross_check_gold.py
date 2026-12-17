"""Recomputes the gold answers with pandas (no SQL) and compares them with eval/gold_answers.json.
Also checks the top-N questions for ties at the cut-off.

    python scripts/cross_check_gold.py [--db data/ttc.db]
"""

import argparse
import json
import sqlite3
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from ttc.compare import results_match  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "data" / "ttc.db"))
    a = ap.parse_args()
    con = sqlite3.connect(a.db)
    d = pd.read_sql("SELECT * FROM delays", con)
    st = pd.read_sql("SELECT * FROM stations", con)
    gold = json.loads((ROOT / "eval" / "gold_answers.json").read_text())
    dl = d[d["is_delay"] == 1]
    y = lambda df, yr: df[df["year"] == yr]

    def top(series, n=1):
        s = series.sort_values(ascending=False)
        assert len(s) <= n or s.iloc[n - 1] != s.iloc[n], f"tie at position {n}: {s.head(n + 1).to_dict()}"
        return [[k] for k in s.index[:n]]

    rush = (dl["is_weekend"] == 0) & dl["hour"].isin([7, 8, 9, 16, 17, 18])
    ours = {
        "b01": [[len(d)]],
        "b02": [[len(y(d, 2024))]],
        "b03": [[int(d["min_delay"].max())]],
        "b04": [[d["code"].nunique()]],
        "b05": [[int((d["day_of_week"] == "Monday").sum())]],
        "b06": [[int((d["bound"] == "N").sum())]],
        "b07": [[d["date"].max()]],
        "b08": [[st["station"].nunique()]],
        "b09": top(d.groupby("day_of_week").size()),
        "b10": [[int((d["hour"] == 8).sum())]],
        "g01": [[len(y(dl, 2025))]],
        "g02": [[int(y(d, 2024)["min_delay"].sum())]],
        "g03": [[float(y(dl, 2025)["min_delay"].mean())]],
        "g04": [[100.0 * float((y(d, 2025)["is_delay"] == 0).mean())]],
        "g05": top(y(d, 2025).dropna(subset=["station"]).groupby("station")["min_delay"].sum()),
        "g06": [[int(rush[dl["year"] == 2025].sum())]],
        "g07": [[int((y(dl, 2024)["is_weekend"] == 1).sum())]],
        "g08": [[int((y(dl, 2025)["code"] == "SUDP").sum())]],
        "g09": [[int((y(dl, 2025)["cause"] == "passenger injured or ill").sum())]],
        "g10": [[int(y(d, 2024).loc[y(d, 2024)["cause"] == "person at track level", "min_delay"].sum())]],
        "g11": [[int((y(dl, 2025)["cause"] == "passenger alarm, no problem found").sum())]],
        "g12": [[int((d["code_in_ttc_list"] == 0).sum())]],
        "g13": [[float(y(dl, 2025)["min_gap"].mean())]],
        "g14": top(y(d, 2025)[y(d, 2025)["line"].isin(["1", "2", "3",
                                                       "4"])].groupby("line_name")["min_delay"].sum()),
        "g15": [[len(y(dl, 2025)) / 365.0]],
        "v01": [[int((y(dl, 2025)["station"] == "BLOOR-YONGE").sum())]],
        "v02": [[int((y(dl, 2024)["station"] == "TMU").sum())]],
        "v04": [[int((y(dl, 2025)["line"] == "2").sum())]],
        "v06": [[int((y(dl, 2022)["line"] == "3").sum())]],
        "v14": [[int((y(dl, 2019)["station"] == "SHEPPARD WEST").sum())]],
        "t01": top(y(dl, 2025).groupby("month").size()),
        "t02": [[int(k), int(v)] for k, v in dl[dl["year"].between(2018, 2025)].groupby("year").size().items()],
        "t03": top(y(dl, 2025).groupby("hour").size()),
        "t04": [[int(dl["date"].between("2026-01-01", "2026-03-31").sum())]],
        "t07": [[int(y(d, 2025)["min_delay"].sum() - y(d, 2024)["min_delay"].sum())]],
        "t08": [[int((dl["date"] == "2024-12-25").sum())]],
        "t09": top(y(dl, 2025).dropna(subset=["station"]).groupby("station").size(), 3),
        "t10": [[float(d[(d["year"] == 2026) & (d["month"] == 10)]["min_delay"].sum() / 31.0)]],
    }
    by_date = y(dl, 2025).groupby("date").size().sort_values(ascending=False)
    assert by_date.iloc[0] != by_date.iloc[1], "tie for busiest date"
    ours["t05"] = [[by_date.index[0], int(by_date.iloc[0])]]

    bad = 0
    for qid, rows in ours.items():
        ok, _ = results_match(rows, gold[qid]["rows"], gold[qid]["ordered"])
        if not ok:
            bad += 1
            print(f"MISMATCH {qid}: pandas={rows[:3]} gold={gold[qid]['rows'][:3]}")
    print(f"{len(ours) - bad} of {len(ours)} gold answers reproduced independently with pandas")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
