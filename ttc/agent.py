"""Question -> SQL query or a call to the forecast tool.

The model has to answer with a ```sql block or a ```predict block like
{"place": "Bloor-Yonge", "day": "Monday", "hour": 8}. Plain text instead of tool calling
because the small local models don't support it.
"""

import json
import re
import sqlite3
from dataclasses import dataclass, field

from .db import UnsafeSQL, run_query, schema_ddl
from .semantic import build_context
from .tools import predict_delay

SYSTEM = """You answer questions about Toronto subway (TTC) delays.

For questions about what HAPPENED (counts, totals, rankings, averages, trends), write ONE SQLite SELECT
query against the tables below and reply with only a ```sql code block.

For questions about the CHANCE or LIKELIHOOD of a delay at a station or on a line at a given day and hour
(the future), do not write SQL. Reply with only a ```predict code block holding JSON with
"place" (station or line name as the user wrote it), "day" (Monday..Sunday, weekday, saturday or sunday)
and "hour" (0-23). Example:
```predict
{{"place": "Union", "day": "Friday", "hour": 17}}
```

{context}"""

_SQL = re.compile(r"```(?:sql|sqlite)?\s*(.*?)```", re.IGNORECASE | re.DOTALL)
_PREDICT = re.compile(r"```predict\s*(\{.*?\})\s*```", re.IGNORECASE | re.DOTALL)


def extract_sql(reply):
    m = _SQL.search(reply)
    if m:
        return m.group(1).strip()
    m = re.search(r"\b(select|with)\b.*", reply, re.IGNORECASE | re.DOTALL)
    return m.group(0).strip() if m else reply.strip()


def extract_predict(reply):
    m = _PREDICT.search(reply)
    if not m:
        return None
    try:
        v = json.loads(m.group(1))
        return v if isinstance(v, dict) else None
    except json.JSONDecodeError:
        return None


@dataclass
class Answer:
    question: str
    condition: str
    kind: str = "sql"                 # "sql" or "predict"
    sql: str | None = None
    columns: list[str] = field(default_factory=list)
    rows: list[tuple] = field(default_factory=list)
    prediction: dict | None = None
    predict_args: dict | None = None
    error: str | None = None
    attempts: int = 0


class Agent:
    def __init__(self, llm, con, condition, max_attempts=2):
        self.llm, self.con, self.condition, self.max_attempts = llm, con, condition, max_attempts
        self.system = SYSTEM.format(context=build_context(schema_ddl(con), condition))

    def ask(self, question):
        ans = Answer(question=question, condition=self.condition)
        messages = [{"role": "system", "content": self.system}, {"role": "user", "content": question}]
        for attempt in range(1, self.max_attempts + 1):
            ans.attempts = attempt
            reply = self.llm.chat(messages)
            args = extract_predict(reply)
            if args is not None:
                ans.kind, ans.predict_args = "predict", args
                ans.prediction = predict_delay(self.con, str(args.get("place", "")),
                                               args.get("day", "weekday"),
                                               args.get("hour", 8))
                ans.error = None if ans.prediction["ok"] else ans.prediction["text"]
                return ans
            ans.kind, ans.sql = "sql", extract_sql(reply)
            try:
                ans.columns, ans.rows = run_query(self.con, ans.sql)
                ans.error = None
                return ans
            except (sqlite3.Error, UnsafeSQL) as e:
                ans.error = f"{type(e).__name__}: {e}"
                messages += [{"role": "assistant", "content": reply},
                             {"role": "user",
                              "content": f"That query failed with: {ans.error}\nReturn a corrected query."}]
        return ans
