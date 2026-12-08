# Zomato Market Insights: an AI analytics assistant

**Live demo:** https://zomato-ai-analyst.streamlit.app/

Ask a business question in plain English and get a chart, a one-line takeaway and the SQL behind it.
Built for non-technical stakeholders, with the SQL tucked away for analysts to check.

> **Screenshots:** ![Market overview](screenshots/overview.png) and ![Ask the analyst](screenshots/ask.png)

## Live demo mode
The hosted version runs **without any API key**. The Market overview works fully, and in the Ask tab the six example questions show saved answers (real results, with the SQL an AI wrote). Typing your own question is switched on only when a `GEMINI_API_KEY` is set, as in the local setup below.

## What it does

**Market overview tab** (no typing needed)
- Headline numbers and three plain-English takeaways, computed directly from the data
- Top cities, rating distribution, a "popular vs well-loved cuisines" bubble chart, a city map, and service/rating by price tier
- India / All countries switch

**Ask the analyst tab**
- Type a question such as *"What are the top 5 cuisines by number of restaurants in Bangalore?"*
- An LLM (Google Gemini) writes the SQL, a safety layer validates it, and it runs on a read-only database
- The answer appears as a takeaway sentence, a chart, a data table (with CSV download), and an "For analysts" panel showing the SQL

```
question -> Gemini writes SQL -> safety check -> read-only SQLite -> chart + takeaway
```

## Safety: never trust AI output blindly
1. **Validator:** only a single `SELECT` (or `WITH ... SELECT`) is allowed. `DROP`, `DELETE`, `UPDATE`, `REPLACE INTO`, multiple statements and SQL comments are blocked. Text inside quotes is ignored, so `LIKE '%Create%'` is fine.
2. **Read-only connection:** even if the validator missed something, SQLite refuses to write.
3. `test_safety.py` checks 13 cases, including attacks, and proves the second layer works.

## Problems found and fixed
| Problem | Cause | Fix |
|---|---|---|
| A valid cuisine question was blocked | The safety list banned `REPLACE`, which also blocked the harmless `REPLACE()` string function | Block only `REPLACE INTO`, and ignore quoted text |
| App crashed when the same question was asked twice | Streamlit needs a unique ID per download button | Unique keys per answer |
| The same question gave different top-5 lists | The 5th place was a genuine tie (Pizza vs American); two generated queries broke it differently, and splitting cuisine text in SQL is fragile | Added a clean `restaurant_cuisines` table, plus prompt rules requiring a tiebreaker in rankings and `votes >= 100` for "best" |
| Map showed the wrong area and a huge Delhi bubble | Auto-fit and linear bubble sizes | Fixed map bounds for India and square-root bubble sizing |

## Things to know about the data
- **Delhi NCR dominates.** New Delhi, Gurgaon and Noida hold 89% of India's restaurants in this dataset, so "India" averages are largely Delhi NCR.
- A rating of **0 means unrated** (2,148 restaurants) and is excluded from all rating figures.
- **Costs are in local currencies**, so they are never compared across countries.
- "Best" means highest rating among restaurants with 100+ votes, and many restaurants tie at 4.9.
- The dataset is a snapshot, not live data.

## Tech stack
Python, SQLite, pandas, Streamlit, Plotly, Google Gemini API (`google-genai`)

## Run it yourself
1. Download the Zomato restaurants dataset from Kaggle and put `zomato.csv` and `Country-Code.xlsx` in this folder. _(add the Kaggle link here)_
2. Install and build the database:
   ```bash
   pip3 install -r requirements.txt
   python3 setup_db.py
   ```
3. Get a free Gemini API key from [Google AI Studio](https://aistudio.google.com) and set it in your terminal (never put it in the code):
   ```bash
   export GEMINI_API_KEY="your-key"
   streamlit run app.py
   ```
4. Optional: `python3 test_safety.py` to run the safety tests.

The free tier has rate limits. If you see a 429 error, wait a minute. The market overview tab works without any API key.

## Files
| File | Purpose |
|---|---|
| `setup_db.py` | Builds `zomato.db` from the CSV and Excel files |
| `text_to_sql.py` | Prompt, Gemini call, safety validator, read-only query runner |
| `app.py` | Streamlit dashboard (live mode with a key, saved-answers demo mode without) |
| `saved_answers.json` | Saved results for the example questions, used in demo mode |
| `test_safety.py` | Safety-layer tests |
| `.streamlit/config.toml` | Theme colours |

## Author
**Manjusha K** · [LinkedIn](https://linkedin.com/in/mxnjushaa/) · [GitHub](https://github.com/Mxnjusha) · [Portfolio](https://manjusha-portfolio.vercel.app)
