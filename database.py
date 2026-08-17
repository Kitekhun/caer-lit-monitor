import sqlite3, pandas as pd
from datetime import datetime, timedelta

DB_PATH = "literature_monitor.db"

def init_db():
    conn = sqlite3.connect(DB_PATH); c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS papers (
        id TEXT PRIMARY KEY, title TEXT, abstract TEXT, authors TEXT,
        journal TEXT, pub_year INTEGER, pub_date TEXT, doi TEXT, url TEXT,
        topic TEXT, tldr TEXT, citations INTEGER DEFAULT 0,
        is_oa INTEGER DEFAULT 0, keywords TEXT,
        source TEXT DEFAULT 'OpenAlex', fetched_on TEXT)""")
    existing = {r[1] for r in c.execute("PRAGMA table_info(papers)").fetchall()}
    for col, dflt in [("keywords","TEXT"),("source","TEXT DEFAULT 'OpenAlex'")]:
        if col not in existing: c.execute(f"ALTER TABLE papers ADD COLUMN {col} {dflt}")
    c.execute("""CREATE TABLE IF NOT EXISTS fetch_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT, topic TEXT, source TEXT,
        fetch_time TEXT, papers_added INTEGER)""")
    conn.commit(); conn.close()

def paper_exists(pid):
    conn = sqlite3.connect(DB_PATH); c = conn.cursor()
    c.execute("SELECT 1 FROM papers WHERE id=?", (pid,))
    r = c.fetchone() is not None; conn.close(); return r

def doi_exists(doi):
    if not doi: return False
    conn = sqlite3.connect(DB_PATH); c = conn.cursor()
    d = doi.lower().replace("https://doi.org/","").strip()
    c.execute("SELECT 1 FROM papers WHERE LOWER(REPLACE(doi,'https://doi.org/',''))=?", (d,))
    r = c.fetchone() is not None; conn.close(); return r

def insert_paper(paper):
    conn = sqlite3.connect(DB_PATH); c = conn.cursor()
    c.execute("""INSERT OR REPLACE INTO papers
        (id,title,abstract,authors,journal,pub_year,pub_date,doi,url,topic,
         tldr,citations,is_oa,keywords,source,fetched_on)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", paper)
    conn.commit(); conn.close()

def log_fetch(topic, source, count):
    conn = sqlite3.connect(DB_PATH); c = conn.cursor()
    c.execute("INSERT INTO fetch_log (topic,source,fetch_time,papers_added) VALUES (?,?,?,?)",
              (topic, source, datetime.now().isoformat(), count))
    conn.commit(); conn.close()

def get_papers(topic=None, days_back=14, search_term=None,
               oa_only=False, min_citations=0, sources=None):
    conn = sqlite3.connect(DB_PATH)
    cutoff = (datetime.now()-timedelta(days=days_back)).strftime('%Y-%m-%d')
    q = "SELECT * FROM papers WHERE fetched_on>=?"; p = [cutoff]
    if topic: q += " AND topic=?"; p.append(topic)
    if search_term:
        q += " AND (LOWER(title) LIKE ? OR LOWER(abstract) LIKE ? OR LOWER(keywords) LIKE ?)"
        t = f"%{search_term.lower()}%"; p += [t,t,t]
    if oa_only: q += " AND is_oa=1"
    if min_citations: q += " AND citations>=?"; p.append(min_citations)
    if sources:
        q += f" AND source IN ({chr(44).join([chr(63)]*len(sources))})"; p.extend(sources)
    q += " ORDER BY pub_date DESC, citations DESC"
    df = pd.read_sql_query(q, conn, params=p); conn.close(); return df

def get_db_stats():
    conn = sqlite3.connect(DB_PATH); c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM papers"); total = c.fetchone()[0]
    c.execute("SELECT topic,COUNT(*) FROM papers GROUP BY topic"); by_topic = dict(c.fetchall())
    c.execute("SELECT source,COUNT(*) FROM papers GROUP BY source"); by_source = dict(c.fetchall())
    c.execute("SELECT MAX(fetched_on) FROM papers"); last = c.fetchone()[0]
    conn.close(); return total, by_topic, by_source, last
