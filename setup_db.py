"""Builds zomato.db (SQLite) from zomato.csv and Country-Code.xlsx."""
import sqlite3
import pandas as pd

# 1. Load the raw files
restaurants = pd.read_csv("zomato.csv", encoding="latin-1")
countries = pd.read_excel("Country-Code.xlsx")

# 2. Clean column names: lowercase, underscores (easier for SQL and for the AI)
restaurants.columns = (
    restaurants.columns.str.strip().str.lower().str.replace(" ", "_")
)
countries.columns = countries.columns.str.strip().str.lower().str.replace(" ", "_")
restaurants = restaurants.rename(columns={"country_code": "country_code"})

# 3. Write both tables into a SQLite database file
conn = sqlite3.connect("zomato.db")
restaurants.to_sql("restaurants", conn, if_exists="replace", index=False)
countries.to_sql("countries", conn, if_exists="replace", index=False)

# 3b. One row per (restaurant, cuisine) so nobody has to split text in SQL
cuisines = (
    restaurants[["restaurant_id", "cuisines"]].dropna()
    .assign(cuisine=lambda d: d["cuisines"].str.split(","))
    .explode("cuisine")
)
cuisines["cuisine"] = cuisines["cuisine"].str.strip()
cuisines = cuisines[cuisines["cuisine"] != ""][["restaurant_id", "cuisine"]].drop_duplicates()
cuisines.to_sql("restaurant_cuisines", conn, if_exists="replace", index=False)

# 4. Quick sanity check
cur = conn.cursor()
for table in ("restaurants", "countries", "restaurant_cuisines"):
    n = cur.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    print(f"{table}: {n} rows")
conn.close()
print("Done. zomato.db created.")