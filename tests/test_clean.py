from ttc.clean import cause_group, clean_line, map_station


def test_station_aliases_and_renames():
    cases = {
        "BLOOR STATION": "BLOOR-YONGE", "YONGE BD STATION": "BLOOR-YONGE",
        "YONGE SHP STATION": "SHEPPARD-YONGE",
        "DUNDAS STATION": "TMU", "TMU STATION": "TMU", "DUNDAS WEST STATION": "DUNDAS WEST",
        "EGLINTON WEST STATION": "CEDARVALE", "CEDARVALE YU STATION": "CEDARVALE",
        "EGLINTON STATION": "EGLINTON",
        "DOWNSVIEW STATION": "SHEPPARD WEST", "DOWNSVIEW PARK STATION": "DOWNSVIEW PARK",
        "SHEPPARD STATION": "SHEPPARD-YONGE", "SHEPPARD WEST STATION": "SHEPPARD WEST",
        "LAWRENCE WEST STATION": "LAWRENCE WEST", "LAWRENCE STATION": "LAWRENCE",
        "LAWRENCE EAST STATION": "LAWRENCE EAST",
        "ST CLAIR WEST STATION": "ST CLAIR WEST", "ST. CLAIR STATION": "ST CLAIR",
        "QUEEN'S PARK STATION": "QUEENS PARK", "QUEEN STATION": "QUEEN", "BAY STATION": "BAY",
        "BAYVIEW STATION": "BAYVIEW",
        "VMC STATION - PLATFORM 1": "VAUGHAN METROPOLITAN CENTRE",
        "VAUGHAN MC STATION": "VAUGHAN METROPOLITAN CENTRE",
        "NORTH YORK CTR STATION": "NORTH YORK CENTRE", "SCARB CTR STATION": "SCARBOROUGH CENTRE",
        "MC COWAN STATION": "MCCOWAN", "GLENCARIN STATION": "GLENCAIRN", "HWY 407 STATION": "HIGHWAY 407",
    }
    for raw, want in cases.items():
        assert map_station(raw)[0] == want, raw


def test_location_types():
    assert map_station("UNION TO ST ANDREW") == ("UNION", "between stations", "1")
    assert map_station("GREENWOOD YARD")[1] == "yard/facility"
    assert map_station("WILFRED EMERGENCY EXIT")[1] == "yard/facility"
    for s in ["YONGE-UNIVERSITY AND B", "BLOOR DANFORTH SUBWAY", "LINE 1 YONGE-UNIVERSIT", "SRT LINE"]:
        assert map_station(s)[1] == "line-wide", s
    assert map_station("")[1] == "unknown"


def test_line_cleaning():
    assert clean_line("YU") == "1" and clean_line("BD") == "2" and clean_line("SRT") == "3" and clean_line("SHP") == "4"
    for s in ["YU/BD", "YU / BD", "YUS/BD", "YU & BD", "BD/YU", "YU-BD"]:
        assert clean_line(s) == "multi", s
    assert clean_line("999") is None and clean_line(None) is None


def test_cause_groups():
    assert cause_group("DISORDERLY PATRON", "SUDP") == "disorderly, assault or police"
    assert cause_group("PAA - NO TROUBLE FOUND", "MUPAA") == "passenger alarm, no problem found"
    assert cause_group("INJURED/ILL CUSTOMER IN STATION - TRANSPORTED", "MUIS") == "passenger injured or ill"
    assert cause_group(None, "XX") == "other / not in TTC code list"
