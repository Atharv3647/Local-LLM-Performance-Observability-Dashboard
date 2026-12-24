import sqlite3
from contextlib import closing
import pandas as pd
import plotly.express as px
import streamlit as st
import db

st.set_page_config(page_title="LLM Observability", layout="wide")
st.title("Local LLM performance")
db.init()

def load(table, limit):
    with closing(sqlite3.connect(db.DB)) as conn:
        df = pd.read_sql(f"SELECT * FROM {table} ORDER BY time DESC LIMIT {limit}", conn)
    df["time"] = pd.to_datetime(df["time"], format="ISO8601")
    return df.sort_values("time")

def fmt(value, unit=""):
    return "n/a" if pd.isna(value) else f"{value:.2f}{unit}"

def chart(df, y, title):
    st.plotly_chart(px.line(df, x="time", y=y, title=title, markers=True))

@st.fragment(run_every=3)
def show():
    req, sysd = load("requests", 500), load("system", 300)
    if req.empty:
        st.info("No requests yet. Send a prompt from the chat app.")
    else:
        ok = req[req["status"] == "success"].astype(
            {"ttft": float, "tokens_per_sec": float,
             "input_tokens": float, "output_tokens": float})
        c = st.columns(5)
        c[0].metric("Average TTFT", fmt(ok["ttft"].mean(), " s"))
        c[1].metric("Average latency", fmt(ok["latency"].mean(), " s"))
        c[2].metric("P95 latency", fmt(ok["latency"].quantile(0.95), " s"))
        c[3].metric("Tokens per second", fmt(ok["tokens_per_sec"].mean()))
        c[4].metric("Error rate", fmt((req["status"] == "error").mean() * 100, " %"))
        last_req = req.iloc[-1]
        st.caption(f"Requests recorded: {len(req)} (max 500 shown). "
                   f"Last at {last_req['time']:%H:%M:%S}, took {fmt(last_req['latency'], ' s')}, "
                   f"status: {last_req['status']}. The cards above are averages.")
        if not ok.empty:
            a, b = st.columns(2)
            with a:
                chart(ok, ["ttft", "latency"], "TTFT and total latency (s)")
                chart(ok, ["input_tokens", "output_tokens"], "Tokens per request")
            with b:
                chart(ok, "tokens_per_sec", "Generation speed (tokens/s)")
        failed = req[req["status"] == "error"]
        if not failed.empty:
            st.subheader("Recent errors")
            st.dataframe(failed[["time", "model", "error"]].tail(10), hide_index=True)
    if not sysd.empty:
        st.subheader("System load")
        last = sysd.iloc[-1]
        c = st.columns(4)
        c[0].metric("CPU", fmt(last["cpu"], " %"))
        c[1].metric("RAM", f"{last['ram_used']:.1f} / {last['ram_total']:.1f} GB")
        c[2].metric("GPU", fmt(last["gpu"], " %"))
        c[3].metric("VRAM used", fmt(last["vram_used"], " GB"))
        a, b = st.columns(2)
        with a:
            chart(sysd, ["cpu"] + (["gpu"] if sysd["gpu"].notna().any() else []), "Usage (%)")
        with b:
            chart(sysd, ["ram_used"] + (["vram_used"] if sysd["vram_used"].notna().any() else []), "Memory (GB)")

show()
