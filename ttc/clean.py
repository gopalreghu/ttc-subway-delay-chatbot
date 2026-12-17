"""Raw TTC delay files -> one clean table plus station and code lookups.

Most of the work is station names: 2,000+ spellings of ~75 stations (cut off at 22 chars,
BD/YUS line tags, ranges like "UNION TO ST ANDREW", renamed stations).
"""

import re

import pandas as pd

# (canonical name, lines, regex aliases on the normalised raw name)
# order only matters for similar names, SHEPPARD WEST has to come before SHEPPARD-YONGE
STATIONS = [
    # Line 1 Yonge-University
    ("FINCH", "1", r"\bFINCH\b(?! WEST)"),
    ("NORTH YORK CENTRE", "1", r"\bN(ORTH)? ?YORK\b|\bNYC\b"),
    ("SHEPPARD WEST", "1", r"\bSHEPPARD WEST\b|\bDOWNSVIEW\b(?! PARK)"),
    ("SHEPPARD-YONGE", "1,4", r"\bSHEPPARD\b|\bYONGE (SHP|SHEP)\b"),
    ("YORK MILLS", "1", r"\bYORK MILLS\b"),
    ("LAWRENCE WEST", "1", r"\bLAWRENCE WEST\b"),
    ("LAWRENCE EAST", "3", r"\bLAWRENCE EAST\b"),
    ("LAWRENCE", "1", r"\bLAWRENCE\b"),
    ("CEDARVALE", "1", r"\bCEDARVALE\b|\bEGLINTON WEST\b"),
    ("EGLINTON", "1", r"\bEGLINTON\b"),
    ("DAVISVILLE", "1", r"\bDAVISVILLE\b"),
    ("ST CLAIR WEST", "1", r"\bST CLAIR WEST\b"),
    ("ST CLAIR", "1", r"\bST CLAIR\b"),
    ("SUMMERHILL", "1", r"\bSUMMERHILL\b"),
    ("ROSEDALE", "1", r"\bROSEDALE\b"),
    ("BLOOR-YONGE", "1,2", r"\bBLOOR\b|\bYONGE (BD|STATION|STN)\b|^YONGE$"),
    ("WELLESLEY", "1", r"\bWELLESLEY\b"),
    ("COLLEGE", "1", r"\bCOLLEGE\b"),
    ("DUNDAS WEST", "2", r"\bDUNDAS WEST\b"),
    ("TMU", "1", r"\bTMU\b|\bDUNDAS\b"),
    ("QUEENS PARK", "1", r"\bQUEENS PARK\b"),
    ("QUEEN", "1", r"\bQUEEN\b"),
    ("KING", "1", r"\bKING\b"),
    ("UNION", "1", r"\bUNION\b"),
    ("ST ANDREW", "1", r"\bST ANDREW\b"),
    ("OSGOODE", "1", r"\bOSGOODE\b"),
    ("ST PATRICK", "1", r"\bST PATRICK\b"),
    ("MUSEUM", "1", r"\bMUSEUM\b"),
    ("ST GEORGE", "1,2", r"\bST GEORGE\b"),
    ("SPADINA", "1,2", r"\bSPADINA\b"),
    ("DUPONT", "1", r"\bDUPONT\b"),
    ("GLENCAIRN", "1", r"\bGLENCAIRN\b|\bGLENCARIN\b"),
    ("YORKDALE", "1", r"\bYORKDALE\b"),
    ("WILSON", "1", r"\bWILSON\b"),
    ("DOWNSVIEW PARK", "1", r"\bDOWNSVIEW PARK\b"),
    ("FINCH WEST", "1", r"\bFINCH WEST\b"),
    ("YORK UNIVERSITY", "1", r"\bYORK UNIVERSITY\b|\bYORK U\b"),
    ("PIONEER VILLAGE", "1", r"\bPIONEER VILLAGE\b"),
    ("HIGHWAY 407", "1", r"\bHIGHWAY 407\b|\bHWY 407\b|\b407\b"),
    ("VAUGHAN METROPOLITAN CENTRE", "1", r"\bVAUGHAN\b|\bVMC\b"),
    # Line 2 Bloor-Danforth
    ("KIPLING", "2", r"\bKIPLING\b"),
    ("ISLINGTON", "2", r"\bISLINGTON\b"),
    ("ROYAL YORK", "2", r"\bROYAL YORK\b"),
    ("OLD MILL", "2", r"\bOLD MILL\b"),
    ("JANE", "2", r"\bJANE\b"),
    ("RUNNYMEDE", "2", r"\bRUNNYMEDE\b"),
    ("HIGH PARK", "2", r"\bHIGH PARK\b"),
    ("KEELE", "2", r"\bKEELE\b"),
    ("LANSDOWNE", "2", r"\bLANSDOWNE\b"),
    ("DUFFERIN", "2", r"\bDUFFERIN\b"),
    ("OSSINGTON", "2", r"\bOSSINGTON\b"),
    ("CHRISTIE", "2", r"\bCHRISTIE\b"),
    ("BATHURST", "2", r"\bBATHURST\b"),
    ("BAY", "2", r"\bBAY\b(?!VIEW)"),
    ("SHERBOURNE", "2", r"\bSHERBOURNE\b"),
    ("CASTLE FRANK", "2", r"\bCASTLE FRANK\b"),
    ("BROADVIEW", "2", r"\bBROADVIEW\b"),
    ("CHESTER", "2", r"\bCHESTER\b"),
    ("PAPE", "2", r"\bPAPE\b"),
    ("DONLANDS", "2", r"\bDONLANDS\b"),
    ("GREENWOOD", "2", r"\bGREENWOOD\b"),
    ("COXWELL", "2", r"\bCOXWELL\b"),
    ("WOODBINE", "2", r"\bWOODBINE\b"),
    ("MAIN STREET", "2", r"\bMAIN STREET\b|\bMAIN ST\b|\bMAIN\b"),
    ("VICTORIA PARK", "2", r"\bVICTORIA PARK\b|\bVIC PARK\b"),
    ("WARDEN", "2", r"\bWARDEN\b"),
    ("KENNEDY", "2,3", r"\bKENNEDY\b"),
    # Line 3 Scarborough RT (closed 24 July 2023)
    ("ELLESMERE", "3", r"\bELLESMERE\b"),
    ("MIDLAND", "3", r"\bMIDLAND\b"),
    ("SCARBOROUGH CENTRE", "3", r"\bSCARB(OROUGH)? ?(CTR|CENTRE|CENTER|TOWN)\b|\bSCARB CTR\b"),
    ("MCCOWAN", "3", r"\bMC ?COWAN\b"),
    # Line 4 Sheppard
    ("BAYVIEW", "4", r"\bBAYVIEW\b"),
    ("BESSARION", "4", r"\bBESSARION\b"),
    ("LESLIE", "4", r"\bLESLIE\b"),
    ("DON MILLS", "4", r"\bDON MILLS\b"),
]
_STATION_RES = [(name, lines, re.compile(rx)) for name, lines, rx in STATIONS]

