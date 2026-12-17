"""Forecast tool the chatbot calls for "how likely" questions."""

import re

from .clean import LINE_NAMES, map_station

DAYS = {"monday": "weekday", "tuesday": "weekday", "wednesday": "weekday", "thursday": "weekday",
        "friday": "weekday", "weekday": "weekday", "weekdays": "weekday", "saturday": "saturday",
        "sunday": "sunday", "holiday": "sunday", "weekend": "saturday"}
LINE_WORDS = [("1", r"\bline ?1\b|yonge[- ]university|\byu\b"),
              ("2", r"\bline ?2\b|bloor[- ]danforth|\bbd\b"),
              ("4", r"\bline ?4\b|sheppard line|\bshp\b"), ("3", r"\bline ?3\b|scarborough rt|\bsrt\b")]


def parse_line(text):
    t = (text or "").lower()
    for code, rx in LINE_WORDS:
        if re.search(rx, t):
            return code
    return None


def parse_hour(h):
    """8, '8', '8am', '5pm', '17:30' -> 0-23."""
    if h is None:
        return None
    if isinstance(h, (int, float)):
        return int(h) % 24
    m = re.match(r"\s*(\d{1,2})(?::\d{2})?\s*(am|pm)?\s*$", str(h).lower())
    if not m:
        return None
    hour = int(m.group(1)) % 24
    if m.group(2) == "pm" and hour < 12:
        hour += 12
    if m.group(2) == "am" and hour == 12:
        hour = 0
    return hour


def predict_delay(con, place, day="weekday", hour=8):
    day_type = DAYS.get(str(day or "weekday").strip().lower())
    h = parse_hour(hour)
    if day_type is None:
        return {"ok": False,
                "text": f"I don't recognise the day '{day}'. Use a weekday name, saturday or sunday."}
    if h is None:
        return {"ok": False, "text": f"I don't recognise the hour '{hour}'."}
    if h in (2, 3, 4, 5):
        return {"ok": False,
                "text": "The subway doesn't run between about 2am and 6am, so there is nothing to predict."}

    line = parse_line(place)
    station, _, _ = map_station(place) if line is None else (None, None, None)
    if line == "3":
        return {"ok": False,
                "text": "Line 3 (Scarborough RT) closed on 24 July 2023, so there is no forecast for it."}
    out = {"ok": True, "day_type": day_type, "hour": h, "station": station, "line": line}
    when = f"{day_type}s" if day_type != "weekday" else "weekdays"
    clock = f"{h:02d}:00-{h:02d}:59"
    parts = []
    if station:
        r = con.execute("SELECT p_delay, expected_minutes, hours_with_delay, hours_observed, line, window "
                        "FROM delay_risk_station WHERE station=? AND day_type=? AND hour=?",
                        (station, day_type, h)).fetchone()
        if not r:
            return {"ok": False, "text": f"No forecast for {station} (it may be on the closed Line 3)."}
        p, mins, k, n, line, window = r
        out.update(station_p=p, station_expected_minutes=mins, station_hours_with_delay=k,
                   station_hours_observed=n)
        parts.append(f"{station}, {when} {clock}: a delay starts there in about {100 * p:.1f}% of those hours "
                     f"(history: {int(k)} of {int(n)} hours, {window}). On average {mins:.1f} minutes of delay start there in that hour.")
        out["line"] = line
    if out["line"]:
        r = con.execute("SELECT p_delay, expected_minutes, mean_delays_per_hour FROM delay_risk_line "
                        "WHERE line=? AND day_type=? AND hour=?", (out["line"], day_type, h)).fetchone()
        if r:
            p, mins, mean_d = r
            out.update(line_p=p, line_expected_minutes=mins)
            parts.append(f"Anywhere on {LINE_NAMES[out['line']]} at that time: {100 * p:.0f}% chance of at least one delay "
                         f"(about {mean_d:.2f} delays and {mins:.1f} delay-minutes per hour on average).")
    if not parts:
        return {"ok": False, "text": f"I couldn't match '{place}' to a subway station or line."}
    parts.append("These are averages from past delays, not a live service alert.")
    out["text"] = " ".join(parts)
    return out
