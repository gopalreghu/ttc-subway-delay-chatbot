import json

from ttc.agent import Agent, extract_predict, extract_sql
from ttc.compare import results_match
from ttc.db import connect
from ttc.evaluate import build_gold, mcnemar_exact, predict_correct, run_eval, write_report
from ttc.llm import ReplayLLM
from ttc.semantic import build_context


def test_extractors():
    assert extract_sql("```sql\nSELECT 1\n```") == "SELECT 1"
    assert extract_predict('```predict\n{"place": "Union", "day": "Friday", "hour": 17}\n```') == {
        "place": "Union", "day": "Friday", "hour": 17}
    assert extract_predict("```sql\nSELECT 1\n```") is None


def test_context_conditions(built):
    con = connect(built[0])
    from ttc.db import schema_ddl
    base = build_context(schema_ddl(con), "baseline")
    gl = build_context(schema_ddl(con), "glossary")
    assert "CREATE TABLE delays" in base and "glossary" not in base.lower()
    assert "TMU" in gl and "rush hour" in gl and "CEDARVALE" in gl


def test_agent_routes_sql_and_forecasts(built):
    con = connect(built[0])
    llm = ReplayLLM(["```sql\nSELECT COUNT(*) FROM delays WHERE is_delay = 1\n```",
                     '```predict\n{"place": "Dundas", "day": "Sunday", "hour": 23}\n```',
                     "```sql\nSELECT nope FROM delays\n```", "```sql\nSELECT 42\n```"])
    a = Agent(llm, con, "glossary")
    r1 = a.ask("How many delays?")
    assert r1.kind == "sql" and r1.rows[0][0] > 0
    r2 = a.ask("Chance of a delay at Dundas Sunday 11pm?")
    assert r2.kind == "predict" and r2.prediction["station"] == "TMU"
    assert predict_correct(r2, {"station": "TMU", "line": None, "day_type": "sunday", "hour": 23})
    r3 = a.ask("broken then fixed")
    assert r3.attempts == 2 and r3.rows == [(42,)]


def test_mcnemar_and_compare():
    assert mcnemar_exact(0, 0) == 1.0
    assert round(mcnemar_exact(1, 9), 4) == 0.0215
    assert results_match([[3, "x"]], [[3]])[0]
    assert not results_match([[3]], [[4]])[0]
    assert results_match([["B"], ["A"]], [["A"], ["B"]], ordered=False)[0]
    assert not results_match([["B"], ["A"]], [["A"], ["B"]], ordered=True)[0]


def test_eval_end_to_end_with_replay(built, tmp_path):
    con = connect(built[0])
    qs = [{"id": "q1", "category": "basic", "question": "How many incidents?",
           "sql": "SELECT COUNT(*) FROM delays"}]
    pq = [{"id": "p1", "question": "Chance at Union Friday 5pm?",
           "expected": {"station": "UNION", "line": None, "day_type": "weekday", "hour": 17}}]
    gold = build_gold(con, qs)
    replies = ["```sql\nSELECT COUNT(*) FROM delays\n```",
               '```predict\n{"place":"Union","day":"Friday","hour":17}\n```',
               "```sql\nSELECT COUNT(*) + 1 FROM delays\n```", "```sql\nSELECT 1\n```"]
    res = run_eval(ReplayLLM(replies), con, qs, gold, pq, log=lambda *_: None)
    s = res["summary"]
    assert s["conditions"]["baseline"]["correct"] == 1 and s["conditions"]["glossary"]["correct"] == 0
    assert s["forecast"]["baseline"]["correct"] == 1 and s["forecast"]["glossary"]["correct"] == 0
    path = write_report(res, tmp_path)
    assert "Forecast questions" in path.read_text()
    json.loads((tmp_path / "eval_results.json").read_text())
