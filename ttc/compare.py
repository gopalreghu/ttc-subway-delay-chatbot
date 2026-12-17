"""Compares a predicted SQL result with the gold result.

Extra columns and a different column order are fine. Wrong values or missing/extra rows are not.
"""

from itertools import permutations

ABS_TOL = 0.011     # forgives rounding to 2 decimals
REL_TOL = 0.0005    # 0.05% for large non-integer values


def _num(v):
    if isinstance(v, bool):
        return float(v)
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        try:
            return float(v.replace(",", ""))
        except ValueError:
            return None
    return None


def values_equal(pred, gold):
    if gold is None or pred is None:
        return gold is None and pred is None
    g, p = _num(gold), _num(pred)
    if g is not None and p is not None:
        if float(g).is_integer() and not isinstance(gold, float):
            return p == g                      # counts must be exact
        return abs(p - g) <= max(ABS_TOL, REL_TOL * abs(g))
    return str(pred).strip().lower() == str(gold).strip().lower()


def _rows_match(pred_rows, gold_rows, ordered):
    if len(pred_rows) != len(gold_rows):
        return False
    if ordered:
        return all(all(values_equal(p, g) for p, g in zip(pr, gr)) for pr, gr in zip(pred_rows, gold_rows))
    unused = list(range(len(pred_rows)))
    for gr in gold_rows:  # greedy matching, ok for small results
        hit = next((i for i in unused if all(values_equal(p, g) for p, g in zip(pred_rows[i], gr))), None)
        if hit is None:
            return False
        unused.remove(hit)
    return True


def results_match(pred_rows, gold_rows, ordered=False):
    """Returns (correct, note). note is 'percent_as_fraction' if the only problem is a
    percentage given as a fraction (0.0063 instead of 0.63), otherwise ''.
    """
    pred_rows = [tuple(r) for r in pred_rows]
    gold_rows = [tuple(r) for r in gold_rows]
    if not gold_rows:
        return (not pred_rows), ""
    if not pred_rows:
        return False, ""
    gw, pw = len(gold_rows[0]), len(pred_rows[0])
    if pw < gw:
        return False, ""
    for cols in permutations(range(pw), gw):
        projected = [tuple(r[c] for c in cols) for r in pred_rows]
        if _rows_match(projected, gold_rows, ordered):
            return True, ""
    # single-value answers: accept a percentage given as a fraction, but flag it
    if gw == 1 and len(gold_rows) == 1 and len(pred_rows) == 1:
        g = _num(gold_rows[0][0])
        for v in pred_rows[0]:
            p = _num(v)
            if g is not None and p is not None and not float(g).is_integer() and abs(p * 100 - g) <= max(ABS_TOL, REL_TOL * abs(g)):
                return True, "percent_as_fraction"
    return False, ""
