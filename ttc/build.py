"""Builds data/ttc.db: clean delays, lookups, forecast tables and model scores."""

import json
import sqlite3

import pandas as pd

from .clean import clean, load_codes, load_raw, quality_report, stations_table, cause_group, PREFIX_GROUP
from .predict import evaluate, evaluate_lines, fit_final, fit_final_lines

# model windows. Line 3 closed 24 July 2023 so start from Aug 2023
TRAIN = ("2023-08-01", "2025-10-31")
TEST = ("2025-11-01", "2026-10-31")
FINAL = ("2023-08-01", "2026-10-31")


def build(ttc_dir, db_path, reports):
    raw = load_raw(ttc_dir)
    codes = load_codes(ttc_dir)
    d = clean(raw, codes)
    stations = stations_table()

    ev = evaluate(d, stations, TRAIN[0], TRAIN[1], TEST[0], TEST[1])
    lv = evaluate_lines(d, TRAIN[0], TRAIN[1], TEST[0], TEST[1])
    risk_station = fit_final(d, stations, FINAL[0], FINAL[1], ev["best_m"])
    risk_line = fit_final_lines(d, FINAL[0], FINAL[1])

    codes_out = codes.copy()
    codes_out["cause"] = [cause_group(x, c) for x, c in zip(codes_out["description"], codes_out["code"])]
    codes_out["code_group"] = codes_out["code"].str[:2].map(PREFIX_GROUP).fillna("unknown prefix")
    missing = sorted(set(d.loc[~d["code_in_ttc_list"], "code"]) - set(codes_out["code"]))
    codes_out = pd.concat([codes_out, pd.DataFrame({"code": missing, "description": None,
                                                    "cause": "other / not in TTC code list",
                                                    "code_group": [PREFIX_GROUP.get(c[:2], "unknown prefix") for c in missing]})],
                          ignore_index=True)

    out = d.copy()
    out["date"] = out["date"].dt.strftime("%Y-%m-%d")
    out["ts"] = out["ts"].dt.strftime("%Y-%m-%d %H:%M")
    for c in ("is_weekend", "is_delay", "code_in_ttc_list"):
        out[c] = out[c].astype(int)
    out["hour"] = out["hour"].astype(int)
    out = out.drop(columns=["source"])

    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()
    con = sqlite3.connect(db_path)
    out.to_sql("delays", con, index=False)
    stations.to_sql("stations", con, index=False)
    codes_out.to_sql("codes", con, index=False)
    risk_station.to_sql("delay_risk_station", con, index=False)
    risk_line.to_sql("delay_risk_line", con, index=False)
    for sql in ["CREATE INDEX ix_delays_date ON delays(date)",
                "CREATE INDEX ix_delays_station ON delays(station)",
                "CREATE INDEX ix_delays_line ON delays(line)", "CREATE INDEX ix_delays_code ON delays(code)"]:
        con.execute(sql)
    con.commit()
    con.close()

    reports.mkdir(parents=True, exist_ok=True)
    q = quality_report(d)
    summary = {
        "data_quality": q,
        "station_model": {"train": TRAIN, "test": TEST, "best_prior_strength": ev["best_m"],
                          "stations": ev["stations"],
                          "test_hours": ev["test_cells"],
                          "test_base_rate_pct": round(100 * ev["test_base_rate"], 2),
                          "scores": ev["scores"].round(5).to_dict(orient="records")},
        "line_model": {"test_base_rate_pct": round(100 * lv["test_base_rate"], 2),
                       "test_hours": lv["test_cells"],
                       "scores": lv["scores"].round(5).to_dict(orient="records")},
        "delays_per_day": {"train": round(float(d[(d["date"] >= TRAIN[0]) & (d["date"] <= TRAIN[1])]["is_delay"].sum()
                                                / pd.date_range(*TRAIN).size), 2),
                           "test": round(float(d[(d["date"] >= TEST[0]) & (d["date"] <= TEST[1])]["is_delay"].sum()
                                               / pd.date_range(*TEST).size), 2)},
    }
    (reports / "build_summary.json").write_text(json.dumps(summary, indent=2, default=str))
    ev["tuning"].to_csv(reports / "station_model_tuning.csv", index=False)
    ev["calibration_shrunk"].to_csv(reports / "station_model_calibration.csv", index=False)
    lv["calibration"].to_csv(reports / "line_model_calibration.csv", index=False)
    write_model_report(summary, ev, lv, reports / "PREDICTION_MODEL.md")
    return summary


def _md(df, digits=4):
    cols = list(df.columns)
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for r in df.astype(object).itertuples(index=False):
        lines.append("| " + " | ".join(f"{v:.{digits}f}" if isinstance(v, float) else str(v) for v in r) + " |")
    return "\n".join(lines)


def write_model_report(s, ev, lv, path):
    st = s["station_model"]
    path.write_text(f"""# Delay forecaster: test results

Trained on {TRAIN[0]} to {TRAIN[1]} and tested on {TEST[0]} to {TEST[1]}, a year the model never saw.
"Log loss" and "Brier" are standard scores for probability forecasts (lower is better). "Skill" is the
improvement in log loss over always predicting the overall average.

## Whole line (any delay on Line 1, 2 or 4 in a given hour)

At least one delay started in {s['line_model']['test_base_rate_pct']}% of line-hours in the test year
({s['line_model']['test_hours']:,} line-hours).

{_md(lv['scores'])}

Calibration of the line x day type x hour model on the test year (predicted vs actual share of hours with a delay):

{_md(lv['calibration'])}

## One station (a delay starting at that station in a given hour)

This is much harder. A delay started in only {st['test_base_rate_pct']}% of station-hours
({st['test_hours']:,} station-hours, {st['stations']} stations on Lines 1, 2 and 4).
The prior strength for the shrunk model ({st['best_prior_strength']}) was chosen on the last 6 months of
the training window.

{_md(ev['scores'])}

Calibration of the shrunk model on the test year:

{_md(ev['calibration_shrunk'])}

## Notes

- Hour of day, day type and line are useful predictors. The line-level forecast is
  {lv['scores'].iloc[-1]['logloss_skill_vs_global_pct']:.1f}% better than a flat average.
- For a single station in a single hour the signal is weak (about
  {ev['scores'].set_index('model').loc['shrunk', 'logloss_skill_vs_global_pct']:.1f}% better than a flat average),
  so the chatbot tells you how rare a delay is there.
- Delays rose from {s['delays_per_day']['train']} a day in the training window to {s['delays_per_day']['test']}
  in the test year, so forecasts fitted on older data run a little low. The chatbot's tables are refitted on
  everything from {FINAL[0]} to {FINAL[1]}.
- Gradient-boosted trees scored about the same as the shrunk table. The table is used because every number
  in it can be explained ("this station, weekdays at 8am, k of n hours had a delay").
""")
