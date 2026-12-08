"""Tests the safety layer with NO API key needed. Run: python3 test_safety.py"""
from text_to_sql import validate_sql, run_sql

cases = [
    ("SELECT * FROM restaurants LIMIT 5", True),
    ("select city, count(*) from restaurants group by city;", True),
    ("WITH t AS (SELECT 1 AS x) SELECT * FROM t", True),
    ("DROP TABLE restaurants", False),
    ("DELETE FROM restaurants WHERE 1=1", False),
    ("SELECT 1; DROP TABLE restaurants", False),
    ("UPDATE restaurants SET votes = 0", False),
    ("SELECT * FROM restaurants -- sneaky", False),
    ("PRAGMA table_info(restaurants)", False),
    ("REPLACE INTO restaurants VALUES (1)", False),
    ("SELECT REPLACE(cuisines, ', ', ',') FROM restaurants LIMIT 3", True),
    ("SELECT * FROM restaurants WHERE restaurant_name LIKE '%Create%'", True),
    ("SELECT 1; REPLACE INTO restaurants VALUES (1)", False),
]
passed = 0
for sql, expected in cases:
    ok, reason = validate_sql(sql)
    status = "PASS" if ok == expected else "FAIL"
    passed += ok == expected
    print(f"{status}  allowed={ok!s:5}  {sql[:55]!r}  ({reason})")
print(f"\n{passed}/{len(cases)} passed")

# Second layer: even if the validator were bypassed, the DB connection is read-only
try:
    run_sql("DELETE FROM restaurants")
except Exception as e:
    print("Read-only DB blocked a write:", e)