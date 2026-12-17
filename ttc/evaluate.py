"""Gold answers and the two-condition evaluation."""

import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path

import yaml

from .agent import Agent
from .compare import results_match
from .db import run_query
from .semantic import CONDITIONS

ROOT = Path(__file__).resolve().parent.parent
QUESTIONS = ROOT / "eval" / "questions.yaml"
PREDICT_QUESTIONS = ROOT / "eval" / "predict_questions.yaml"
GOLD = ROOT / "eval" / "gold_answers.json"


def load_questions(path=QUESTIONS):
    qs = yaml.safe_load(path.read_text(encoding="utf-8"))["questions"]
    ids = [q["id"] for q in qs]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate question ids")
    return qs


def load_predict_questions(path=PREDICT_QUESTIONS):
    return yaml.safe_load(path.read_text(encoding="utf-8"))["questions"]


def predict_correct(ans, expected):
    """Correct if the bot called the forecast tool with the expected station (or line), day type and hour."""
    if ans.kind != "predict" or not ans.prediction or not ans.prediction.get("ok"):
        return False
    p = ans.prediction
    if p["day_type"] != expected["day_type"] or p["hour"] != expected["hour"]:
        return False
    if expected.get("station"):
        return p.get("station") == expected["station"]
    return p.get("station") is None and p.get("line") == expected["line"]


def build_gold(con, questions):
    out = {}
    for q in questions:
        cols, rows = run_query(con, q["sql"])
        if not rows:
            raise ValueError(f"gold query {q['id']} returned no rows")
        out[q["id"]] = {"columns": cols, "rows": [list(r) for r in rows], "ordered": bool(q.get("ordered"))}
    return out


def mcnemar_exact(b, c):
    """Two-sided exact McNemar p-value. b, c = discordant pair counts."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def run_eval(llm, con, questions, gold, predict_questions=None,
             conditions=CONDITIONS, log=print):
    per_q = {q["id"]: {"question": q["question"], "category": q["category"]} for q in questions}
    pq_results = {q["id"]: {"question": q["question"]} for q in (predict_questions or [])}
    for cond in conditions:
        agent = Agent(llm, con, cond)
        for i, q in enumerate(questions, 1):
            t0 = time.monotonic()
            try:
                ans = agent.ask(q["question"])
                sql, rows, error, attempts = ans.sql, ans.rows, ans.error, ans.attempts
                if ans.kind == "predict":
                    error = "answered with a forecast instead of SQL"
            except Exception as e:  # errors count as wrong but get logged
                sql, rows, error, attempts = None, [], f"{type(e).__name__}: {e}", 0
            g = gold[q["id"]]
            ok, note = (False, "") if error else results_match(rows, g["rows"], g["ordered"])
            per_q[q["id"]][cond] = {
                "correct": ok, "note": note, "sql": sql, "error": error, "attempts": attempts,
                "rows_preview": [list(r) for r in rows[:5]], "seconds": round(time.monotonic() - t0, 2),
            }
            log(f"[{cond:8}] {i:2}/{len(questions)} {q['id']} {'OK ' if ok else 'BAD'} {error or ''}")
        for q in predict_questions or []:
            try:
                ans = agent.ask(q["question"])
                ok = predict_correct(ans, q["expected"])
                info = {"kind": ans.kind, "args": ans.predict_args, "sql": ans.sql,
                        "resolved": {k: (ans.prediction or {}).get(k) for k in ("station", "line",
                                                                                "day_type", "hour")}}
            except Exception as e:
                ok, info = False, {"error": f"{type(e).__name__}: {e}"}
            pq_results[q["id"]][cond] = {"correct": ok, **info}
            log(f"[{cond:8}] forecast {q['id']} {'OK ' if ok else 'BAD'}")
    result = summarize(per_q, conditions, getattr(llm, "name", "unknown"))
    if predict_questions:
        result["forecast_questions"] = pq_results
        result["summary"]["forecast"] = {c: {"correct": sum(v[c]["correct"] for v in pq_results.values()),
                                             "n": len(pq_results)} for c in conditions}
    return result


def summarize(per_q, conditions, model):
    n = len(per_q)
    summary = {"model": model, "n_questions": n,
               "run_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "conditions": {}}
    cats = sorted({v["category"] for v in per_q.values()})
    for cond in conditions:
        correct = sum(v[cond]["correct"] for v in per_q.values())
        by_cat = {}
        for c in cats:
            items = [v for v in per_q.values() if v["category"] == c]
            by_cat[c] = {"correct": sum(v[cond]["correct"] for v in items), "n": len(items)}
        summary["conditions"][cond] = {
            "correct": correct, "accuracy_pct": round(100 * correct / n, 1),
            "sql_errors": sum(1 for v in per_q.values() if v[cond]["error"]),
            "by_category": by_cat,
        }
    if set(conditions) >= {"baseline", "glossary"}:
        b = sum(1 for v in per_q.values() if v["baseline"]["correct"] and not v["glossary"]["correct"])
        c = sum(1 for v in per_q.values() if not v["baseline"]["correct"] and v["glossary"]["correct"])
        summary["paired"] = {"baseline_only_correct": b, "glossary_only_correct": c,
                             "mcnemar_exact_p": float(f"{mcnemar_exact(b, c):.3g}")}
    return {"summary": summary, "questions": per_q}


def write_report(result, out_dir):
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "eval_results.json").write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    s = result["summary"]
    conds = list(s["conditions"])
    lines = ["# TTC Subway Delay Chatbot: with vs without the business glossary", "",
             f"Model: `{s['model']}`  |  Questions: {s['n_questions']}  |  Run: {s['run_at']}", "",
             "| Condition | Correct | Accuracy | Queries that still errored |", "|---|---|---|---|"]
    for c in conds:
        r = s["conditions"][c]
        lines.append(f"| {c} | {r['correct']} / {s['n_questions']} | {r['accuracy_pct']}% | {r['sql_errors']} |")
    lines += ["", "| Category | " + " | ".join(conds) + " |", "|---|" + "---|" * len(conds)]
    for cat in s["conditions"][conds[0]]["by_category"]:
        cells = [f"{s['conditions'][c]['by_category'][cat]['correct']}/{s['conditions'][c]['by_category'][cat]['n']}" for c in conds]
        lines.append(f"| {cat} | " + " | ".join(cells) + " |")
    if "paired" in s:
        p = s["paired"]
        pv = mcnemar_exact(p["baseline_only_correct"], p["glossary_only_correct"])
        p_txt = "p < 0.0001" if pv < 0.0001 else f"p = {pv:.4f}"
        lines += ["", f"Questions only the baseline got right: {p['baseline_only_correct']}. "
                      f"Only the glossary run got right: {p['glossary_only_correct']}. "
                      f"Exact McNemar test: {p_txt}."]
    if "forecast" in s:
        lines += ["", "Forecast questions (the bot must call the prediction tool with the right place, day and hour): " +
                  ", ".join(f"{c} {s['forecast'][c]['correct']}/{s['forecast'][c]['n']}" for c in conds) + "."]
    lines += ["", "## Every question", "", "| ID | Category | Question | " + " | ".join(conds) + " |",
              "|---|---|---|" + "---|" * len(conds)]
    for qid, v in result["questions"].items():
        marks = ["right" if v[c]["correct"] else "wrong" for c in conds]
        lines.append(f"| {qid} | {v['category']} | {v['question']} | " + " | ".join(marks) + " |")
    path = out_dir / "RESULTS.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
