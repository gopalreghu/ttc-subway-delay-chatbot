"""Delay risk by station, day type and hour.

Unit: station x date x hour. Outcome: at least one 1+ min delay started there in that hour.
Models: global rate, station rate, station x hour, shrunk (station x day type x hour pulled
toward the line pattern, strength picked on a validation period) and a GBM.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

HOURS = list(range(6, 24)) + [0, 1]  # service hours (Sundays start at 8)
DAY_TYPES = ("weekday", "saturday", "sunday")
EXCLUDE_LINES = {"3"}                           # Line 3 closed on 24 July 2023


def day_type(dates):
    dow = dates.dt.day_of_week
    return pd.Series(np.select([dow <= 4, dow == 5], ["weekday", "saturday"], "sunday"), index=dates.index)


def station_universe(stations):
    s = stations[~stations["line"].isin(EXCLUDE_LINES)]["station"].unique().tolist()
    return sorted(s)


def build_grid(d, stations, start, end):
    """Every station x date x service hour in [start, end], with the delay outcome."""
    dates = pd.date_range(start, end, freq="D")
    grid = pd.MultiIndex.from_product([stations, dates, HOURS], names=["station", "date",
                                                                       "hour"]).to_frame(index=False)
    ev = d[d["station"].isin(stations) & d["is_delay"] & d["date"].between(dates[0], dates[-1])]
    agg = ev.groupby(["station", "date", "hour"]).agg(delays=("incident_id", "size"),
                                                      minutes=("min_delay", "sum")).reset_index()
    agg["hour"] = agg["hour"].astype(int)
    grid = grid.merge(agg, on=["station", "date", "hour"], how="left")
    grid[["delays", "minutes"]] = grid[["delays", "minutes"]].fillna(0)
    grid["y"] = (grid["delays"] > 0).astype(np.int8)
    grid["day_type"] = day_type(grid["date"])
    grid["dow"] = grid["date"].dt.day_of_week
    grid["month"] = grid["date"].dt.month
    return grid


@dataclass
class ShrunkModel:
    m: float                                  # prior strength, in station-days
    cells: pd.DataFrame | None = None         # station x day_type x hour -> p, minutes
    station_line: dict | None = None
    global_rate: float = 0.0

    def fit(self, grid, station_line):
        g = grid.assign(line=grid["station"].map(station_line))
        self.station_line = station_line
        self.global_rate = float(g["y"].mean())
        line_cell = g.groupby(["line", "day_type", "hour"]).agg(lk=("y", "sum"), ln=("y", "size"),
                                                                lmin=("minutes", "mean"))
        line_cell["line_rate"] = line_cell["lk"] / line_cell["ln"]
        line_avg = g.groupby("line")["y"].mean().rename("line_avg")
        st = g.groupby("station").agg(sk=("y", "sum"), sn=("y", "size"))
        st["line"] = st.index.map(station_line)
        la = st["line"].map(line_avg)
        st["station_level"] = ((st["sk"] + 50 * la) / (st["sn"] + 50) / la.where(la > 0)).fillna(1.0)
        cell = g.groupby(["station", "day_type", "hour"]).agg(k=("y", "sum"), n=("y", "size"),
                                                              mins=("minutes", "sum")).reset_index()
        cell["line"] = cell["station"].map(station_line)
        cell = cell.merge(line_cell[["line_rate", "lmin"]].reset_index(), on=["line", "day_type",
                                                                              "hour"], how="left")
        cell["level"] = cell["station"].map(st["station_level"])
        prior = (cell["line_rate"].fillna(self.global_rate) * cell["level"]).clip(1e-4, 0.95)
        cell["p"] = (cell["k"] + self.m * prior) / (cell["n"] + self.m)
        prior_min = cell["lmin"].fillna(0.0) * cell["level"]
        cell["expected_minutes"] = (cell["mins"] + self.m * prior_min) / (cell["n"] + self.m)
        self.cells = cell[["station", "line", "day_type", "hour", "p", "expected_minutes", "k", "n"]]
        return self

    def predict(self, grid):
        out = grid[["station", "day_type", "hour"]].merge(self.cells, on=["station", "day_type",
                                                                          "hour"], how="left")
        return out["p"].fillna(self.global_rate).to_numpy()


def brier(y, p):
    return float(np.mean((np.asarray(p) - np.asarray(y)) ** 2))


def logloss(y, p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def simple_rates(train, test, keys, m=20.0):
    gr = train["y"].mean()
    if not keys:
        return np.full(len(test), gr)
    r = train.groupby(keys)["y"].agg(["sum", "size"])
    r["p"] = (r["sum"] + m * gr) / (r["size"] + m)
    return test[keys].merge(r["p"].reset_index(), on=keys, how="left")["p"].fillna(gr).to_numpy()


def gbm_predict(train, test, station_line, seed=0):
    from sklearn.ensemble import HistGradientBoostingClassifier
    cats = sorted(train["station"].unique())
    code = {s: i for i, s in enumerate(cats)}

    def X(g):
        return np.column_stack([g["station"].map(code).fillna(-1).to_numpy(),
                                g["station"].map(station_line).astype(int).to_numpy(),
                                g["hour"].to_numpy(), g["dow"].to_numpy(), g["month"].to_numpy()])
    clf = HistGradientBoostingClassifier(categorical_features=[0, 1], max_iter=300, learning_rate=0.05,
                                         max_leaf_nodes=31, l2_regularization=1.0, random_state=seed,
                                         early_stopping=True, validation_fraction=0.1)
    clf.fit(X(train), train["y"].to_numpy())
    return clf.predict_proba(X(test))[:, 1]


def calibration(y, p, bins=10):
    df = pd.DataFrame({"y": y, "p": p})
    df["bin"] = pd.qcut(df["p"], q=bins, duplicates="drop")
    t = df.groupby("bin", observed=True).agg(predicted=("p", "mean"), actual=("y", "mean"),
                                             n=("y", "size")).reset_index(drop=True)
    return t


def evaluate(d, stations_df, train_start, train_end, test_start,
             test_end, val_months=6):
    """Picks the prior strength on the last `val_months` of training, then scores every model on the test window."""
    stations = station_universe(stations_df)
    station_line = (stations_df[stations_df["station"].isin(stations) & ~stations_df["line"].isin(EXCLUDE_LINES)]
                    .groupby("station")["line"].first().to_dict())
    full = build_grid(d, stations, train_start, test_end)
    train = full[full["date"] <= train_end]
    test = full[full["date"] >= test_start]
    val_start = (pd.Timestamp(train_end) - pd.DateOffset(months=val_months) + pd.Timedelta(days=1))
    fit_part, val_part = train[train["date"] < val_start], train[train["date"] >= val_start]

    tuning = []
    for m in (10, 40, 160, 640, 2560, 10240):
        p = ShrunkModel(m).fit(fit_part, station_line).predict(val_part)
        tuning.append({"m": m, "val_logloss": logloss(val_part["y"], p)})
    best_m = min(tuning, key=lambda r: r["val_logloss"])["m"]

    preds = {
        "global": simple_rates(train, test, []),
        "station": simple_rates(train, test, ["station"]),
        "hour": simple_rates(train, test, ["station", "hour"]),
        "shrunk": ShrunkModel(best_m).fit(train, station_line).predict(test),
        "gbm": gbm_predict(train, test, station_line),
    }
    y = test["y"].to_numpy()
    base = logloss(y, preds["global"])
    rows = []
    for name, p in preds.items():
        ll = logloss(y, p)
        rows.append({"model": name, "test_logloss": ll, "test_brier": brier(y, p),
                     "logloss_skill_vs_global_pct": 100 * (1 - ll / base)})
    scores = pd.DataFrame(rows)
    best = scores.sort_values("test_logloss").iloc[0]["model"]
    return {
        "train": [train_start, train_end], "test": [test_start, test_end],
        "stations": len(stations), "test_cells": int(len(test)), "test_base_rate": float(y.mean()),
        "tuning": pd.DataFrame(tuning), "best_m": best_m, "scores": scores, "best_model": best,
        "calibration_shrunk": calibration(y, preds["shrunk"]),
        "station_line": station_line,
    }


def fit_final(d, stations_df, start, end, m):
    """Final table for the chatbot, fitted on everything in [start, end]."""
    stations = station_universe(stations_df)
    station_line = (stations_df[stations_df["station"].isin(stations) & ~stations_df["line"].isin(EXCLUDE_LINES)]
                    .groupby("station")["line"].first().to_dict())
    grid = build_grid(d, stations, start, end)
    model = ShrunkModel(m).fit(grid, station_line)
    t = model.cells.rename(columns={"k": "hours_with_delay", "n": "hours_observed", "p": "p_delay"})
    t["window"] = f"{start} to {end}"
    return t


# whole-line forecasts
def build_line_grid(d, start, end, lines=("1", "2", "4")):
    """Every line x date x service hour: did any delay of 1+ minute start anywhere on that line?"""
    dates = pd.date_range(start, end, freq="D")
    grid = pd.MultiIndex.from_product([list(lines), dates, HOURS], names=["line", "date",
                                                                          "hour"]).to_frame(index=False)
    ev = d[d["line"].isin(lines) & d["is_delay"] & d["date"].between(dates[0], dates[-1])]
    agg = ev.groupby(["line", "date", "hour"]).agg(delays=("incident_id", "size"),
                                                   minutes=("min_delay", "sum")).reset_index()
    agg["hour"] = agg["hour"].astype(int)
    grid = grid.merge(agg, on=["line", "date", "hour"], how="left")
    grid[["delays", "minutes"]] = grid[["delays", "minutes"]].fillna(0)
    grid["y"] = (grid["delays"] > 0).astype(np.int8)
    grid["day_type"] = day_type(grid["date"])
    grid["dow"] = grid["date"].dt.day_of_week
    grid["month"] = grid["date"].dt.month
    return grid


def line_cells(grid, m):
    """line x day_type x hour rate, shrunk toward the line x hour rate."""
    lh = grid.groupby(["line", "hour"]).agg(hk=("y", "sum"), hn=("y", "size"), hmin=("minutes",
                                                                                     "mean")).reset_index()
    lh["prior"] = lh["hk"] / lh["hn"]
    c = grid.groupby(["line", "day_type", "hour"]).agg(k=("y", "sum"), n=("y", "size"),
                                                       mins=("minutes", "sum"),
                                                       mean_delays=("delays", "mean")).reset_index()
    c = c.merge(lh[["line", "hour", "prior", "hmin"]], on=["line", "hour"])
    c["p"] = (c["k"] + m * c["prior"]) / (c["n"] + m)
    c["expected_minutes"] = (c["mins"] + m * c["hmin"]) / (c["n"] + m)
    return c


def evaluate_lines(d, train_start, train_end, test_start, test_end):
    full = build_line_grid(d, train_start, test_end)
    train = full[full["date"] <= train_end]
    test = full[full["date"] >= test_start]
    keyed = lambda cells: test[["line", "day_type", "hour"]].merge(cells, on=["line", "day_type",
                                                                              "hour"], how="left")["p"].to_numpy()
    preds = {
        "global": simple_rates(train, test, []),
        "line": simple_rates(train, test, ["line"]),
        "line x hour": simple_rates(train, test, ["line", "hour"]),
        "line x day type x hour": keyed(line_cells(train, 20)),
    }
    y = test["y"].to_numpy()
    base = logloss(y, preds["global"])
    rows = [{"model": k, "test_logloss": logloss(y, p), "test_brier": brier(y, p),
             "logloss_skill_vs_global_pct": 100 * (1 - logloss(y, p) / base)} for k, p in preds.items()]
    return {"scores": pd.DataFrame(rows), "test_base_rate": float(y.mean()), "test_cells": int(len(test)),
            "calibration": calibration(y, preds["line x day type x hour"])}


def fit_final_lines(d, start, end, m=20):
    c = line_cells(build_line_grid(d, start, end), m)
    t = c[["line", "day_type", "hour", "p", "expected_minutes", "mean_delays", "k", "n"]].rename(
        columns={"p": "p_delay", "k": "hours_with_delay", "n": "hours_observed",
                 "mean_delays": "mean_delays_per_hour"})
    t["window"] = f"{start} to {end}"
    return t