FACILITY = re.compile(r"YARD|CARHOUSE|HOSTLER|GUNN|CONTROL|BUILDING|SHOP|SUBSTATION|\bSUB STATION|PORTAL|TUNNEL ONLY|"
                      r"EMERGENCY|\bEE\b|DIVISION|MIGRATION")
LINE_WIDE = re.compile(r"UNIVERSITY AND|YONGE ?-? ?UNIVERSITY|BLOOR ?-? ?DANFORTH|\bLINE ?[1-4]\b|SUBWAY$|"
                       r"SRT LINE|RAPID TRA|SCARBOROUGH R(T|APID)|\bENTIRE\b|ALL STATIONS|SYSTEM ?WIDE|"
                       r"YUS/BD|YU/BD|^YONGE ?/? ?UNIVE|SHEPPARD LINE|SHEPPARD SUBWAY|TORONTO TRANSIT|VARIOUS|^YUS$|"
                       r"SUBWAY CLOSURE|EARLY ACCESS|CHANGE OVERS")

LINE_CODES = {"YU": "1", "YUS": "1", "BD": "2", "SRT": "3", "SHP": "4", "SHEP": "4"}
LINE_NAMES = {"1": "Line 1 Yonge-University", "2": "Line 2 Bloor-Danforth", "3": "Line 3 Scarborough RT",
              "4": "Line 4 Sheppard", "multi": "more than one line"}


