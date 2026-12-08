"""
app.py - Zomato AI Analyst: a market-insights dashboard for non-technical stakeholders.
Run with:  streamlit run app.py
"""
import html
import json
import os
import sqlite3
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from text_to_sql import DB_PATH, ask, summarize

# Live mode needs a Gemini key. Without one (e.g. a public demo), the example questions
# show saved answers and nothing calls any AI service.
LIVE = bool(os.environ.get("GEMINI_API_KEY"))
SAVED = json.loads(Path(__file__).with_name("saved_answers.json").read_text()) if Path(__file__).with_name("saved_answers.json").exists() else {}

RED, DARK, GREY = "#E23744", "#1C1C1C", "#6B6B6B"
st.set_page_config(page_title="Zomato Market Insights", page_icon="🍽️", layout="wide")

# ---------------------------------------------------------------------------
# Styling (CSS). This is what turns the default Streamlit look into a branded dashboard.
# ---------------------------------------------------------------------------
st.markdown(
    f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"], .stMarkdown, button, input {{font-family: 'Inter', 'Segoe UI', sans-serif;}}
#MainMenu, footer {{visibility: hidden;}}
.block-container {{padding-top: 1.2rem; max-width: 1280px;}}

/* ---- hero ---- */
.hero {{position: relative; overflow: hidden; background: linear-gradient(120deg, #E23744 0%, #B3202C 70%, #8E1620 100%);
        color: white; padding: 34px 40px; border-radius: 22px; margin-bottom: 22px;
        box-shadow: 0 10px 30px rgba(226,55,68,.25);}}
.hero::after {{content: "🍽️"; position: absolute; right: 36px; top: 8px; font-size: 7.5rem; opacity: .13;}}
.hero h1 {{margin: 0; font-size: 2.3rem; font-weight: 800; color: white; letter-spacing: -.02em;}}
.hero p {{margin: 8px 0 16px 0; opacity: .93; font-size: 1.05rem; max-width: 640px;}}
.chip {{display: inline-block; background: rgba(255,255,255,.18); border: 1px solid rgba(255,255,255,.28);
        padding: 5px 14px; border-radius: 20px; font-size: .85rem; margin-right: 8px; font-weight: 500;}}

/* ---- number cards ---- */
.kpi {{background: white; border-radius: 16px; padding: 18px 20px; border: 1px solid #EFE7E4; border-top: 4px solid {RED};
       box-shadow: 0 2px 10px rgba(0,0,0,.04); transition: transform .15s, box-shadow .15s; min-height: 128px;}}
.kpi:hover {{transform: translateY(-3px); box-shadow: 0 8px 20px rgba(0,0,0,.09);}}
.kpi .icon {{font-size: 1.3rem;}}
.kpi .label {{color: {GREY}; font-size: .75rem; text-transform: uppercase; letter-spacing: .07em; font-weight: 600; margin-top: 2px;}}
.kpi .value {{color: {DARK}; font-size: 1.85rem; font-weight: 800; line-height: 1.2;}}
.kpi .sub {{color: {GREY}; font-size: .8rem;}}

/* ---- insight cards ---- */
.insight {{background: white; border: 1px solid #F3D6D9; border-radius: 16px; padding: 16px 20px; min-height: 135px;
           color: {DARK}; font-size: .95rem; line-height: 1.5; box-shadow: 0 2px 10px rgba(226,55,68,.07);}}
.insight .tag {{display: inline-block; background: #FFF1F2; color: {RED}; font-weight: 700; font-size: .72rem;
                text-transform: uppercase; letter-spacing: .06em; padding: 3px 10px; border-radius: 12px; margin-bottom: 8px;}}
.insight b {{color: {RED};}}

/* ---- sections ---- */
.section {{font-size: 1.3rem; font-weight: 800; margin: 34px 0 2px 0; color: {DARK}; letter-spacing: -.01em;}}
.section::before {{content: ""; display: inline-block; width: 6px; height: 1.15rem; background: {RED}; border-radius: 3px; margin-right: 10px; vertical-align: -2px;}}
.hint {{color: {GREY}; font-size: .92rem; margin: 0 0 10px 16px;}}

/* ---- chart cards (containers created with key="card_...") ---- */
[class*="st-key-card_"] {{background: white; border: 1px solid #EFE7E4 !important; border-radius: 18px !important;
                         box-shadow: 0 2px 12px rgba(0,0,0,.04); padding: 8px 12px;}}

/* ---- tabs as pills ---- */
.stTabs [data-baseweb="tab-list"] {{gap: 10px; border-bottom: none;}}
.stTabs [data-baseweb="tab"] {{background: white; border: 1px solid #EADFDC; border-radius: 30px; padding: 8px 24px; font-weight: 600;}}
.stTabs [aria-selected="true"] {{background: {RED}; color: white !important; border-color: {RED};}}
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] {{display: none;}}

/* ---- buttons / chat ---- */
.stButton button {{border-radius: 14px; border: 1px solid #EADFDC; background: white; text-align: left; padding: 10px 16px;
                   min-height: 58px; font-weight: 500; transition: all .15s;}}
.stButton button:hover {{border-color: {RED}; color: {RED}; transform: translateY(-2px); box-shadow: 0 6px 14px rgba(226,55,68,.12);}}
.stButton button {{justify-content: flex-start;}}
.stButton button p {{white-space: normal !important; text-align: left; line-height: 1.35; margin: 0;}}
.stTabs [data-baseweb="tab"] {{margin-right: 8px;}}
.answer {{background: linear-gradient(120deg, #FFF1F2, #FFFFFF); border: 1px solid #F3D6D9; border-left: 6px solid {RED};
          border-radius: 14px; padding: 16px 22px; font-size: 1.08rem; color: {DARK}; margin-bottom: 12px; line-height: 1.55;}}
.empty {{text-align: center; padding: 34px 20px; color: {GREY};}}
.empty .big {{font-size: 3rem;}}
.empty b {{color: {DARK}; font-size: 1.15rem;}}
.stChatMessage {{background: transparent;}}
</style>
""",
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# Data (plain SQL / pandas: no AI involved, so these numbers are always exact)
# ---------------------------------------------------------------------------
@st.cache_data
def load_data() -> pd.DataFrame:
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    df = pd.read_sql_query(
        "SELECT r.*, c.country FROM restaurants r LEFT JOIN countries c ON r.country_code = c.country_code",
        conn,
    )
    conn.close()
    return df


def kpi(icon: str, label: str, value: str, sub: str = "") -> str:
    return (f'<div class="kpi"><div class="icon">{icon}</div><div class="label">{label}</div>'
            f'<div class="value">{value}</div><div class="sub">{sub}</div></div>')


def style(fig, height=380):
    if not fig.layout.title.text:
        fig.update_layout(title_text="")
    fig.update_layout(
        height=height, margin=dict(l=10, r=10, t=40, b=10), paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)", font=dict(color=DARK), legend_title_text="",
        title_font=dict(size=16),
    )
    fig.update_xaxes(gridcolor="#EEE5E2")
    fig.update_yaxes(gridcolor="#EEE5E2")
    return fig


def explode_cuisines(d: pd.DataFrame) -> pd.DataFrame:
    c = d.dropna(subset=["cuisines"]).copy()
    c["cuisine"] = c["cuisines"].str.split(",")
    c = c.explode("cuisine")
    c["cuisine"] = c["cuisine"].str.strip()
    return c


# ---------------------------------------------------------------------------
# TAB 1: Market overview
# ---------------------------------------------------------------------------
def card(name: str):
    """A white rounded container that holds one chart."""
    return st.container(border=True, key=f"card_{name}")


def market_overview():
    data = load_data()
    scope = st.segmented_control("Market", ["India", "All countries"], default="India", label_visibility="collapsed") or "India"
    d = data[data["country"] == "India"] if scope == "India" else data
    rated = d[d["aggregate_rating"] > 0]
    place = "India" if scope == "India" else "all 15 countries"

    # --- number cards
    cols = st.columns(5)
    cards = [
        ("🍴", "Restaurants", f"{len(d):,}", f"in {place}"),
        ("🏙️", "Cities", f"{d['city'].nunique()}", "covered"),
        ("⭐", "Average rating", f"{rated['aggregate_rating'].mean():.2f} / 5", f"{len(rated):,} rated restaurants"),
        ("🛵", "Online delivery", f"{100 * (d['has_online_delivery'] == 'Yes').mean():.0f}%", "of restaurants offer it"),
        ("📅", "Table booking", f"{100 * (d['has_table_booking'] == 'Yes').mean():.0f}%", "of restaurants offer it"),
    ]
    for col, c in zip(cols, cards):
        col.markdown(kpi(*c), unsafe_allow_html=True)

    # --- computed takeaways (pure pandas, no AI)
    cities = d["city"].value_counts()
    cu = explode_cuisines(d)
    stats = cu.groupby("cuisine").agg(n=("restaurant_id", "count"), r=("aggregate_rating", lambda s: s[s > 0].mean()))
    stats = stats[stats["n"] >= 30].dropna()
    best = stats["r"].idxmax() if len(stats) else None
    yes = rated[rated["has_online_delivery"] == "Yes"]["aggregate_rating"].mean()
    no = rated[rated["has_online_delivery"] == "No"]["aggregate_rating"].mean()

    st.write("")
    t1, t2, t3 = st.columns(3)
    t1.markdown(
        f'<div class="insight"><span class="tag">Concentration</span><br>{cities.index[0]} alone holds {cities.iloc[0]:,} restaurants '
        f"(<b>{100 * cities.iloc[0] / len(d):.0f}%</b> of {place}); the top 3 cities hold <b>{100 * cities.iloc[:3].sum() / len(d):.0f}%</b>.</div>",
        unsafe_allow_html=True,
    )
    if best:
        t2.markdown(
            f'<div class="insight"><span class="tag">Best-loved cuisine</span><br>Among cuisines with 30+ restaurants, <b>{best}</b> has the '
            f"highest average rating (<b>{stats.loc[best, 'r']:.2f}</b>).</div>",
            unsafe_allow_html=True,
        )
    if abs(yes - no) < 0.1:
        t3_text = f"Ratings are almost identical with and without online delivery ({yes:.2f} vs {no:.2f}), so delivery does not look like a quality signal on its own."
    else:
        t3_text = f"Restaurants with online delivery average <b>{yes:.2f}</b> vs <b>{no:.2f}</b> without. This is an association, not proof that delivery causes better ratings."
    t3.markdown(f'<div class="insight"><span class="tag">Delivery and ratings</span><br>{t3_text}</div>', unsafe_allow_html=True)

    # --- charts
    st.markdown('<div class="section">Where the market is, and how people rate it</div>', unsafe_allow_html=True)
    left, right = st.columns(2)
    top = cities.head(10).rename_axis("city").reset_index(name="restaurants")
    fig = px.bar(top, x="restaurants", y="city", orientation="h", text="restaurants", title="Top 10 cities by number of restaurants", color_discrete_sequence=[RED])
    fig.update_yaxes(categoryorder="total ascending", title="")
    fig.update_xaxes(range=[0, top["restaurants"].max() * 1.18], title="")
    fig.update_traces(textposition="outside", cliponaxis=False, texttemplate="%{text:,}")
    with left, card("cities"):
        st.plotly_chart(style(fig), width="stretch")
    fig = px.histogram(rated, x="aggregate_rating", nbins=25, title="How restaurants are rated (unrated excluded)", color_discrete_sequence=[RED])
    fig.update_layout(xaxis_title="Rating (out of 5)", yaxis_title="Restaurants", bargap=0.06)
    with right, card("ratings"):
        st.plotly_chart(style(fig), width="stretch")

    st.markdown('<div class="section">Popular vs well-loved cuisines</div>', unsafe_allow_html=True)
    st.markdown('<div class="hint">Each bubble is a cuisine (30+ restaurants). Further right = more common. Higher = better rated. Bubble size = total customer votes. Hover for details.</div>', unsafe_allow_html=True)
    votes = cu.groupby("cuisine")["votes"].sum()
    stats = stats.join(votes.rename("votes")).reset_index()
    stats.columns = ["Cuisine", "Restaurants", "Avg rating", "Votes"]
    stats["Label"] = ""
    stats.loc[stats["Votes"].nlargest(12).index, "Label"] = stats["Cuisine"]  # label only the 12 biggest, so text never overlaps
    fig = px.scatter(stats, x="Restaurants", y="Avg rating", size="Votes", text="Label", hover_name="Cuisine", log_x=True, size_max=55,
                     color="Avg rating", color_continuous_scale=["#F6B8BE", RED, "#7A1019"], hover_data={"Label": False, "Votes": ":,"})
    spots = ["top center", "bottom center", "middle right", "middle left"]
    order = stats["Restaurants"].rank(method="first").astype(int)
    fig.update_traces(textposition=[spots[i % 4] for i in order], textfont=dict(size=12, color=DARK),
                      marker=dict(line=dict(width=1, color="white")))
    fig.update_layout(coloraxis_showscale=False, xaxis_title="Number of restaurants (log scale)", yaxis_title="Average rating")
    with card("cuisines"):
        st.plotly_chart(style(fig, 480), width="stretch")

    st.markdown('<div class="section">Geography</div>', unsafe_allow_html=True)
    st.markdown('<div class="hint">Bubble size = number of restaurants in the city. Colour = average rating (rated restaurants only).</div>', unsafe_allow_html=True)
    g = d[(d["latitude"].between(-60, 70)) & (d["longitude"].between(-170, 180)) & (d["latitude"] != 0)]
    cg = g.groupby("city").agg(restaurants=("restaurant_id", "count"), lat=("latitude", "median"), lon=("longitude", "median"),
                               rating=("aggregate_rating", lambda s: s[s > 0].mean())).dropna()
    cg = cg[cg["restaurants"] >= (15 if scope == "India" else 8)].reset_index()
    cg["bubble"] = cg["restaurants"] ** 0.5   # square root keeps Delhi from swamping every other city
    fig = px.scatter_geo(cg, lat="lat", lon="lon", size="bubble", color="rating", hover_name="city",
                         hover_data={"lat": False, "lon": False, "bubble": False, "restaurants": True, "rating": ":.2f"},
                         color_continuous_scale=["#F6B8BE", RED, "#7A1019"], size_max=34, projection="mercator")
    fig.update_geos(showcountries=True, countrycolor="#D9CFCB", showland=True, landcolor="#FFFFFF",
                    showocean=True, oceancolor="#F1ECE9", showframe=False, showcoastlines=True, coastlinecolor="#D9CFCB")
    if scope == "India":
        fig.update_geos(lataxis_range=[6, 36], lonaxis_range=[67, 99])
    else:
        fig.update_geos(fitbounds="locations")
    fig.update_layout(coloraxis_colorbar=dict(title="Avg rating"))
    with card("map"):
        st.plotly_chart(style(fig, 500), width="stretch")

    st.markdown('<div class="section">Price tier: services and satisfaction</div>', unsafe_allow_html=True)
    tier_names = {1: "Tier 1 (lowest)", 2: "Tier 2", 3: "Tier 3", 4: "Tier 4 (highest)"}
    tiers = d.groupby("price_range").agg(**{"Online delivery %": ("has_online_delivery", lambda s: 100 * (s == "Yes").mean()),
                                            "Table booking %": ("has_table_booking", lambda s: 100 * (s == "Yes").mean())}).reset_index()
    tiers["Price tier"] = tiers["price_range"].map(tier_names)
    l2, r2 = st.columns(2)
    fig = px.bar(tiers.melt(id_vars="Price tier", value_vars=["Online delivery %", "Table booking %"]), x="Price tier", y="value", color="variable",
                 barmode="group", title="Share of restaurants offering each service", color_discrete_sequence=[RED, "#F29AA2"])
    fig.update_layout(yaxis_title="% of restaurants", xaxis_title="", legend=dict(orientation="h", y=-0.15))
    with l2, card("tiers"):
        st.plotly_chart(style(fig), width="stretch")
    rt = rated.groupby("price_range")["aggregate_rating"].mean().reset_index()
    rt["Price tier"] = rt["price_range"].map(tier_names)
    fig = px.bar(rt, x="Price tier", y="aggregate_rating", text="aggregate_rating", title="Average rating by price tier", color_discrete_sequence=[RED])
    fig.update_traces(texttemplate="%{text:.2f}", textposition="outside", cliponaxis=False)
    fig.update_layout(yaxis_title="Average rating", xaxis_title="", yaxis_range=[0, 5])
    with r2, card("tierrating"):
        st.plotly_chart(style(fig), width="stretch")


# ---------------------------------------------------------------------------
# TAB 2: Ask the analyst (AI text-to-SQL)
# ---------------------------------------------------------------------------
EXAMPLES = [
    "How many restaurants are in each country?",
    "Which 10 cities in India have the best average rating?",
    "What are the top 5 cuisines by number of restaurants in Bangalore?",
    "Which restaurants in India have more than 3000 votes?",
    "What percentage of restaurants offer table booking in each country?",
    "Which cuisine has the highest average rating in India?",
]


def answer_chart(df: pd.DataFrame, key: str) -> bool:
    """Draw a chart for 'one label column + number columns' results. Returns True if drawn."""
    if df is None or not 2 <= len(df) <= 25:
        return False
    labels = [c for c in df.columns if df[c].dtype == "object"]
    nums = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    if len(labels) != 1 or not nums or len(nums) > 3:
        return False
    fig = px.bar(df, x=nums, y=labels[0], orientation="h", barmode="group", color_discrete_sequence=[RED, "#F29AA2", "#7A1019"])
    fig.update_yaxes(categoryorder="array", categoryarray=list(df[labels[0]])[::-1], title="")  # keep the query's ranking order
    fig.update_layout(showlegend=len(nums) > 1, xaxis_title="" if len(nums) > 1 else nums[0].replace("_", " ").title())
    st.plotly_chart(style(fig, max(280, 34 * len(df) + 90)), width="stretch", key=f"chart_{key}")
    return True


def show_answer(item: dict, key: str) -> None:
    result, summary = item["result"], item.get("summary")
    if result["error"]:
        st.warning(f"I couldn't answer that one. {result['error']}  Try rephrasing the question.")
    df = result["df"]
    if df is not None and df.empty:
        st.info("The question ran fine, but nothing matched.")
    if summary:
        st.markdown(f'<div class="answer">💡 {html.escape(summary)}</div>', unsafe_allow_html=True)
    if df is not None and not df.empty:
        if df.shape == (1, 1):
            v = df.iloc[0, 0]
            st.metric(df.columns[0].replace("_", " ").title(), f"{v:,}" if isinstance(v, (int, float)) else v)
        else:
            drawn = answer_chart(df, key)
            with st.expander("See the data table", expanded=not drawn):
                st.dataframe(df, width="stretch", hide_index=True)
                st.download_button("Download CSV", df.to_csv(index=False), "result.csv", "text/csv", key=f"dl_{key}")
    if result["sql"]:
        with st.expander("For analysts: how this was calculated"):
            st.code(result["sql"], language="sql")


def ask_tab():
    if LIVE:
        st.markdown('<div class="hint">Type a business question in plain English. An AI turns it into a database query, a safety check makes sure it can only read data, and the answer comes back as a chart.</div>', unsafe_allow_html=True)
        summaries = st.toggle("Write a plain-English takeaway for each answer", value=True)
    else:
        st.info("**Demo mode.** These example questions show saved answers from the real data and the SQL an AI wrote for them. "
                "Typing your own question needs an AI key, so it is switched off on this public page. "
                "The code is on GitHub if you want to run it live.")
        summaries = False

    st.markdown('<div class="section">Try one of these</div>', unsafe_allow_html=True)
    cols = st.columns(3)
    for i, ex in enumerate(EXAMPLES):
        if cols[i % 3].button(f"💬  {ex}", key=f"ex{i}", width="stretch"):
            st.session_state["pending"] = ex
    st.write("")

    st.session_state.setdefault("history", [])
    typed = st.chat_input("Ask about restaurants, cities, cuisines, ratings..." if LIVE else "Live questions are off in this demo. Click an example above.", disabled=not LIVE)
    question = typed or st.session_state.pop("pending", None)
    if question:
        if LIVE:
            with st.spinner("Analysing..."):
                result = ask(question)
                summary = summarize(question, result["df"]) if summaries and result["df"] is not None and not result["df"].empty else None
        else:
            saved = SAVED.get(question)
            result = {"sql": saved["sql"], "df": pd.DataFrame(saved["rows"], columns=saved["columns"]), "error": None} if saved else \
                     {"sql": None, "df": None, "error": "No saved answer for that question."}
            summary = saved["summary"] if saved else None
        st.session_state["history"].append({"q": question, "result": result, "summary": summary})

    history = st.session_state["history"]
    if not history:
        st.markdown('<div class="empty"><div class="big">🔎</div><b>Ask anything about the restaurant market</b><br>'
                    + ("Pick an example above, or type your own question in the box at the bottom of the page." if LIVE else "Pick one of the example questions above.")  + "</div>", unsafe_allow_html=True)
    for idx in reversed(range(len(history))):
        with st.chat_message("user", avatar="🧑‍💼"):
            st.write(history[idx]["q"])
        with st.chat_message("assistant", avatar="📊"):
            show_answer(history[idx], key=str(idx))


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------
_all = load_data()
st.markdown(
    '<div class="hero"><h1>Zomato Market Insights</h1>'
    "<p>Explore the restaurant market, or ask your own question in plain English. No technical skills needed.</p>"
    f'<span class="chip">🍴 {len(_all):,} restaurants</span><span class="chip">🌍 {_all["country"].nunique()} countries</span>'
    f'<span class="chip">🏙️ {_all["city"].nunique()} cities</span><span class="chip">🤖 AI-powered Q&amp;A</span></div>',
    unsafe_allow_html=True,
)
tab1, tab2 = st.tabs(["📊  Market overview", "💬  Ask the analyst"])
with tab1:
    market_overview()
with tab2:
    ask_tab()
st.caption("Data: Kaggle Zomato restaurants dataset (a snapshot, not live). Restaurants rated 0 are treated as unrated and excluded from rating figures. Costs are in local currencies and are never compared across countries.")
