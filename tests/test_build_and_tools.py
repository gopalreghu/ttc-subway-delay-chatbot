import sqlite3

import pytest

from ttc.db import UnsafeSQL, check_read_only, connect, run_query
from ttc.tools import parse_hour, predict_delay


def test_build_writes_tables_and_flags_unknown_codes(built):
    db, summary = built
    con = sqlite3.connect(db)
    tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"delays", "stations", "codes", "delay_risk_station", "delay_risk_line"} <= tables
    assert con.execute("SELECT COUNT(*) FROM delays WHERE code='XXNEW' AND code_in_ttc_list=0").fetchone()[0] > 0
    assert con.execute("SELECT COUNT(DISTINCT station) FROM delays WHERE station_raw IN ('BLOOR STATION','YONGE BD STATION')").fetchone()[0] == 1
    assert con.execute("SELECT location_type FROM delays WHERE station_raw LIKE 'YONGE-UNIVERSITY%'").fetchone()[0] == "line-wide"
    probs = [r[0] for r in con.execute("SELECT p_delay FROM delay_risk_station")]
    assert probs and all(0 < p < 1 for p in probs)
    assert summary["data_quality"]["rows"] > 1000


def test_predict_tool(built):
    con = connect(built[0])
    out = predict_delay(con, "Bloor", "Monday", "8am")
    assert out["ok"] and out["station"] == "BLOOR-YONGE" and out["day_type"] == "weekday" and out["hour"] == 8
    assert "Line 1" in out["text"] and 0 < out["station_p"] < 1 and 0 < out["line_p"] < 1
    line = predict_delay(con, "Line 2", "saturday", 14)
    assert line["ok"] and line["station"] is None and line["line"] == "2"
    assert not predict_delay(con, "Line 3", "monday", 8)["ok"]           # closed line
    assert not predict_delay(con, "Union", "monday", 3)["ok"]            # subway not running
    assert not predict_delay(con, "Narnia", "monday", 8)["ok"]
    assert parse_hour("5pm") == 17 and parse_hour("12am") == 0 and parse_hour("17:30") == 17 and parse_hour(8) == 8


def test_read_only_guard(built):
    con = connect(built[0])
    for bad in ["DELETE FROM delays", "SELECT 1; DROP TABLE delays", "PRAGMA table_info(delays)",
                "UPDATE delays SET min_delay=0"]:
        with pytest.raises(UnsafeSQL):
            check_read_only(bad)
    assert run_query(con, "SELECT COUNT(*) FROM delays WHERE cause = 'update'")[1] == [(0,)]
    with pytest.raises(sqlite3.OperationalError):        # the connection itself is read-only too
        con.execute("CREATE TABLE x(a)")
