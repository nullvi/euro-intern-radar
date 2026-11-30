from datetime import datetime, timezone

from dotenv import load_dotenv
import os
import streamlit as st
import psycopg2
import pandas as pd

st.set_page_config(page_title="Euro Intern Radar", layout="wide")

load_dotenv()

url = os.getenv("DATABASE_URL")

if not url:
    st.error("DATABASE_URL not found, check the .env file and Streamlit secrets. ")
    st.stop()


def run_query(sql):
    with psycopg2.connect(url) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            rows = cur.fetchall()
            columns = [d[0] for d in cur.description]
    conn.close()
    return rows, columns


@st.cache_data(ttl=600)
def load_jobs():
    sql = """
        SELECT
        title,
        company,
        location,
        remote,
        created_at,
        url
        FROM jobs
        WHERE is_active
        ORDER BY created_at desc nulls last
    """
    rows, columns = run_query(sql)
    return pd.DataFrame(rows, columns=columns)


@st.cache_data(ttl=600)
def load_stats():
    sql = """
        SELECT
        (SELECT max(fetched_at) FROM raw_jobs),
        (SELECT min(fetched_at) FROM raw_jobs),
        (SELECT count(*) FROM raw_jobs),
        (SELECT count(*) FROM jobs)
    """
    rows, _ = run_query(sql)
    return rows[0]


def time_ago(ts):
    minutes = int((datetime.now(timezone.utc) - ts).total_seconds() // 60)
    if minutes < 60:
        return f"{minutes} min ago"
    return f"{minutes // 60} h ago"


df = load_jobs()
last_fetch, first_fetch, raw_count, job_count = load_stats()

st.title("Euro Intern Radar")
st.write(
    "Internship, working-student and junior listings from the Arbeitnow job board. "
    "An automated pipeline fetches them every six hours, merges reposts into one listing "
    "and hides listings that are no longer online. "
    "Source code, architecture and design decisions: "
    "[github.com/nullvi/euro-intern-radar](https://github.com/nullvi/euro-intern-radar)"
)

col1, col2, col3 = st.columns(3)
col1.metric("Active listings", len(df))
col2.metric(
    "Last fetch",
    time_ago(last_fetch),
    help="The pipeline is scheduled every six hours. GitHub sometimes starts runs a few hours late.",
)
col3.metric(f"Listings seen since {first_fetch:%b %Y}", f"{job_count:,}")

st.dataframe(
    df,
    hide_index=True,
    width="stretch",
    column_order=["title", "company", "location", "remote", "created_at", "url"],
    column_config={
        "title": st.column_config.TextColumn("Title", width="large"),
        "company": st.column_config.TextColumn("Company"),
        "location": st.column_config.TextColumn("Location"),
        "remote": st.column_config.CheckboxColumn("Remote"),
        "created_at": st.column_config.DatetimeColumn("Posted", format="D MMM YYYY"),
        "url": st.column_config.LinkColumn("Link", display_text="Open listing"),
    },
)

# src/keepalive.py checks for "<number> active listings" in this caption
st.caption(f"{len(df)} active listings in the latest fetch. {raw_count:,} raw records stored.")
