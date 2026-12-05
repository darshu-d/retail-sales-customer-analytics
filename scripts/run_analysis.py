"""Run every query in sql/03_analysis.sql and save each result to outputs/qN_<name>.csv.

Usage (PowerShell):
    $env:DATABASE_URL = "postgresql://postgres:<password>@localhost:5432/retail"
    python scripts/run_analysis.py
"""
import os
import re
import sys
from pathlib import Path

import pandas as pd
import psycopg2

ROOT = Path(__file__).resolve().parents[1]
SQL_FILE = ROOT / "sql" / "03_analysis.sql"
OUT_DIR = ROOT / "outputs"

HEADER = re.compile(r"^--\s*Q(\d+)\.\s*(.+)$", re.MULTILINE)


def split_queries(sql_text: str):
    """Yield (number, title, sql) for each '-- Qn. Title' block."""
    headers = list(HEADER.finditer(sql_text))
    for i, h in enumerate(headers):
        end = headers[i + 1].start() if i + 1 < len(headers) else len(sql_text)
        yield int(h.group(1)), h.group(2).strip(), sql_text[h.end():end].strip().rstrip(";")


def slug(title: str, words: int = 4) -> str:
    title = re.sub(r"\(.*?\)", "", title.lower())
    return "_".join(re.findall(r"[a-z0-9]+", title)[:words])


def main() -> None:
    url = os.environ.get("DATABASE_URL")
    if not url:
        sys.exit("Set DATABASE_URL, e.g. postgresql://postgres:<password>@localhost:5432/retail")

    OUT_DIR.mkdir(exist_ok=True)
    with psycopg2.connect(url) as conn:
        for n, title, sql in split_queries(SQL_FILE.read_text(encoding="utf-8")):
            with conn.cursor() as cur:
                cur.execute(sql)
                cols = [d[0] for d in cur.description]
                df = pd.DataFrame(cur.fetchall(), columns=cols)
            path = OUT_DIR / f"q{n}_{slug(title)}.csv"
            df.to_csv(path, index=False)
            print(f"Q{n:<3}{title:<62}{len(df):>4} rows -> {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
