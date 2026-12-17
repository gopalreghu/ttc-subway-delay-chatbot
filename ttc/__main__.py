"""Usage:
  python -m ttc build --raw data/raw        # clean the raw files, fit/test the forecaster, write data/ttc.db
  python -m ttc gold                        # rebuild eval/gold_answers.json from the gold SQL
  python -m ttc ask "Which station had the most delays in 2025?" [--condition glossary]
  python -m ttc predict "Bloor-Yonge" --day Monday --hour 8
  python -m ttc eval [--limit 5]            # 50-question benchmark, with and without the glossary
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m ttc")
    ap.add_argument("--db", default=str(ROOT / "data" / "ttc.db"))
    ap.add_argument("--provider", default=None, help="ollama | lmstudio (default: ollama)")
    ap.add_argument("--model", default=None, help="model name (default: qwen2.5-coder:7b)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--raw", default=str(ROOT / "data" / "raw"), help="folder with the TTC files")
    b.add_argument("--reports", default=str(ROOT / "results"))
    sub.add_parser("gold")
    a = sub.add_parser("ask")
    a.add_argument("question")
    a.add_argument("--condition", default="glossary", choices=["baseline", "glossary"])
    p = sub.add_parser("predict")
    p.add_argument("place", help="a station or a line, e.g. 'Bloor-Yonge' or 'Line 1'")
    p.add_argument("--day", default="weekday")
    p.add_argument("--hour", default="8", help="0-23, or like 8am / 5pm")
    e = sub.add_parser("eval")
    e.add_argument("--limit", type=int, default=None)
    e.add_argument("--out", default=str(ROOT / "results"))
    args = ap.parse_args(argv)

    if args.cmd == "build":
        from .build import build
        s = build(Path(args.raw), Path(args.db), Path(args.reports))
        print(json.dumps(s["data_quality"], indent=2))
        print(f"database: {args.db}\nmodel report: {Path(args.reports) / 'PREDICTION_MODEL.md'}")
        return 0

    from .db import connect
    con = connect(args.db)
    if args.cmd == "gold":
        from .evaluate import GOLD, build_gold, load_questions
        gold = build_gold(con, load_questions())
        GOLD.write_text(json.dumps(gold, indent=2), encoding="utf-8")
        print(f"wrote {len(gold)} gold answers to {GOLD}")
        return 0
    if args.cmd == "predict":
        from .tools import predict_delay
        print(predict_delay(con, args.place, args.day, args.hour)["text"])
        return 0

    from .llm import ChatLLM
    llm = ChatLLM(provider=args.provider, model=args.model)
    if args.cmd == "ask":
        from .agent import Agent
        ans = Agent(llm, con, args.condition).ask(args.question)
        if ans.kind == "predict":
            print(ans.prediction["text"])
            return 0
        print(ans.sql)
        print("-" * 60)
        if ans.error:
            print("ERROR:", ans.error)
            return 1
        print(" | ".join(ans.columns))
        for r in ans.rows[:20]:
            print(" | ".join(str(x) for x in r))
        return 0

    from .evaluate import GOLD, load_predict_questions, load_questions, run_eval, write_report
    questions = load_questions()[: args.limit] if args.limit else load_questions()
    pq = load_predict_questions()[: args.limit] if args.limit else load_predict_questions()
    gold = json.loads(GOLD.read_text(encoding="utf-8"))
    result = run_eval(llm, con, questions, gold, pq)
    path = write_report(result, Path(args.out))
    s = result["summary"]
    for c, r in s["conditions"].items():
        print(f"{c:9} {r['correct']}/{s['n_questions']} correct ({r['accuracy_pct']}%)")
    print(f"report: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
