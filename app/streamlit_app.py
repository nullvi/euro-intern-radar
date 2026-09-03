from dotenv import load_dotenv
import os
import streamlit as st
import psycopg2
import pandas as pd

st.set_page_config(page_title="Dashboard - EuroInternRadar", layout="wide")

load_dotenv()

url = os.getenv("DATABASE_URL") or st.secrets["DATABASE_URL"]

if not url:
    st.error("DATABASE_URL not found, check the .env file. ")
    st.stop()

@st.cache_data(ttl=600)
def load_jobs():
    sql = """
        SELECT
        title,
        company,
        location,
        remote,
        created_at,
        url,
        first_seen_at,
        last_seen_at
        FROM jobs
        WHERE is_active
        ORDER BY created_at desc nulls last
    """

    with psycopg2.connect(url) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            rows = cur.fetchall()
            columns = [d[0] for d in cur.description]
    conn.close()

    return pd.DataFrame(rows, columns=columns)

df = load_jobs()
st.title("Euro Intern Radar")
st.dataframe(df, use_container_width=True)
st.caption(f"{len(df)} active listings")