def normalise_name(raw):
    s = str(raw or "").upper()
    s = s.replace("ST.", "ST ").replace("'", "").replace("’", "")
    s = re.sub(r"[^A-Z0-9&/ -]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def map_station(raw):
    """Returns (station or None, location_type, lines).

    location_type: station / between stations / line-wide / yard/facility / unknown.
    For ranges ("UNION TO ST ANDREW") the first station named is used.
    """
    s = normalise_name(raw)
    if not s:
        return None, "unknown", None
    if FACILITY.search(s):
        return None, "yard/facility", None
    hits = []
    for name, lines, rx in _STATION_RES:
        m = rx.search(s)
        if m:
            # skip LAWRENCE if LAWRENCE WEST already matched, etc.
            if any(h[2] <= m.start() < h[3] for h in hits):
                continue
            hits.append((name, lines, m.start(), m.end()))
    if not hits:
        return (None, "line-wide", None) if LINE_WIDE.search(s) else (None, "unknown", None)
    if LINE_WIDE.search(s) and len(hits) <= 1 and re.search(r"LINE|SUBWAY|UNIVERSITY AND|DANFORTH", s) \
            and not re.search(r"STATION|STN", s):
        return None, "line-wide", None
    hits.sort(key=lambda h: h[2])
    name, lines = hits[0][0], hits[0][1]
    kind = "between stations" if len(hits) > 1 else "station"
    return name, kind, lines


def clean_line(raw):
    s = re.sub(r"\s+", "", str(raw or "").upper())
    if s in LINE_CODES:
        return LINE_CODES[s]
    parts = [p for p in re.split(r"[/&,-]|AND|LINES?", s) if p]
    found = {LINE_CODES[p] for p in parts if p in LINE_CODES}
    if len(found) > 1:
        return "multi"
    if len(found) == 1:
        return found.pop()
    return None


# delay codes
def _fix_text(s):
    """Some descriptions were saved as UTF-8 twice ('â\x80\x93' instead of an en dash)."""
    if not isinstance(s, str):
        return s
    try:
        s = s.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        pass
    return re.sub(r"\s+", " ",
                  s.replace("–", "-").replace("—", "-").replace("“", '"').replace("”", '"')).strip()


PREFIX_GROUP = {"EU": "train equipment", "ER": "train equipment",
                "MU": "miscellaneous", "MR": "miscellaneous",
                "PU": "track, signals & stations", "PR": "track, signals & stations",
                "SU": "security", "SR": "security",
                "TU": "operations & staff", "TR": "operations & staff"}

# cause groups, first match on the description wins
CAUSE_RULES = [
    ("passenger injured or ill", r"INJURED/ILL|ESCL|ELEV\. INCIDENT|STAIRWAY INCIDENT|MEDICAL"),
    ("passenger alarm, no problem found", r"^PAA|PASSENGER ALARM|EAS ACTIVATED"),
    ("person at track level", r"PRIORITY ONE|UNAUTHORIZED AT TRACK|TRACK LEVEL"),
    ("disorderly, assault or police",
     r"DISORDERLY|ASSAULT|ASSUALT|ROBBERY|POLICE|BOMB|SUSPICIOUS|SECURITY|GRAFFITI|HOLD-UP"),
    ("doors", r"DOOR"),
    ("fire or smoke", r"FIRE|SMOKE"),
    ("weather", r"WEATHER|ICE/SNOW|FORCE MAJEURE"),
    ("signals & train control",
     r"SIGNAL|ATC|SPEED CONTROL|AXLE COUNTER|BEACON|ZONE CONTROLLER|LINE CONTROLLER|SCADA|TRAIN STOPS|CSS"),
    ("track & power",
     r"TRACK|RAIL|SWITCH|TRACTION POWER|INSULATED JOINT|STRUCTURE|POWER|ELECTRICAL|VOLTAGE|WORK ZONE"),
    ("staffing", r"NO OPERATOR|NO COLLECTOR|NO CREW|WORK REFUSAL|LABOUR|NOT IN POS"),
    ("operator error", r"OPERATOR|OVERSHOT|OVERSPEED|VIOLATED|REVERSAL|SUPERVISORY|TOWER CONTROLLER|KEYS"),
    ("train equipment",
     r"BRAKE|BODY|COUPLER|PROPULSION|MOTOR|TRUCK|AIR|TRAINLINE|CAB|EQUIPMENT|RC&S|LIGHTING|WORK VEHICLE|YARD"),
    ("unsanitary vehicle", r"UNSANITARY"),
    ("planned closure", r"CLOSURES - PLANNED|PLANNED"),
]


def cause_group(description, code):
    if not isinstance(description, str) or not description:
        return "other / not in TTC code list"
    d = description.upper()
    for name, rx in CAUSE_RULES:
        if re.search(rx, d):
            return name
    return "other"


def load_codes(ttc_dir):
    """Code descriptions from the CSV key, plus the SRT codes that are only in the old XLSX key."""
    c = pd.read_csv(ttc_dir / "code-descriptions.csv", encoding="utf-8")
    c = c.rename(columns={"CODE": "code", "DESCRIPTION": "description"})[["code", "description"]]
    rows = [c]
    x = ttc_dir / "ttc-subway-delay-codes.xlsx"
    if x.exists():
        raw = pd.read_excel(x, header=None)
        for code_col, desc_col in [(2, 3), (6, 7)]:
            part = raw[[code_col, desc_col]].dropna()
            part.columns = ["code", "description"]
            part = part[part["code"].astype(str).str.fullmatch(r"[A-Z0-9]{2,6}")]
            rows.append(part)
    codes = pd.concat(rows, ignore_index=True)
    codes["code"] = codes["code"].astype(str).str.strip().str.upper()
    codes["description"] = codes["description"].map(_fix_text).str.upper()
    return codes.drop_duplicates("code", keep="first").reset_index(drop=True)


def load_raw(ttc_dir):
    frames = []
    for f in sorted(ttc_dir.glob("*.xlsx")):
        if "codes" in f.name or "readme" in f.name:
            continue
        for sheet, df in pd.read_excel(f, sheet_name=None).items():
            df["source"] = f"{f.name}:{sheet}"
            frames.append(df)
    for f in sorted(ttc_dir.glob("ttc-subway-delay-data-since-*.csv")):
        df = pd.read_csv(f).drop(columns=["_id"], errors="ignore")
        df["source"] = f.name
        frames.append(df)
    if not frames:
        raise FileNotFoundError(f"no TTC subway delay files found in {ttc_dir}")
    return pd.concat(frames, ignore_index=True)


def clean(raw, codes):
    d = raw.rename(columns={"Date": "date", "Time": "time", "Day": "day", "Station": "station_raw",
                            "Code": "code",
                            "Min Delay": "min_delay", "Min Gap": "min_gap", "Bound": "bound",
                            "Line": "line_raw",
                            "Vehicle": "vehicle"})
    d["date"] = pd.to_datetime(d["date"]).dt.normalize()
    t = d["time"].astype(str).str.extract(r"(\d{1,2}):(\d{2})").astype(float)
    d["hour"] = t[0].astype("Int64")
    d["minute"] = t[1].astype("Int64")
    d = d[d["hour"].notna()].copy()
    d["ts"] = d["date"] + pd.to_timedelta(d["hour"].astype(int),
                                          unit="h") + pd.to_timedelta(d["minute"].astype(int), unit="m")
    d["day_of_week"] = d["date"].dt.day_name()
    d["is_weekend"] = d["date"].dt.day_of_week >= 5
    d["year"] = d["date"].dt.year
    d["month"] = d["date"].dt.month
    mapped = d["station_raw"].map(lambda s: map_station(s))
    d["station"] = [m[0] for m in mapped]
    d["location_type"] = [m[1] for m in mapped]
    station_lines = [m[2] for m in mapped]
    d["line"] = d["line_raw"].map(clean_line)
    # where the line field is blank, use the station's line if it serves only one line
    one_line = pd.Series([sl if sl and "," not in sl else None for sl in station_lines], index=d.index)
    d["line"] = d["line"].fillna(one_line)
    d["line_name"] = d["line"].map(LINE_NAMES)
    d["code"] = d["code"].astype(str).str.strip().str.upper()
    desc = dict(zip(codes["code"], codes["description"]))
    d["code_description"] = d["code"].map(desc)
    d["code_in_ttc_list"] = d["code_description"].notna()
    d["code_group"] = d["code"].str[:2].map(PREFIX_GROUP).fillna("unknown prefix")
    d["cause"] = [cause_group(x, c) for x, c in zip(d["code_description"], d["code"])]
    d["min_delay"] = pd.to_numeric(d["min_delay"], errors="coerce").fillna(0).astype(int)
    d["min_gap"] = pd.to_numeric(d["min_gap"], errors="coerce").fillna(0).astype(int)
    d["is_delay"] = d["min_delay"] > 0
    d["bound"] = d["bound"].where(d["bound"].astype(str).str.fullmatch(r"[NSEW]"))
    d = d.sort_values("ts").reset_index(drop=True)
    d.insert(0, "incident_id", range(1, len(d) + 1))
    cols = ["incident_id", "date", "ts", "year", "month", "day_of_week", "is_weekend", "hour",
            "station", "station_raw",
            "location_type", "line", "line_name", "line_raw", "bound", "code", "code_description",
            "code_in_ttc_list",
            "code_group", "cause", "min_delay", "min_gap", "is_delay", "vehicle", "source"]
    return d[cols]


def stations_table():
    rows = []
    for name, lines, _ in STATIONS:
        for ln in lines.split(","):
            rows.append({"station": name, "line": ln, "line_name": LINE_NAMES[ln],
                         "closed": "2023-07-24" if ln == "3" else None})
    return pd.DataFrame(rows)


def quality_report(d):
    return {
        "rows": int(len(d)),
        "date_range": [str(d["date"].min().date()), str(d["date"].max().date())],
        "rows_with_a_station": int(d["station"].notna().sum()),
        "share_with_a_station_pct": round(100 * d["station"].notna().mean(), 1),
        "location_types": d["location_type"].value_counts().to_dict(),
        "raw_station_spellings": int(d["station_raw"].nunique()),
        "canonical_stations": int(d["station"].nunique()),
        "rows_with_code_missing_from_ttc_list": int((~d["code_in_ttc_list"]).sum()),
        "codes_missing_from_ttc_list": int(d.loc[~d["code_in_ttc_list"], "code"].nunique()),
        "rows_with_line": int(d["line"].notna().sum()),
        "delays_over_0_min": int(d["is_delay"].sum()),
    }
