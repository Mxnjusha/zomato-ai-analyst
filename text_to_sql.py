"""
text_to_sql.py  -  the brain of the project.

Flow:  question (English) -> AI writes SQL -> safety check -> run on SQLite -> DataFrame
"""
import os
import re
import sqlite3
import time

import pandas as pd

from pathlib import Path

# Absolute path next to this file, so it works wherever the app is launched from (e.g. Streamlit Cloud)
DB_PATH = str(Path(__file__).resolve().parent / "zomato.db")
# Gemini models are tried in order; if one fails or is rate-limited, the next is used.
# If you get "not found", pick current Flash model names in Google AI Studio.
GEMINI_MODELS = ["gemini-flash-latest", "gemini-2.5-flash", "gemini-2.5-flash-lite"]
MAX_ROWS = 200                # never return a huge table

# ---------------------------------------------------------------------------
# 1. The schema + rules we give the AI. This is "prompt engineering".
#    The AI can't see your database, so we describe it.
# ---------------------------------------------------------------------------
SYSTEM_PROMPT = """You are a careful data analyst who writes SQLite queries.

DATABASE SCHEMA
Table restaurants (one row per restaurant):
  restaurant_id, restaurant_name, country_code, city, address, locality,
  locality_verbose, longitude, latitude, cuisines (comma-separated text, e.g. 'North Indian, Chinese'),
  average_cost_for_two (number, in LOCAL currency), currency (text),
  has_table_booking ('Yes'/'No'), has_online_delivery ('Yes'/'No'),
  is_delivering_now ('Yes'/'No'), switch_to_order_menu ('Yes'/'No'),
  price_range (1 cheapest to 4 most expensive), aggregate_rating (0 to 5),
  rating_color, rating_text, votes
Table restaurant_cuisines (one row per restaurant per cuisine, already split and cleaned):
  restaurant_id, cuisine
Table countries:
  country_code, country   (join on restaurants.country_code = countries.country_code)

RULES
1. Output ONLY one SQLite SELECT query. No explanation, no markdown fences.
2. aggregate_rating = 0 means NOT RATED. Exclude it (aggregate_rating > 0) when averaging or ranking by rating.
3. Currencies are mixed. Never compare average_cost_for_two across countries; group by country or filter to one country.
4. For any question about cuisines (counts, rankings, ratings by cuisine) JOIN restaurant_cuisines
   (restaurant_cuisines.restaurant_id = restaurants.restaurant_id) and use its cuisine column.
   Never split the cuisines text column yourself. Use COUNT(DISTINCT restaurant_id).
5. Rankings must be deterministic: always add a tiebreaker to ORDER BY (e.g. ORDER BY total DESC, cuisine ASC).
   For 'best' or 'top rated' restaurants, require votes >= 100 so tiny samples cannot win, and order by
   aggregate_rating DESC, votes DESC, restaurant_name ASC. Many restaurants tie at the top rating, so return 10 rows, not 1.
6. Always add LIMIT 50 or less unless the user asks for a count or single number.
7. Use clear column aliases (AS avg_rating, AS total_restaurants).
8. If the question cannot be answered from this schema, output exactly: CANNOT_ANSWER
"""

# ---------------------------------------------------------------------------
# 2. Safety layer: never trust AI output blindly.
# ---------------------------------------------------------------------------
FORBIDDEN = re.compile(
    r"\b(insert|update|delete|drop|alter|create|truncate|attach|detach|pragma|vacuum|reindex|replace\s+into)\b",
    re.IGNORECASE,
)


def clean_sql(raw: str) -> str:
    """Strip markdown fences and whitespace the AI may add."""
    sql = raw.strip()
    sql = re.sub(r"^```(?:sql)?", "", sql, flags=re.IGNORECASE).strip()
    sql = re.sub(r"```$", "", sql).strip()
    return sql


