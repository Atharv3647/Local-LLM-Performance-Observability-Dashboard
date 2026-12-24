import sqlite3
from contextlib import closing
from pathlib import Path

DB = Path(__file__).with_name("metrics.db")

def run(sql, values=()):
    with closing(sqlite3.connect(DB, timeout=10)) as conn, conn:
        conn.execute(sql, values)

def init():
    run("""CREATE TABLE IF NOT EXISTS requests(
        time TEXT, model TEXT, ttft REAL, latency REAL, input_tokens INTEGER,
        output_tokens INTEGER, tokens_per_sec REAL, status TEXT, error TEXT)""")
    run("""CREATE TABLE IF NOT EXISTS system(
        time TEXT, cpu REAL, ram_used REAL, ram_total REAL,
        gpu REAL, vram_used REAL, vram_total REAL)""")
