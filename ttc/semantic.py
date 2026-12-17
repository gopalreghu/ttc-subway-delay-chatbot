"""Prompt context for the two conditions."""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DICTIONARY = ROOT / "semantic" / "data_dictionary.yaml"
GLOSSARY = ROOT / "semantic" / "business_glossary.yaml"
CONDITIONS = ("baseline", "glossary")


def load_dictionary(path=DICTIONARY):
    return yaml.safe_load(path.read_text(encoding="utf-8"))["tables"]


def load_glossary(path=GLOSSARY):
    return yaml.safe_load(path.read_text(encoding="utf-8"))["terms"]


def build_context(schema, condition,
                  dictionary=None, glossary=None):
    """baseline = CREATE TABLE statements only. glossary = also column descriptions, table grain and the business glossary."""
    if condition not in CONDITIONS:
        raise ValueError(f"condition must be one of {CONDITIONS}")
    docs = condition == "glossary"
    if docs:
        dictionary = dictionary if dictionary is not None else load_dictionary()
        glossary = glossary if glossary is not None else load_glossary()
    parts = ["Database: SQLite. Tables:"]
    for table, cols in schema.items():
        tdoc = dictionary.get(table, {}) if docs else {}
        if docs and tdoc.get("grain"):
            parts.append(f"-- {table}: {tdoc['grain']}")
        lines = []
        for name, ctype in cols:
            line = f"  {name} {ctype}"
            if docs and tdoc.get("columns", {}).get(name):
                line += f"  -- {tdoc['columns'][name]}"
            lines.append(line)
        parts.append(f"CREATE TABLE {table} (\n" + ",\n".join(lines) + "\n);")
    if docs:
        parts.append("\nBusiness glossary (use these definitions exactly):")
        for t in glossary:
            parts.append(f"- {t['term']}: {t['definition']}" + (f" SQL: {t['sql']}" if t.get("sql") else ""))
    return "\n".join(parts)