def validate_sql(sql: str) -> tuple[bool, str]:
    """Return (is_safe, reason). Only a single read-only SELECT is allowed."""
    if not sql:
        return False, "Empty query."
    body = sql.rstrip().rstrip(";").strip()
    # Ignore text inside quotes, so a search like LIKE '%Create%' is not mistaken for a command
    unquoted = re.sub(r"'(?:[^']|'')*'", "''", body)
    if ";" in unquoted:
        return False, "Multiple statements are not allowed."
    if not re.match(r"^(select|with)\b", unquoted, re.IGNORECASE):
        return False, "Only SELECT queries are allowed."
    if FORBIDDEN.search(unquoted):
        return False, "Query contains a forbidden keyword."
    if "--" in unquoted or "/*" in unquoted:
        return False, "SQL comments are not allowed."
    return True, "ok"


# ---------------------------------------------------------------------------
# 3. Ask Gemini for SQL
# ---------------------------------------------------------------------------
def _gemini_generate(system_prompt: str, contents: str, max_tokens: int = 2000) -> str:
    """Call Gemini, trying each model in GEMINI_MODELS with one retry each."""
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    last_error = None
    for model in GEMINI_MODELS:
        for attempt in range(2):  # one retry after a short wait (handles brief rate limits)
            try:
                response = client.models.generate_content(
                    model=model,
                    contents=contents,
                    config=types.GenerateContentConfig(
                        system_instruction=system_prompt,
                        temperature=0,            # same input -> same output
                        max_output_tokens=max_tokens,
                    ),
                )
                return (response.text or "").strip()
            except Exception as e:
                last_error = e
                time.sleep(3)
        # this model kept failing, so move on to the next one
    raise RuntimeError(f"Gemini failed on all models. Last error: {last_error}")


def question_to_sql(question: str) -> str:
    return clean_sql(_gemini_generate(SYSTEM_PROMPT, question))


SUMMARY_PROMPT = """You are a business analyst briefing non-technical stakeholders.
Given a question and the result table, write the key takeaway in 1-2 short, plain sentences.
Rules: use ONLY numbers that appear in the table; if several rows tie, say they tie instead of naming one winner; if the question asked for "best", mention it means highest rating among restaurants with 100+ votes; never mention SQL, columns or databases;
if costs are shown, remember they are in local currency; if the table is empty say so."""


def summarize(question: str, df: pd.DataFrame) -> str | None:
    """One-sentence plain-English takeaway. Returns None on any failure (the dashboard just skips it)."""
    try:
        table = df.head(15).to_csv(index=False)
        note = f"The full result has {len(df)} rows; only the first {min(len(df), 15)} are shown below. Use {len(df)} if you state how many rows there are."
        return _gemini_generate(SUMMARY_PROMPT, f"Question: {question}\n{note}\n\nResult:\n{table}", 400) or None
    except Exception:
        return None


# ---------------------------------------------------------------------------
# 4. Run the SQL read-only (second layer of safety: the DB itself refuses writes)
# ---------------------------------------------------------------------------
def run_sql(sql: str) -> pd.DataFrame:
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)  # read-only connection
    try:
        df = pd.read_sql_query(sql, conn)
    finally:
        conn.close()
    return df.head(MAX_ROWS)


# ---------------------------------------------------------------------------
# 5. The whole pipeline in one function
# ---------------------------------------------------------------------------
def ask(question: str) -> dict:
    try:
        sql = question_to_sql(question)
    except KeyError as e:
        return {"sql": None, "df": None, "error": f"Missing API key: set {e.args[0]} in your terminal."}
    except Exception as e:
        return {"sql": None, "df": None, "error": f"AI request failed: {e}"}
    if sql.strip() == "CANNOT_ANSWER":
        return {"sql": None, "df": None, "error": "That question can't be answered from this dataset."}
    ok, reason = validate_sql(sql)
    if not ok:
        return {"sql": sql, "df": None, "error": f"Blocked for safety: {reason}"}
    try:
        df = run_sql(sql)
    except Exception as e:  # bad SQL from the AI, wrong column, etc.
        return {"sql": sql, "df": None, "error": f"SQL error: {e}"}
    return {"sql": sql, "df": df, "error": None}


if __name__ == "__main__":
    if not os.environ.get("GEMINI_API_KEY"):
        raise SystemExit("Set GEMINI_API_KEY first (see the steps in the chat).")
    while True:
        q = input("\nAsk a question (or 'quit'): ").strip()
        if q.lower() in ("quit", "exit", ""):
            break
        result = ask(q)
        print("\nSQL:", result["sql"])
        print(result["error"] or result["df"].to_string(index=False))